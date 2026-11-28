"""The transaction pages: list, form, quick add, undo, bulk actions, duplicates and AI classification.
The form is read in transactions_form, the REST API is in transactions_api."""
import json
from datetime import date, timedelta

from apiflask import APIBlueprint
from flask import flash, get_flashed_messages, jsonify, redirect, render_template, request, url_for
from flask_babel import gettext as _
from flask_babel import ngettext
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.account import Account
from app.models.event import SpendingEvent
from app.models.transaction import Transaction, TransactionSplit
from app.models.wealth import Debt, Document, Holding
from app.routes.helpers import back_to, form_date, form_decimal, form_ids, form_text, safe_next
from app.routes.transactions_form import after_trade, form_values, linked_id, tx_from_form, type_from
from app.services import (
    account_flows,
    accounts,
    ai_classification,
    ai_extraction,
    bank_import,
    broker,
    category_rules,
    clusters,
    display,
    duplicates,
    family,
    investment_moves,
    merchant,
    portfolio_ops,
    register_views,
    reversals,
    securities,
    shared_period,
    undo,
)
from app.services import cards as card_service
from app.services import categories as category_service
from app.services import currency as currency_service
from app.services import review as review_service
from app.services.ai_classification import AI_TAG
from app.services.categories import known_categories
from app.services.parsing import to_decimal, valid_amount
from app.services.periods import month_bounds
from app.services.tags import all_tags, parse_tags  # noqa: F401 - re-exported for older imports

transactions_bp = APIBlueprint(
    "transactions",
    __name__,
    url_prefix="/transactions",
    tag="Transactions"
)


# ── HTML routes ────────────────────────────────────────────────────────────────

PAGE_SIZE = 100  # rows per page of the list: the whole history at once made pages of megabytes


def _filtered_query(filters: dict):
    """Apply the filter-bar values (q, type, category, month=YYYY-MM, recurring) to the transactions query. The
    trades of securities and their commissions stay in it (23 Nov 2026), marked; the Investimenti tab shows them too."""
    query = Transaction.query
    if filters["q"]:
        pattern = f"%{filters['q']}%"
        query = query.filter(or_(
            Transaction.description.ilike(pattern),
            Transaction.counterparty.ilike(pattern),
            func.array_to_string(Transaction.tags, " ").ilike(pattern),
            Transaction.notes.ilike(pattern),
        ))
    if filters["type"]:
        query = query.filter(Transaction.type == filters["type"])
    if filters["category"]:  # a main category shows its subcategories too; a split transaction, any of its parts
        names = category_service.with_children(filters["category"])
        query = query.filter(Transaction.category.in_(names) | Transaction.splits.any(TransactionSplit.category.in_(names)))
    if (filters.get("card") or "").isdigit():
        query = query.filter(Transaction.card_id == int(filters["card"]))
    if filters.get("account") == "none":
        query = query.filter(Transaction.account_id.is_(None), Transaction.counter_account_id.is_(None))
    elif (filters.get("account") or "").isdigit():
        account_id = int(filters["account"])
        query = query.filter((Transaction.account_id == account_id) | (Transaction.counter_account_id == account_id))
    if filters.get("to") == "none":  # F105: the transfers to no account of the user's (an arrow of the flows)
        query = query.filter(Transaction.counter_account_id.is_(None))
    elif (filters.get("to") or "").isdigit():  # the transfers arriving on an account
        query = query.filter(Transaction.counter_account_id == int(filters["to"]))
    if filters.get("person"):  # F20: the movements of the accounts a person owns (or co-owns)
        ids = family.account_ids_of(filters["person"])
        query = query.filter(Transaction.account_id.in_(ids) | Transaction.counter_account_id.in_(ids))
    if filters.get("tag"):
        query = query.filter(Transaction.tags.any(filters["tag"]))
    if clusters.valid(filters.get("cluster")):  # a spending group (the names page and the charts link here)
        query = query.filter(Transaction.cluster == filters["cluster"])
    if filters.get("recurring"):
        query = query.filter(Transaction.is_recurring.is_(True))
    if filters["month"]:
        try:
            year, month = (int(part) for part in filters["month"].split("-"))
            start, end = month_bounds(year, month)
            query = query.filter(Transaction.date >= start, Transaction.date < end)
        except ValueError:
            pass
    for key, compare in (("start", Transaction.date.__ge__), ("end", Transaction.date.__le__)):  # inclusive range
        if filters.get(key):
            try:
                query = query.filter(compare(date.fromisoformat(filters[key])))
            except ValueError:
                pass
    # the amount, as big as (in the base currency, without sign): from «min» to «max», both included
    for key, compare in (("min", SIZE.__ge__), ("max", SIZE.__le__)):
        value = to_decimal(filters.get(key))
        if value is not None:
            query = query.filter(compare(abs(value)))
    return query


# the size of a movement, without sign (the base currency, the own one until it is computed)
SIZE = func.abs(func.coalesce(Transaction.amount_base, Transaction.amount))
# the columns the table is sorted by, a click on their title: column → (expression, first direction)
SORTS = {"date": (Transaction.date, "desc"), "description": (func.lower(Transaction.description), "asc"),
         "category": (func.lower(Transaction.category), "asc"), "amount": (SIZE, "desc")}


