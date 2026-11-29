"""Where the money goes: a Sankey diagram (income categories → total → expenses and savings).

22 Nov 2026: the server gives the figures only; the page draws them on the block's real size (static/js/sankey.js),
again whenever the block changes size, with as many categories as the width allows (the rest in «Altre»).
UI-70 (29 Nov 2026): every node says what it is (`kind`), so the page colours it by meaning, and its share of the
middle; the figures of the month and of the month before make the totals row of the card's header."""
from datetime import date, timedelta

from sqlalchemy import and_, func

from app.extensions import db
from app.models.transaction import Transaction
from app.services.analytics import OTHER, category_breakdown
from app.services.i18n import N_, tr

SIDE = 30  # categories sent for each side, biggest first; the rest add up in «Altre» (the page groups further)
SAVINGS = N_("Risparmio")
FROM_SAVINGS = N_("Dai risparmi")  # spent more than earned: the gap is taken from savings
INVESTED = N_("Investimenti")  # 23 Nov 2026: securities bought (less those sold), with their commissions
SOLD = N_("Vendite di titoli")  # more sold than bought: money that came back from the securities
# what a node is: a category of income or expense, the money into or out of securities, the saving, the gap taken
# from the savings, or the small categories added up
KINDS = ("income", "expense", "invest", "sold", "saving", "from_savings", "other")


def invested(start: date, end: date) -> float:
    """The money put into securities in [start, end): purchases less sales, plus the trades' commissions."""
    size = func.abs(func.coalesce(Transaction.amount_base, Transaction.amount))
    when = and_(Transaction.date >= start, Transaction.date < end)
    trades = db.session.query(Transaction.units > 0, func.sum(size)).filter(
        when, Transaction.holding_id.isnot(None), Transaction.units.isnot(None)).group_by(Transaction.units > 0).all()
    fees = db.session.query(func.sum(size)).filter(when, Transaction.fee_for_id.isnot(None)).scalar() or 0
    bought = sum(float(total or 0) for buying, total in trades if buying)
    sold = sum(float(total or 0) for buying, total in trades if not buying)
    return round(bought - sold + float(fees), 2)


def _side(items: list[dict]) -> list[tuple[str, float, list]]:
    """The categories of one side, biggest first, and «Altre» with the ones it adds up: (name, amount, members)."""
    shown = [(i["category"], i["amount"], []) for i in items[:SIDE] if i["amount"] > 0]
    rest = [i for i in items[SIDE:] if i["amount"] > 0]
    total = sum(i["amount"] for i in rest)
    return shown + ([(OTHER, total, rest)] if total > 0 else [])


def _node(name: str, amount: float, kind: str, members: list | None = None) -> dict:
    """A node of one side: its label (translated), amount, kind, and the category it opens (None: not a real one);
    «Altre» also says how many categories it adds up and which (the page lists them in its tooltip)."""
    node = {"label": str(tr(name)), "amount": round(amount, 2), "kind": kind,
            "category": name if kind in ("income", "expense") else None}
    if kind == "other":
        node["count"] = len(members or [])
        node["items"] = [{"label": str(tr(i["category"])), "amount": round(i["amount"], 2)} for i in members or []]
    return node


def figures(start: date, end: date) -> dict:
    """The month's figures of the totals row: income and expense categories, the money into securities (less the
    sales), and what is left (negative: taken from the savings), with its share of what came in."""
    income = sum(i["amount"] for i in category_breakdown(start, end, "income") if i["amount"] > 0)
    spent = sum(i["amount"] for i in category_breakdown(start, end, "expense") if i["amount"] > 0)
    put_in = invested(start, end)
    came_in = income + max(-put_in, 0)
    saved = came_in - spent - max(put_in, 0)
    return {"income": round(income, 2), "spent": round(spent, 2), "invested": put_in, "saved": round(saved, 2),
            "rate": round(saved / came_in * 100, 1) if came_in > 0 else None}


def flow(start: date, end: date) -> dict | None:
    """
    The money of [start, end): income categories (left) → the middle → expense categories (right), biggest first;
    «Altre» after the categories, then the securities and, last, the savings on the right (or, when more was spent
    than earned, «Dai risparmi» on the left). None when nothing moved. `previous`: the figures of the month before.
    """
    incomes = _side(category_breakdown(start, end, "income"))
    expenses = _side(category_breakdown(start, end, "expense"))
    total_in, total_out = sum(a for _, a, _n in incomes), sum(a for _, a, _n in expenses)
    put_in = invested(start, end)
    if not total_in and not total_out and not put_in:
        return None
    left = [_node(name, amount, "other" if name == OTHER else "income", members) for name, amount, members in incomes]
    right = [_node(name, amount, "other" if name == OTHER else "expense", members) for name, amount, members in expenses]
    income, spent = total_in, total_out
    # the money into securities goes out on the right, next to the expenses (not a spending: an investment); more
    # sold than bought comes in on the left
    if put_in > 0:
        right.append(_node(INVESTED, put_in, "invest"))
        total_out += put_in
    elif put_in < 0:
        left.append(_node(SOLD, -put_in, "sold"))
        total_in += -put_in
    if total_in > total_out:
        right.append(_node(SAVINGS, total_in - total_out, "saving"))
    elif total_out > total_in:
        left.append(_node(FROM_SAVINGS, total_out - total_in, "from_savings"))
    # the middle is what passes through: the income, or the expenses when part of them came from the savings
    through = max(total_in, total_out)
    middle = {"label": str(tr(N_("Entrate") if total_in >= total_out else N_("Uscite"))), "amount": round(through, 2),
              "kind": "income" if total_in >= total_out else "expense"}
    for node in left + right:
        node["share"] = round(node["amount"] / through * 100, 1) if through else 0.0
    first = start.replace(day=1)
    before = (first - timedelta(days=1)).replace(day=1)
    saved = round(total_in - total_out, 2)
    return {"incomes": left, "expenses": right, "middle": middle, "other": str(tr(OTHER)),
            "total_in": round(total_in, 2), "total_out": round(total_out, 2),
            "income": round(income, 2), "spent": round(spent, 2), "invested": put_in, "saved": saved,
            "rate": round(saved / total_in * 100, 1) if total_in > 0 else None,
            "previous": figures(before, first)}