def _sort() -> tuple[str, str]:
    """The column and direction of the table (?sort=amount&dir=asc); the newest first when none."""
    column = request.args.get("sort", "")
    if column not in SORTS:
        return "date", "desc"
    direction = request.args.get("dir", "")
    return column, direction if direction in ("asc", "desc") else SORTS[column][1]


def _ordered(query, column: str, direction: str):
    expression = SORTS[column][0]
    first = expression.asc() if direction == "asc" else expression.desc()
    return query.order_by(first.nullslast(), Transaction.date.desc(), Transaction.id.desc())


FILTER_KEYS = ("q", "type", "category", "month", "recurring", "account", "tag", "person", "start", "end", "cluster", "min",
               "max", "card", "to")


def register_context(locked: dict | None = None, title: str | None = None) -> dict:
    """F99: the register — search, filters, bulk edit and the list — for the page being drawn: the Transazioni tab,
    or Entrate, Uscite and Ricorrenti with a filter of their own that cannot be changed (`locked`, e.g. type=income).
    Its links and forms stay on the page that shows it, keeping that page's own parameters (the period, …)."""
    locked = {key: str(value) for key, value in (locked or {}).items() if value not in (None, "")}
    filters = {key: request.args.get(key, "").strip() for key in FILTER_KEYS} | locked
    query = _filtered_query(filters)
    total = query.count()
    page_size = register_views.prefs()["page_size"]  # F101: «Gestisci»
    pages = max(1, -(-total // page_size))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)
    sort, direction = _sort()
    transactions = (_ordered(query.options(selectinload(Transaction.splits)), sort, direction)
                    .offset((page - 1) * page_size).limit(page_size).all())
    categories = [
        row[0] for row in
        db.session.query(Transaction.category).filter(Transaction.category.isnot(None))
        .distinct().order_by(Transaction.category).all()
    ]
    here, view_args = request.endpoint, dict(request.view_args or {})
    args = {k: v for k, v in request.args.to_dict().items() if k not in locked}
    # the page's own parameters (not the register's): kept by the search form and by «Azzera»
    keep = {k: v for k, v in args.items() if k not in FILTER_KEYS and k not in ("page", "sort", "dir")}

    def at(**query) -> str:
        return url_for(here, **view_args, **query)

    return dict(
        transactions=transactions,
        total=total, page=page, pages=pages,
        page_url=lambda n: at(**(args | {"page": n})),
        sort=sort, direction=direction,
        without_url=lambda *keys: at(**{k: v for k, v in args.items() if k not in (*keys, "page")}),
        # a click on a title: that column, the other way round when it is already the one; back to the first page
        sort_url=lambda column: at(**(
            {k: v for k, v in args.items() if k not in ("page", "sort", "dir")}
            | {"sort": column, "dir": ("asc" if direction == "desc" else "desc") if column == sort else SORTS[column][1]})),
        register_url=at(**keep), register_with=lambda **more: at(**keep, **more), register_keep=keep,
        register_action=at(),  # a GET form drops its action's query: the page's own parameters go as hidden fields
        register_title=title or _("Elenco Transazioni"), locked=locked,
        views=register_views.load(), view_query=register_views.query_of(request.args),
        register_prefs=register_views.prefs(),
        view_url=lambda query: at(**keep, **query),
        filters=filters,
        categories=categories,
        all_categories=known_categories(),
        accounts=accounts.active(),
        events=SpendingEvent.query.order_by(SpendingEvent.start.desc()).all(),
        duplicate_groups=len(duplicates.find_groups()),
        ai_tag=AI_TAG, to_confirm=Transaction.query.filter(Transaction.tags.any(AI_TAG)).count(),
        unclassified=_unclassified_query().count(),
        without_counterparty=Transaction.query.filter(Transaction.counterparty.is_(None), Transaction.type != "transfer").count(),
        undo=undo.available(), today=date.today(), cluster_choices=clusters.choices(), tag_pool=all_tags(),
        **ai_classification.template_context(),
    )


@transactions_bp.route("/")
def index():
    # F101: the register follows the shared period (the box on top), in place of the dates of its filters
    period = shared_period.from_register(request.args)  # a link with a month or dates opens that period
    start, end = period.bounds()
    first, last = start.isoformat(), (end - timedelta(days=1)).isoformat()
    given = (request.args.get("start", ""), request.args.get("end", ""))
    if all(len(day) == 10 for day in given) and not request.args.get("part"):  # dates in the address: exactly those
        first, last = given
    register = register_context(locked={"start": first, "end": last})
    return render_template("transactions/index.html",
                           period_keep={k: v for k, v in request.args.items() if k not in shared_period.ADDRESS_KEYS},
                           **register)


@transactions_bp.route("/views", methods=["POST"])
def save_view():
    """F101: the register's search (text, filters, order) saved under a name, to open it again with one click."""
    name = request.form.get("view_name", "")
    try:
        view = register_views.save(name, register_views.query_of(request.form))
    except ValueError:
        flash(_("Scrivi un nome e fai prima una ricerca o scegli un filtro: è quello che la vista ricorda."), "warning")
    else:
        flash(_("Vista «%(name)s» salvata.", name=view["name"]), "success")
    return back_to("transactions.index")


@transactions_bp.route("/prefs", methods=["POST"])
def save_prefs():
    """F101: «Gestisci» of Transazioni — rows per page, the columns shown."""
    shown = request.form.getlist("show_col")
    register_views.save_prefs(request.form.get("page_size"), [c for c in register_views.HIDEABLE if c not in shown])
    return back_to("transactions.index")


@transactions_bp.route("/views/delete", methods=["POST"])
def delete_view():
    register_views.delete(request.form.get("view_name", ""))
    return back_to("transactions.index")


@transactions_bp.route("/flows")
def flows_page():
    """F105: the flows between the accounts in the shared period — a graph; a node or an arrow opens its movements."""
    period = shared_period.current()
    start, end = period.bounds()
    data = account_flows.flows(start, end)
    for item in data["nodes"] + data["edges"]:
        item["url"] = url_for("transactions.index", **item.pop("filter"), **period.args()) if item.get("filter") is not None else None
    for node in data["nodes"]:
        if node["kind"] == account_flows.OUTSIDE:
            node["url"] = None  # the world outside has no movements of its own to list
    return render_template("transactions/flows.html", data=data, period=period,
                           period_keep={k: v for k, v in request.args.items() if k not in shared_period.ADDRESS_KEYS})


@transactions_bp.route("/add")
def add():
    """Entry point of the sidebar button: single transaction or file import."""
    return render_template("transactions/add.html")


@transactions_bp.route("/new", methods=["GET", "POST"])
def new():
    if request.method == "POST":
        try:
            tx = tx_from_form(Transaction())
            portfolio_ops.ensure_opening(tx.holding_id if tx.units is not None else None)
            db.session.add(tx)
            db.session.flush()
            extra = after_trade(tx)
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return _render_form(None)
        db.session.commit()
        undo.remember_created([tx, *extra])
        if extra:
            flash(_("Commissione di %(amount)s registrata come spesa.", amount=display.money(extra[0].amount)), "success")
        flash(_("Transazione aggiunta."), "success")
        _learn_from(tx)
        return back_to("transactions.index")  # from the pop-up of the round +: back to the page under it
    return _render_form(None)


@transactions_bp.route("/quick", methods=["POST"])
def quick_add():
    """The quick-entry row of the list: date, description, signed amount and (optional) category; the category and
    the counterparty, when missing, are guessed as for an imported statement row."""
    try:
        when = form_date("date", _("Data"), required=True)
        description = form_text("description", _("Descrizione"), required=True)
        amount = form_decimal("amount", _("Importo"), required=True, allow_negative=True)
        if not valid_amount(amount):
            raise ValueError(_("Importo: deve essere diverso da zero."))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("transactions.index"))
    kind = type_from(amount)
    counterparty = merchant.extract(description, None)
    category = form_text("category", _("Categoria")) or (
        None if kind == "transfer" else bank_import.categorize(description, None, None, kind == "income"))
    tx = Transaction(date=when, description=description, amount=abs(amount), currency="EUR", type=kind,
                     category=category, counterparty=counterparty, tags=[counterparty] if counterparty else [],
                     account_id=linked_id("account_id", Account))
    card_service.assign([tx])  # F41: the account's card, unless it is a bank transfer
    db.session.add(tx)
    db.session.commit()
    undo.remember_created([tx])
    flash(_("«%(description)s» aggiunta in %(category)s.", description=description, category=category or "—"), "success")
    return redirect(url_for("transactions.index"))


@transactions_bp.route("/undo", methods=["POST"])
def undo_last():
    step = undo.undo()
    if step is None:
        flash(_("Niente da annullare."), "warning")
    elif step["kind"] == "created":
        flash(ngettext("Annullato: tolta la transazione aggiunta.", "Annullato: tolte le %(num)d transazioni aggiunte.",
                       step.get("count", 1)), "success")
    else:
        flash(ngettext("Annullato: rimessa la transazione eliminata.", "Annullato: rimesse le %(num)d transazioni eliminate.",
                       step.get("count", 1)), "success")
    return back_to("transactions.index")


@transactions_bp.route("/redo", methods=["POST"])
def redo_last():
    flash(_("Ripetuto.") if undo.redo() else _("Niente da ripetere."), "success")
    return back_to("transactions.index")


def _learn_from(tx: Transaction) -> None:
    """"Ricorda" ticked: the category becomes a rule for this counterparty (Settings → Regole)."""
    if clusters.valid(request.form.get("cluster", "")):
        clusters.learn(tx)  # a group picked by hand is remembered for the similar transactions
    if "learn_rule" not in request.form:
        return
    rule = category_rules.learn(tx.counterparty, tx.category)
    if rule:
        flash(_("Da ora le transazioni di «%(counterparty)s» andranno in «%(category)s».", counterparty=tx.counterparty, category=tx.category), "success")
    else:
        flash(_("Per ricordare la categoria servono una categoria e una controparte (almeno 3 lettere)."), "warning")


def _render_form(tx: Transaction | None):
    category = request.form.get("category") if request.method == "POST" else (tx.category if tx else None)
    return render_template(
        "transactions/form.html", transaction=tx, action="edit" if tx else "new", v=form_values(tx),
        categories=known_categories(category), next_url=safe_next(), accounts=accounts.all_accounts(),
        currencies=currency_service.CURRENCIES, tag_pool=all_tags(), fee_rules=broker.rules(accounts.all_accounts()),
        category_tags=category_service.suggested_tags(),
        cluster_choices=clusters.choices(),
        holdings=Holding.query.order_by(Holding.name).all(), debts=Debt.query.order_by(Debt.name).all(),
        dossiers=securities.accounts(active_only=False), folios=securities.portfolios(active_only=False),
        events=SpendingEvent.query.order_by(SpendingEvent.start.desc()).all(),
        documents=Document.query.filter_by(transaction_id=tx.id).order_by(Document.filename).all() if tx else [],
        cards=card_service.every(active_only=False),
        reversal_partner=db.session.get(Transaction, tx.reversal_id) if tx and tx.reversal_id else None,
        reversal_options=reversals.partners_for(tx) if tx else [],
    )


@transactions_bp.route("/<int:tx_id>/edit", methods=["GET", "POST"])
def edit(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    if request.method == "POST":
        moved = portfolio_ops.holdings_of([tx.id])  # the holding it moved before the change
        try:
            tx_from_form(tx)
            db.session.flush()
            portfolio_ops.recompute_ids(moved | portfolio_ops.holdings_of([tx.id]))
        except ValueError as exc:
            db.session.rollback()  # discard the half-applied changes
            flash(str(exc), "error")
            return _render_form(db.session.get(Transaction, tx_id))
        db.session.commit()
        flash(_("Transazione aggiornata."), "success")
        _learn_from(tx)
        return back_to("transactions.index")
    return _render_form(tx)


# ── Bulk edit and the review of the register ──────────────────────────────────

BULK_SEARCH_LIMIT = 5000  # a search bigger than this is changed in parts


def selected_ids() -> set[int]:
    """The transactions an action on the selection works on: the ticked ones, or (scope=search, the box on the
    header of the table) every transaction the search finds, on every page."""
    if request.form.get("scope") == "search":
        filters = {key: request.form.get(key, "").strip() for key in FILTER_KEYS}
        return {row[0] for row in _filtered_query(filters).with_entities(Transaction.id).limit(BULK_SEARCH_LIMIT).all()}
    return form_ids()


@transactions_bp.route("/bulk-edit", methods=["POST"])
def bulk_edit():
    """Change many transactions at once: the ticked ones, or every transaction of the search (not only the page shown)
    when «tutta la ricerca» is chosen: type, category or subcategory, group, recurring or not, account, date."""
    ids = selected_ids()
    if not ids:
        flash(_("Nessuna transazione selezionata."), "warning")
        return back_to("transactions.index")

    new_type = request.form.get("type_to", "")
    new_category = request.form.get("category_to", "").strip()
    new_cluster = request.form.get("cluster_to", "")
    new_account = request.form.get("account_to", "")
    new_recurring = request.form.get("recurring_to", "")
    try:
        new_date = form_date("date_to", _("Data"))
    except ValueError as exc:
        flash(str(exc), "error")
        return back_to("transactions.index")
    if not (new_type in ("income", "expense") or new_category or new_date or new_cluster or new_recurring in ("yes", "no")
            or new_account == "none" or new_account.isdigit()):
        flash(_("Scegli almeno una modifica."), "warning")
        return back_to("transactions.index")

    account = db.session.get(Account, int(new_account)) if new_account.isdigit() else None
    changed = 0
    for tx in Transaction.query.filter(Transaction.id.in_(ids)).all():
        before = (tx.type, tx.category, tx.date, tx.account_id, tx.is_recurring, tx.cluster)
        if new_type in ("income", "expense") and tx.type != new_type:
            tx.type, tx.counter_account_id = new_type, None
        if new_category:
            tx.category = new_category
        if new_date:
            tx.date = new_date
        if new_account == "none":
            tx.account_id = None
        elif account is not None:
            tx.account_id = account.id
        if new_recurring in ("yes", "no"):
            tx.is_recurring = new_recurring == "yes"
            if not tx.is_recurring:
                tx.recurrence = tx.recurrence_end = None
            elif not tx.recurrence:
                tx.recurrence = "monthly"
        if new_cluster == "auto" or (clusters.valid(new_cluster) and tx.type == "expense"):
            tx.cluster = new_cluster if clusters.valid(new_cluster) else None
        clusters.resolve(tx)
        changed += before != (tx.type, tx.category, tx.date, tx.account_id, tx.is_recurring, tx.cluster)
    db.session.commit()
    flash(_("%(changed)s transazioni modificate.", changed=changed) if changed
          else _("Nessuna modifica: le transazioni avevano già i valori scelti."), "success" if changed else "warning")
    return back_to("transactions.index")


REVIEW_LIMIT = 300  # transactions the review reads at once: the first of the search, most recent first


@transactions_bp.route("/review")
def review_page():
    """The review of the register: reads the transactions of the current search and lists the probable mistakes."""
    filters = {key: request.args.get(key, "").strip() for key in FILTER_KEYS}
    transactions = (_filtered_query(filters).order_by(Transaction.date.desc(), Transaction.id.desc())
                    .limit(REVIEW_LIMIT).all())
    findings, note = review_service.review(transactions, known_categories())
    return render_template(
        "transactions/review.html", findings=findings, note=note, checked=len(transactions),
        limit=REVIEW_LIMIT, filters=filters, back=url_for("transactions.index", **request.args.to_dict()),
        ai_classifier=ai_classification.template_context()["ai_classifier"],
    )


@transactions_bp.route("/review/apply", methods=["POST"])
def review_apply():
    """Apply the suggestions the user ticked; each one is «transaction | kind | value»."""
    done = skipped = 0
    for token in request.form.getlist("apply"):
        try:
            tx_id, kind, value = token.split("|", 2)
        except ValueError:
            skipped += 1
            continue
        tx = db.session.get(Transaction, int(tx_id)) if tx_id.isdigit() else None
        if tx is not None and review_service.apply(tx, kind, value):
            clusters.resolve(tx)  # a changed type or category may change the group too
            done += 1
        else:
            skipped += 1
    db.session.commit()
    if done:
        flash(_("%(done)s suggerimenti applicati.", done=done) + (
            _(" %(skipped)s non applicabili.", skipped=skipped) if skipped else ""), "success")
    else:
        flash(_("Nessun suggerimento applicato."), "warning")
    return redirect(url_for("transactions.index"))


@transactions_bp.route("/<int:tx_id>/quick", methods=["POST"])
def quick_update(tx_id):
    """The short form under a row of the list: date, description, amount and Uscita/Entrata, category, account, tags.
    The other fields stay as they are; a transfer stays a transfer, a split keeps its parts."""
    tx = db.get_or_404(Transaction, tx_id)
    try:
        tx.date = form_date("date", _("Data"), required=True)
        tx.description = form_text("description", _("Descrizione"), required=True)
        amount = form_decimal("amount", _("Importo"), required=True, allow_negative=True)
        if not valid_amount(amount):
            raise ValueError(_("Importo: deve essere diverso da zero."))
        if tx.type != "transfer":
            tx.type = type_from(amount)
        tx.amount = abs(amount)
        if not tx.splits:
            tx.category = form_text("category", _("Categoria"))
        if "account_id" in request.form:
            account_id = request.form.get("account_id", type=int)
            tx.account_id = account_id if account_id and db.session.get(Account, account_id) else None
        keep_ai = [AI_TAG] if AI_TAG in (tx.tags or []) else []
        tx.tags = parse_tags(request.form.get("tags", "")) + keep_ai
        tx.counterparty = next((t for t in tx.tags if t != AI_TAG), None)
        clusters.resolve(tx)
        db.session.flush()
    except ValueError as exc:
        db.session.rollback()
        return {"error": str(exc)}, 400
    db.session.commit()
    flash(_("Transazione aggiornata."), "success")
    return {"ok": True}


@transactions_bp.route("/<int:tx_id>/tag", methods=["POST"])
def add_tag(tx_id):
    """A tag typed in the tag box of the register: it is added to the transaction, the other tags stay as they are."""
    tx = db.get_or_404(Transaction, tx_id)
    new = parse_tags(request.form.get("tag", ""))
    if not new:
        return {"error": _("Scrivi un tag.")}, 400
    tags = list(tx.tags or [])
    tags += [t for t in new if t.casefold() not in {x.casefold() for x in tags}]
    tx.tags = tags
    tx.counterparty = tx.counterparty or next((t for t in tags if t != AI_TAG), None)
    clusters.resolve(tx)
    db.session.commit()
    return {"ok": True, "tags": tags}


@transactions_bp.route("/embed-done")
def embed_done():
    """Where the pop-up goes after saving or deleting: the page under it closes it and shows what was done in a note
    at the bottom (the message, taken here so it does not wait for the next page)."""
    messages = get_flashed_messages()
    message = json.dumps(messages[-1] if messages else "")
    reload = "true" if request.args.get("reload") else "false"  # the page under it reloads (Conti e carte)
    return ('<!doctype html><meta charset="utf-8"><script>'
            f'parent.postMessage({{mfp: "tx-done", message: {message}, reload: {reload}}}, location.origin);</script>')


@transactions_bp.route("/<int:tx_id>/delete", methods=["POST"])
def delete(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    undo.remember_deleted([tx])
    moved = portfolio_ops.holdings_of([tx.id])
    db.session.delete(tx)
    db.session.flush()
    portfolio_ops.recompute_ids(moved)
    db.session.commit()
    flash(_("Transazione «%(description)s» eliminata.", description=tx.description), "success")
    return back_to("transactions.index")


@transactions_bp.route("/delete-selected", methods=["POST"])
def delete_selected():
    ids = selected_ids()
    if ids:
        undo.remember_deleted(Transaction.query.filter(Transaction.id.in_(ids)).all())
    moved = portfolio_ops.holdings_of(ids)
    deleted = Transaction.query.filter(Transaction.id.in_(ids)).delete(synchronize_session=False) if ids else 0
    portfolio_ops.recompute_ids(moved)
    db.session.commit()
    flash(_("%(deleted)s transazioni eliminate.", deleted=deleted) if deleted else _("Nessuna transazione selezionata."),
          "success" if deleted else "warning")
    return back_to("transactions.index")


@transactions_bp.route("/assign-account", methods=["POST"])
def assign_account():
    account_id = request.form.get("account_id", type=int)
    account = db.session.get(Account, account_id) if account_id else None
    changed = accounts.assign(selected_ids(), account.id if account else None)
    if not changed:
        flash(_("Nessuna transazione selezionata."), "warning")
    elif account:
        flash(_("%(changed)s transazioni messe sul conto «%(name)s».", changed=changed, name=account.name), "success")
    else:
        flash(_("%(changed)s transazioni messe senza conto.", changed=changed), "success")
    return back_to("transactions.index")


@transactions_bp.route("/confirm-ai", methods=["POST"])
def confirm_ai():
    """The AI's category is right: take away the «da confermare (AI)» tag (one transaction or the selected ones)."""
    changed = 0
    for tx in Transaction.query.filter(Transaction.id.in_(selected_ids()), Transaction.tags.any(AI_TAG)).all():
        tx.tags = [t for t in tx.tags if t != AI_TAG]
        changed += 1
    db.session.commit()
    if changed:
        flash(ngettext("%(num)d categoria confermata.", "%(num)d categorie confermate.", changed), "success")
    else:
        flash(_("Nessuna transazione da confermare tra quelle selezionate."), "warning")
    return back_to("transactions.index")


# ── Duplicate finder ───────────────────────────────────────────────────────────

@transactions_bp.route("/duplicates")
def duplicates_page():
    sensitivity = request.args.get("sensitivity", "normale")
    sensitivity = sensitivity if sensitivity in duplicates.SENSITIVITY else "normale"
    window = request.args.get("window", type=int)
    window = window if window in (0, 1, 3, 7) else duplicates.DEFAULT_WINDOW_DAYS
    groups = duplicates.find_groups(window, duplicates.SENSITIVITY[sensitivity])
    return render_template("transactions/duplicates.html", groups=groups, sensitivity=sensitivity, window=window)


def _group_ids() -> list[int]:
    ids = form_ids()
    return sorted(t.id for t in Transaction.query.filter(Transaction.id.in_(ids))) if ids else []


@transactions_bp.route("/duplicates/dismiss", methods=["POST"])
def duplicates_dismiss():
    ids = _group_ids()
    if len(ids) >= 2:
        duplicates.dismiss(ids)
        flash(_("Segnate come transazioni diverse: non verranno più proposte come duplicati."), "success")
    return back_to("transactions.duplicates_page")


@transactions_bp.route("/duplicates/keep", methods=["POST"])
def duplicates_keep():
    """Keep one transaction of a group and delete the others."""
    ids = _group_ids()
    keep = request.form.get("keep", type=int)
    if keep not in ids:
        flash(_("Scegli quale transazione tenere."), "error")
    else:
        others = [i for i in ids if i != keep]
        Transaction.query.filter(Transaction.id.in_(others)).delete(synchronize_session=False)
        db.session.commit()
        flash(_("Tenuta 1 transazione, eliminati %(count)s duplicati.", count=len(others)), "success")
    return back_to("transactions.duplicates_page")


# ── Investimenti (22 Nov 2026): the trades of securities, out of the ordinary list ──

@transactions_bp.route("/investments")
def investments_page():
    """The purchases and sales of securities with units, price and commission (the order register), as a tab of
    Transazioni; ?format=csv|xlsx downloads it."""
    from app.routes.portfolio_securities import orders_response
    return orders_response("transactions/investments.html", shared=True)


@transactions_bp.route("/investments/move", methods=["POST"])
def investments_move():
    """Movements of the list that were trades (−5.000 € to the broker for VWCE): for each, the security (one of the
    portfolio, or a new one by its name or ISIN), the units, the price and the commission; «save» moves them."""
    ids = selected_ids()
    rows = (Transaction.query.filter(Transaction.id.in_(ids), investment_moves.ordinary())
            .order_by(Transaction.date.desc(), Transaction.id.desc()).all())
    if not rows:
        flash(_("Seleziona dall'elenco i movimenti da spostare negli investimenti."), "warning")
        return redirect(url_for("transactions.index"))
    errors = {}
    if request.form.get("save"):
        for tx in rows:
            name = request.form.get(f"holding-{tx.id}", "").strip()
            units, price = to_decimal(request.form.get(f"units-{tx.id}")), to_decimal(request.form.get(f"price-{tx.id}"))
            fee = to_decimal(request.form.get(f"fee-{tx.id}"))
            try:
                if not name:
                    raise ValueError(_("Scrivi il titolo (nome, ISIN o ticker)."))
                investment_moves.move(tx, investment_moves.holding_named(name), units, price, fee)
            except ValueError as exc:
                text = str(exc)
                errors[tx.id] = text if " " in text else {
                    "fee": _("La commissione supera l'importo."), "already": _("È già un'operazione su titoli."),
                }.get(text, _("Indica le quote o il prezzo."))
        if not errors:
            db.session.commit()
            flash(ngettext("%(num)d movimento spostato negli investimenti.",
                           "%(num)d movimenti spostati negli investimenti.", len(rows)), "success")
            return redirect(url_for("transactions.investments_page"))
        db.session.rollback()
        rows = Transaction.query.filter(Transaction.id.in_([tx.id for tx in rows])).order_by(
            Transaction.date.desc(), Transaction.id.desc()).all()
    return render_template("transactions/investments_move.html", rows=rows, errors=errors, form=request.form,
                           holdings=Holding.query.order_by(Holding.name).all())


# ── Reversals (storni, F108): an expense and an income that cancel each other ───

@transactions_bp.route("/reversals")
def reversals_page():
    """The possible reversals to confirm, and the ones already linked."""
    return render_template("transactions/reversals.html", pairs=reversals.candidates(), linked=reversals.linked_pairs(),
                           window=reversals.WINDOW_DAYS)


def _pair_from_form() -> tuple[Transaction, Transaction]:
    first = db.get_or_404(Transaction, request.form.get("first", type=int) or 0)
    second = db.get_or_404(Transaction, request.form.get("second", type=int) or 0)
    return first, second


@transactions_bp.route("/reversals/link", methods=["POST"])
def reversal_link():
    first, second = _pair_from_form()
    try:
        reversals.link(first, second)
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "error")
        return back_to("transactions.reversals_page")
    db.session.commit()
    flash(_("Storno collegato: «%(first)s» e «%(second)s» restano nel saldo ma non contano nei totali.",
            first=first.description, second=second.description), "success")
    return back_to("transactions.reversals_page")


@transactions_bp.route("/reversals/dismiss", methods=["POST"])
def reversal_dismiss():
    first, second = _pair_from_form()
    reversals.dismiss(first.id, second.id)
    flash(_("Segnato: non è uno storno, non verrà più proposto."), "success")
    return back_to("transactions.reversals_page")


@transactions_bp.route("/<int:tx_id>/reversal/unlink", methods=["POST"])
def reversal_unlink(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    reversals.unlink(tx)
    db.session.commit()
    flash(_("Storno scollegato: i due movimenti tornano a contare nei totali."), "success")
    return back_to("transactions.reversals_page")


# ── Counterparties of saved transactions, read from the causale ────────────────

@transactions_bp.route("/fill-counterparties", methods=["POST"])
def fill_counterparties():
    """Give a counterparty (and its first tag) to the transactions without one, from the bank's causale."""
    filled = 0
    for tx in Transaction.query.filter(Transaction.counterparty.is_(None), Transaction.type != "transfer"):
        name = merchant.extract(tx.bank_description or tx.description, None if tx.bank_description else tx.notes)
        if not name:
            continue
        tx.counterparty = name
        if name.casefold() not in {t.casefold() for t in tx.tags or []}:
            tx.tags = [name, *(tx.tags or [])]
        filled += 1
    db.session.commit()
    flash(ngettext("%(num)s transazione ha ora la controparte, letta dalla causale.",
                   "%(num)s transazioni hanno ora la controparte, letta dalla causale.", filled) if filled
          else _("Nessuna controparte da aggiungere: le causali non nominano un esercente."), "success" if filled else "info")
    return back_to("transactions.index")


# ── AI classification of saved transactions ──────────────────────────────────

def _unclassified_query():
    return Transaction.query.filter(or_(Transaction.category.is_(None), Transaction.category.in_(["", category_service.FALLBACK, category_service.fallback()])),
                                    ~Transaction.splits.any())


def _classification_text(tx: Transaction) -> str:
    """The bank's causale when available (richest text), else description and notes."""
    return tx.bank_description or " ".join(filter(None, [tx.description, tx.notes]))


def _detail_tags(suggestions: dict) -> list[str]:
    """The broad categories' tags, offered on the page when the AI suggested a detail tag for some row (F32)."""
    if not any(s.tag for s in suggestions.values()):
        return []
    return sorted({t for tags in ai_classification.tags_for(known_categories()).values() for t in tags}, key=str.casefold)


@transactions_bp.route("/classify", methods=["POST"])
def classify():
    """Ask the AI for category/counterparty suggestions and show them for review (nothing is saved). In one go:
    the register's button asks a group at a time instead (classify_ids, classify_batch, classify_review), to show
    its progress; this stays for a browser without scripts."""
    transactions = _to_classify().all()
    if not transactions:
        flash(_("Nessuna transazione da classificare."), "warning")
        return back_to("transactions.index")
    try:
        suggestions = ai_classification.classify(_classification_items(transactions), known_categories())
    except ai_extraction.AIExtractionError as exc:
        flash(_("Classificazione AI non riuscita: %(exc)s", exc=exc), "error")
        return back_to("transactions.index")
    return _classify_page(transactions, suggestions)


def _to_classify():
    """What a classification works on: the selection (ticked rows or the whole search), else the transactions
    without a category; newest first."""
    ids = selected_ids()
    query = Transaction.query.filter(Transaction.id.in_(ids)) if ids else _unclassified_query()
    return query.order_by(Transaction.date.desc(), Transaction.id.desc())


def _classification_items(transactions) -> list[dict]:
    return [{"id": tx.id, "text": _classification_text(tx), "amount": tx.signed_amount} for tx in transactions]


def _classify_page(transactions, suggestions: dict):
    return render_template(
        "transactions/classify.html",
        rows=[(tx, suggestions.get(tx.id)) for tx in transactions],
        model=ai_classification.model_name(),
        categories=known_categories(),
        with_tags=_detail_tags(suggestions),
        next_url=safe_next(),
    )


CLASSIFY_BATCH_MAX = 50  # transactions a single request of the progress window may ask for


@transactions_bp.route("/classify/ids", methods=["POST"])
def classify_ids():
    """F102 in the register: the transactions the classification will work on, in the order of the review page."""
    return jsonify(ids=[row[0] for row in _to_classify().with_entities(Transaction.id)])


@transactions_bp.route("/classify/batch", methods=["POST"])
def classify_batch():
    """One group of the classification under way (JSON in, JSON out); nothing is saved here."""
    body = request.get_json(silent=True)
    ids = body.get("ids") if isinstance(body, dict) else None
    ids = [i for i in ids if isinstance(i, int)][:CLASSIFY_BATCH_MAX] if isinstance(ids, list) else []
    transactions = Transaction.query.filter(Transaction.id.in_(ids)).all() if ids else []
    if not transactions:
        return jsonify(error=_("Nessuna transazione da classificare.")), 400
    try:
        suggestions = ai_classification.classify(_classification_items(transactions), known_categories())
    except ai_extraction.AIExtractionError as exc:
        return jsonify(error=_("Classificazione AI non riuscita: %(exc)s", exc=exc)), 400
    return jsonify(model=ai_classification.model_name(),
                   suggestions={str(tx_id): s.to_dict() for tx_id, s in suggestions.items()})


@transactions_bp.route("/classify/review", methods=["POST"])
def classify_review():
    """The page that reviews the suggestions the groups brought (the model is not asked again, nothing is saved).
    They come back from the browser: a category that is not one of the archive's is dropped, the rest cut to size."""
    try:
        sent = json.loads(request.form.get("suggestions") or "{}")
    except ValueError:
        sent = {}
    allowed = {category_service.resolve(c) for c in known_categories()} | set(known_categories()) | {category_service.fallback()}
    suggestions = {}
    for key, value in sent.items() if isinstance(sent, dict) else []:
        if not str(key).isdigit() or not isinstance(value, dict) or value.get("category") not in allowed:
            continue
        confidence = value.get("confidence")
        suggestions[int(key)] = ai_classification.Suggestion(
            value["category"], str(value.get("counterparty") or "")[:200],
            confidence if confidence in ai_classification.CONFIDENCE else ai_classification.CONFIDENCE[-1],
            from_history=value.get("from_history") is True, tag=str(value.get("tag") or "")[:100])
    ids = form_ids()
    transactions = (Transaction.query.filter(Transaction.id.in_(ids))
                    .order_by(Transaction.date.desc(), Transaction.id.desc()).all()) if ids else []
    if not transactions:
        flash(_("Nessuna transazione da classificare."), "warning")
        return back_to("transactions.index")
    return _classify_page(transactions, suggestions)


@transactions_bp.route("/classify/apply", methods=["POST"])
def classify_apply():
    """Save the suggestions the user kept (possibly edited)."""
    ids = form_ids("apply")
    updated = 0
    for tx in Transaction.query.filter(Transaction.id.in_(ids)).all() if ids else []:
        category = (request.form.get(f"category-{tx.id}") or "").strip()
        counterparty = (request.form.get(f"counterparty-{tx.id}") or "").strip()
        if not category or tx.splits:  # a split made by hand is not overwritten
            continue
        tx.category = category
        tags = [t for t in (tx.tags or []) if t != AI_TAG]
        if counterparty:
            # the counterparty goes first among the tags (replacing the previous one), as in the form
            tags = [counterparty] + [t for t in tags if t.casefold() not in (counterparty.casefold(), (tx.counterparty or "").casefold())]
            tx.counterparty = counterparty
        detail = (request.form.get(f"tag-{tx.id}") or "").strip()
        if detail and detail.casefold() not in {t.casefold() for t in tags}:
            tags.append(detail)  # the detail of a broad category (F32), as the AI suggested it or corrected
        if category == request.form.get(f"suggested-{tx.id}"):
            tags.append(AI_TAG)  # accepted as suggested: easy to find and double-check later
        tx.tags = tags
        updated += 1
    db.session.commit()
    flash(_("%(updated)s transazioni aggiornate.", updated=updated) if updated else _("Nessuna modifica applicata."), "success" if updated else "warning")
    return back_to("transactions.index")


from app.routes import transactions_api  # noqa: E402,F401 - registers the API routes on transactions_bp
