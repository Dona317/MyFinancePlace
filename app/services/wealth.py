"""
Net worth: cash from the transactions, investments and other assets, debts and their amortization plans.
Feeds the Balance Sheet, the dashboard KPIs, Portfolio, Debt and the Snapshots.
"""
import bisect
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from flask_babel import gettext as _
from sqlalchemy import case, false, func

from app.extensions import db
from app.models.account import Account
from app.models.personal_loan import PersonalLoan
from app.models.transaction import Transaction
from app.models.wealth import Debt, Holding, HoldingPrice, Snapshot
from app.services import (
    accounts,
    asset_classes,
    currency,
    fund_facts,
    holding_moves,
    market_data,
    request_cache,
    settings_store,
)
from app.services.i18n import N_
from app.services.periods import add_months, last_complete_months
from app.services.totals import LINE_CATEGORY, LINE_VALUE, lines_query, value_total

# ── Asset classes and how the Balance Sheet groups them ────────────────────────

INVESTMENTS = N_("Portafoglio investimenti")
ASSET_CLASSES = {
    # class: (balance-sheet line, is it part of the investment portfolio?)
    N_("Azione"):          (INVESTMENTS, True),
    N_("ETF"):             (INVESTMENTS, True),
    N_("Fondo comune"):    (INVESTMENTS, True),    # a mutual fund (OICR), priced at its NAV
    N_("Fondo assicurativo"): (INVESTMENTS, True),  # an insurance fund (unit-linked, ramo I/III), valued by hand
    N_("Obbligazione"):    (INVESTMENTS, True),
    N_("Criptovaluta"):    (INVESTMENTS, True),
    N_("Derivato"):        (INVESTMENTS, True),   # options, futures, certificates: quantity × multiplier × price
    N_("Conto Risparmio"): (N_("Conti deposito e risparmio"), False),
    N_("Fondo Pensione"):  (N_("Previdenza complementare"), False),
    N_("Immobile"):        (N_("Immobili"), False),
    N_("Veicolo"):         (N_("Altri beni"), False),           # F22: valued as it loses value
    N_("Oggetti di valore"): (N_("Altri beni"), False),         # gold, jewels, art, collections
    N_("Altro"):           (N_("Altri beni"), False),
}
CURRENT_ASSET_LINES = (N_("Liquidità"), N_("Conti deposito e risparmio"))

DEBT_TYPES = [N_("Mutuo"), N_("Prestito Personale"), N_("Prestito Auto"), N_("Carta di Credito"), N_("Prestito Studentesco"), N_("Altro")]

OPENING_CASH_SETTING = "balance.opening_cash"
MAX_PLAN_MONTHS = 12 * 100  # a plan that never ends (installment below the interest) stops here


def _money(value) -> float:
    return round(float(value or 0), 2)


# ── Cash ───────────────────────────────────────────────────────────────────────

def opening_cash() -> float:
    """Money on the accounts before the first recorded transaction (set in the Balance Sheet)."""
    try:
        return float(settings_store.get(OPENING_CASH_SETTING) or 0)
    except ValueError:
        return 0.0


def cash_balance(on: date | None = None) -> float:
    """
    Opening balance (general + each account's) + income − expenses up to and including `on`. Transfers move money
    between own accounts, except those linked to an investment: buying one (from an account, to no account) takes
    the money out of the cash — it is counted in the portfolio — and selling one (to an account) brings it back.
    """
    value = func.abs(Transaction.amount_base)
    investing = (Transaction.type == "transfer") & Transaction.holding_id.isnot(None)
    bought = investing & Transaction.counter_account_id.is_(None)
    sold = investing & Transaction.account_id.is_(None) & Transaction.counter_account_id.isnot(None)
    # F30: income and expenses on a Debiti account change what is owed, not the cash; a giroconto from a Debiti
    # account to another one brings cash (a loan received), one to it takes cash (a debt paid back)
    debts = accounts.debt_ids()
    on_debt = Transaction.account_id.in_(debts) if debts else false()
    to_debt = Transaction.counter_account_id.in_(debts) if debts else false()
    borrowed = (Transaction.type == "transfer") & on_debt & Transaction.counter_account_id.isnot(None) & ~to_debt
    repaid = (Transaction.type == "transfer") & to_debt & Transaction.account_id.isnot(None) & ~on_debt
    flows = Transaction.type.in_(["income", "expense"]) & (Transaction.account_id.is_(None) | ~on_debt)
    signed = func.sum(case((borrowed, value), (repaid, -value), (Transaction.type == "expense", -value), (bought, -value),
                           (sold, value), else_=value))
    query = db.session.query(func.coalesce(signed, 0)).filter(flows | bought | sold | borrowed | repaid)
    if on is not None:
        query = query.filter(Transaction.date <= on)
    return _money(opening_cash() + accounts.opening_total() + float(query.scalar()))


# ── Debts: French amortization (constant monthly installment) ──────────────────

@dataclass
class Installment:
    number: int
    due: date
    payment: float
    interest: float
    principal: float
    balance: float


def installment(debt: Debt) -> float | None:
    """The monthly installment: the one entered, or the one that repays the principal over the term."""
    if debt.monthly_payment:
        return float(debt.monthly_payment)
    if not debt.term_months:
        return None
    principal, rate = float(debt.principal or 0), float(debt.annual_rate or 0) / 1200
    if rate == 0:
        return round(principal / debt.term_months, 2)
    return round(principal * rate / (1 - (1 + rate) ** -debt.term_months), 2)


def schedule(debt: Debt) -> list[Installment]:
    """Every installment from the first (one month after the start) until the debt is repaid."""
    payment = installment(debt)
    if not payment or not debt.start_date:
        return []
    rate = float(debt.annual_rate or 0) / 1200
    balance = float(debt.principal or 0)
    plan = []
    number = 0
    while balance > 0.005 and number < MAX_PLAN_MONTHS:
        number += 1
        interest = round(balance * rate, 2)
        if payment <= interest:  # the installment doesn't even cover the interest: the debt never ends
            break
        paid = min(payment, balance + interest)
        balance = round(balance + interest - paid, 2)
        plan.append(Installment(number, add_months(debt.start_date, number), round(paid, 2),
                                interest, round(paid - interest, 2), max(balance, 0.0)))
    return plan


def never_ends(debt: Debt) -> bool:
    payment = installment(debt)
    rate = float(debt.annual_rate or 0) / 1200
    return bool(payment) and payment <= float(debt.principal or 0) * rate


def balance_on(debt: Debt, on: date | None = None, plan: list[Installment] | None = None) -> float:
    """
    Outstanding balance on a date. Today: the balance the user entered, if any; otherwise the plan says
    how much is left after the installments already due. Without a plan, the whole principal.
    """
    today = date.today()
    on = on or today
    if debt.account_id and on <= today:  # F34: a loan with its own account — what the account still owes
        return _money(max(0.0, -accounts.balance(debt.account, on)))
    if debt.balance is not None and on >= today:
        return _money(debt.balance)
    if debt.start_date and on < debt.start_date:
        return 0.0
    plan = schedule(debt) if plan is None else plan
    if not plan:
        return _money(debt.balance if debt.balance is not None else debt.principal)
    paid = [row for row in plan if row.due <= on]
    return _money(paid[-1].balance if paid else debt.principal)


# ── F34: a loan received as an account of its own ─────────────────────────────

LOAN_CATEGORY = "Prestito"
INTEREST_TAG = "Interessi"


def open_loan_account(debt: Debt) -> Account:
    """The debt account of a loan (named after it), made the first time."""
    if debt.account is not None:
        return debt.account
    name, number = debt.name, 2
    while Account.query.filter_by(name=name).first() is not None:
        name, number = f"{debt.name} {number}", number + 1
    debt.account = Account(name=name, kind="debt", currency=currency.base(), notes=_("Conto del prestito «%(name)s»", name=debt.name))
    db.session.add(debt.account)
    db.session.flush()
    return debt.account


def loan_received(debt: Debt, bank: Account, on: date | None = None) -> Transaction:
    """The money of the loan arrives on `bank`: a giroconto from the loan's account (not an income)."""
    account = open_loan_account(debt)
    tx = Transaction(date=on or debt.start_date or date.today(), amount=debt.principal, currency=account.currency,
                     type="transfer", category="Giroconto", account_id=account.id, counter_account_id=bank.id,
                     debt_id=debt.id, description=_("Prestito ricevuto: %(name)s", name=debt.name), tags=[])
    db.session.add(tx)
    return tx


def loan_payment(debt: Debt, bank: Account, amount, on: date | None = None) -> list[Transaction]:
    """An installment paid from `bank`: the interest the plan gives for that month is an expense («Prestito»,
    tag «Interessi»), the rest goes back to the loan's account and lowers the debt. Without a plan (or at zero
    interest) all of it is capital."""
    on = on or date.today()
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError(_("La rata deve essere maggiore di zero."))
    account = open_loan_account(debt)
    due = [row for row in schedule(debt) if (row.due.year, row.due.month) == (on.year, on.month)]
    interest = min(Decimal(str(due[0].interest)), amount) if due and debt.annual_rate else Decimal(0)
    rows = []
    if interest:
        rows.append(Transaction(date=on, amount=interest, currency=bank.currency, type="expense", category=LOAN_CATEGORY,
                                account_id=bank.id, debt_id=debt.id, tags=[INTEREST_TAG],
                                description=_("Interessi: %(name)s", name=debt.name)))
    if amount - interest:
        rows.append(Transaction(date=on, amount=amount - interest, currency=bank.currency, type="transfer",
                                category="Giroconto", account_id=bank.id, counter_account_id=account.id, debt_id=debt.id,
                                tags=[], description=_("Rata: %(name)s", name=debt.name)))
    db.session.add_all(rows)
    return rows


def interest_between(debt: Debt, start: date, end: date, plan: list[Installment] | None = None) -> float:
    plan = schedule(debt) if plan is None else plan
    return _money(sum(row.interest for row in plan if start <= row.due < end))


def debt_summary(debt: Debt, today: date | None = None) -> dict:
    today = today or date.today()
    plan = schedule(debt)
    remaining = [row for row in plan if row.due > today]
    balance = balance_on(debt, today, plan)
    principal = float(debt.principal or 0)
    return {
        "debt": debt,
        "installment": installment(debt),
        "balance": balance,
        "repaid_pct": round(min(max((principal - balance) / principal * 100, 0), 100), 1) if principal else 0.0,
        "end_date": plan[-1].due if plan else None,
        "months_left": len(remaining),
        "interest_left": _money(sum(row.interest for row in remaining)),
        "interest_ytd": interest_between(debt, date(today.year, 1, 1), today + timedelta(days=1), plan),
        "never_ends": never_ends(debt),
        "short_term": debt.type == "Carta di Credito" or bool(plan and len(remaining) <= 12 and remaining),
    }


CONTRACT_GAP = 0.01  # the contract's line is drawn only when it is more than 1 % of today's debt away from the real one
PAYOFF_SHOWN = 3  # the debts listed under the chart


def _month_gap(first: date, later: date) -> int:
    return (later.year - first.year) * 12 + later.month - first.month


def _repay(balance: float, rate: float, payment: float, first: date) -> list[tuple[date, float, float]]:
    """French amortization from `balance`: (due date, balance after it, interest) of each installment from `first`."""
    rows, number = [], 0
    while balance > 0.005 and number < MAX_PLAN_MONTHS:
        interest = round(balance * rate, 2)
        paid = min(payment, balance + interest)
        balance = round(balance + interest - paid, 2)
        rows.append((add_months(first, number), max(balance, 0.0), interest))
        number += 1
    return rows


def _by_month(level: float, path: list[tuple[date, float]], today: date, span: int) -> list[float]:
    """What is owed today (the first point, `level`) and at the end of each of the next `span` months, along `path`:
    (due date, balance after it) of the installments after today, oldest first. An installment still due this month
    is in the next month's point, which is the first after today."""
    out, at = [level], 0
    for k in range(1, span + 1):
        while at < len(path) and _month_gap(today, path[at][0]) <= k:
            level = path[at][1]
            at += 1
        out.append(level)
    return out


def _paths(today: date) -> tuple[list, list[dict], list[dict]]:
    """The debts owed today: those with a plan that ends — (real path, contract, row, debt) — those whose installment
    does not cover the interest, and those without an installment (payoff)."""
    planned, no_plan, never = [], [], []
    for debt in debts(by_name=True):
        summary = debt_summary(debt, today)
        owed = summary["balance"]
        if owed <= 0:
            continue
        rate, payment = float(debt.annual_rate or 0) / 1200, summary["installment"]
        row = {"id": debt.id, "name": debt.name, "balance": _money(owed), "rate": float(debt.annual_rate or 0)}
        if not payment:
            no_plan.append({**row, "state": "no_plan"})
            continue
        if payment <= round(owed * rate, 2):
            never.append({**row, "state": "never"})
            continue
        plan = schedule(debt)
        ahead = [r for r in plan if r.due > today]
        real = _repay(owed, rate, payment, ahead[0].due if ahead else add_months(today, 1))
        if plan:  # the contract: the plan's balance today and after each installment still to come
            signed_today = next((r.balance for r in reversed(plan) if r.due <= today), float(debt.principal or 0))
            signed = (signed_today, [(r.due, r.balance) for r in ahead])
        else:  # an installment without a dated plan: no contract to compare, the real path stands for it
            signed = (owed, [(due, left) for due, left, _i in real])
        row.update(state="ok", end=real[-1][0].strftime("%m/%Y"), months=len(real),
                   interest_left=_money(sum(i for _due, _left, i in real)), installment=payment)
        planned.append((real, signed, row, debt))
    return planned, no_plan, never


def payoff_paths(today: date | None = None, span: int = 120) -> list[dict]:
    """The debts with a plan that ends, each one's curve of payoff() (what is owed today, then at the end of each of
    the next `span` months), its installment and whether its movements are on a loan account (F34: the capital of
    the installment is a giroconto, not an expense). The projection of the net worth (planning.net_worth_path)."""
    today = today or date.today()
    found, _no_plan, _never = _paths(today)
    return [{"id": row["id"], "installment": row["installment"], "account": bool(debt.account_id),
             "path": _by_month(row["balance"], [(due, left) for due, left, _i in real], today, span)}
            for real, _signed, row, debt in found]


def payoff(today: date | None = None) -> dict:
    """P5 (GRAFICI_IN_ARRIVO): the debts from what is really owed today down to zero, month by month — the plan's
    installment and rate applied to today's balance (the one typed, the loan's account, else the plan's), from the
    first installment still due (the month after today when the plan has none left). The contract (the plan as
    signed) is the comparison, shown only when it is more than 1 % away. A debt without an installment is «senza
    piano», one whose installment does not cover the interest never ends: both are left out of the curve and listed.
    `other_debts`: the «Debiti vari» and what is owed to people, which have no plan. JSON-safe: only numbers and
    strings (dates as «mm/aa», «mm/aaaa» or ISO)."""
    today = today or date.today()
    found, no_plan, never = _paths(today)
    planned = [(real, signed, row) for real, signed, row, _debt in found]
    # at least one month: a last installment still due this month is in the next month's point (_by_month), so the
    # curve has its two points — today and zero — instead of today alone
    months = max((max(_month_gap(today, real[-1][0]), 1) for real, _s, _r in planned), default=0)
    span = max([months] + [_month_gap(today, path[-1][0]) for _real, (_l, path), _r in planned if path])
    residual, contract = [0.0] * (span + 1), [0.0] * (span + 1)
    for real, (level, path), row in planned:
        for k, value in enumerate(_by_month(row["balance"], [(due, left) for due, left, _i in real], today, span)):
            residual[k] += value
        for k, value in enumerate(_by_month(level, path, today, span)):
            contract[k] += value
    residual, contract = [_money(v) for v in residual], [_money(v) for v in contract]
    if not planned or max(abs(c - r) for c, r in zip(contract, residual)) <= CONTRACT_GAP * residual[0]:
        contract, residual = None, residual[:months + 1]  # the same as the real one: no dashed line, to the real end
    end = max((real[-1][0] for real, _s, _r in planned), default=None)
    picture = debt_picture(today)
    rows = sorted((row for _real, _s, row in planned), key=lambda r: -r["balance"]) + never + no_plan
    labels = [_("Oggi")] + [add_months(today.replace(day=1), k).strftime("%m/%y") for k in range(1, len(residual))]
    return {
        "labels": labels if planned else [], "residual": residual if planned else [], "contract": contract,
        "total_today": picture["section"],
        "end": end.isoformat() if end else None, "end_label": end.strftime("%m/%Y") if end else None,
        "interest_left": _money(sum(row["interest_left"] for _real, _s, row in planned)),
        "debts": rows[:PAYOFF_SHOWN], "more": max(len(rows) - PAYOFF_SHOWN, 0), "count": len(rows),
        "no_plan": _money(sum(r["balance"] for r in no_plan)), "never_ends": _money(sum(r["balance"] for r in never)),
        "other_debts": _money(picture["extra"] + _people_balances(today)[1]),
    }


def monthly_installments(today: date | None = None) -> float:
    """Sum of the installments of the debts still being repaid."""
    summaries = [debt_summary(d, today) for d in debts()]
    return _money(sum(s["installment"] or 0 for s in summaries if s["balance"] > 0))


def monthly_average_income(today: date | None = None, months: int = 12) -> float:
    start, end = last_complete_months(today or date.today(), months)
    return value_total(Transaction.type == "income", Transaction.date >= start, Transaction.date < end) / months


# ── Portfolio ──────────────────────────────────────────────────────────────────

def holdings_on(on: date | None = None) -> list[Holding]:
    """Holdings owned on a date (bought on or before it; no purchase date = always owned)."""
    store = request_cache.data()
    if "holdings" not in store:
        store["holdings"] = Holding.query.order_by(Holding.asset_class, Holding.name).all()
    return [h for h in store["holdings"] if on is None or h.purchase_date is None or h.purchase_date <= on]


def debts(by_name: bool = False) -> list[Debt]:
    """The debts of the Debiti section, read once per request (a series asks for them at every month-end)."""
    store, key = request_cache.data(), "debts_by_name" if by_name else "debts"
    if key not in store:
        store[key] = (Debt.query.order_by(Debt.name) if by_name else Debt.query).all()
    return list(store[key])


# ── Price history (F5) ─────────────────────────────────────────────────────────

def prices_on(on: date) -> dict[int, float]:
    """{holding id: its latest recorded price on or before `on`} — one query for every holding; the close stored
    in the market data store when it is newer (Fase 2: the daily history of ETF, shares and funds in euro)."""
    store = request_cache.data()
    asked = store.setdefault("prices_on", {})
    if on not in asked:
        asked[on] = market_data.overlay(_recorded_prices(on, store, first=not asked), on)
    return asked[on]


def _recorded_prices(on: date, store: dict, first: bool) -> dict[int, tuple[date, float]]:
    """{holding id: (day, price)} of the latest price recorded on or before `on`. The first date a request asks for
    costs one query; a page that asks for a second one is drawing a series (a value per month-end), so the whole
    history is read once and every further date is answered from memory."""
    if first:
        latest = (db.session.query(HoldingPrice.holding_id, func.max(HoldingPrice.on).label("on"))
                  .filter(HoldingPrice.on <= on).group_by(HoldingPrice.holding_id).subquery())
        rows = (db.session.query(HoldingPrice.holding_id, HoldingPrice.on, HoldingPrice.price)
                .join(latest, (HoldingPrice.holding_id == latest.c.holding_id) & (HoldingPrice.on == latest.c.on)))
        return {holding_id: (day, float(price)) for holding_id, day, price in rows}
    history = store.get("price_history")
    if history is None:
        history = store["price_history"] = {}
        for holding_id, day, price in (db.session.query(HoldingPrice.holding_id, HoldingPrice.on, HoldingPrice.price)
                                       .order_by(HoldingPrice.holding_id, HoldingPrice.on)):
            days, prices = history.setdefault(holding_id, ([], []))
            days.append(day)
            prices.append(float(price))
    found = {}
    for holding_id, (days, prices) in history.items():
        at = bisect.bisect_right(days, on)
        if at:
            found[holding_id] = (days[at - 1], prices[at - 1])
    return found


def units_after(on: date) -> dict[int, float]:
    """Units bought minus sold after `on`, by holding: what is held today less these is what was held then (the
    trades are read once per request, each date answered once)."""
    store = request_cache.data().setdefault("units_after", {})
    if on not in store:
        totals: dict[int, Decimal] = defaultdict(Decimal)
        for trade in holding_moves.trades():
            if trade.date > on:
                totals[trade.holding_id] += trade.units
        store[on] = {hid: float(units) for hid, units in totals.items()}
    return store[on]


def held_units(holding: Holding, on: date) -> float:
    """P8 (GRAFICI_IN_ARRIVO): the units a holding had at the end of `on` — today's quantity less the trades since,
    × its multiplier. A holding sold out since then still has what it held; one bought later has none."""
    quantity = float(holding.quantity or 0) - units_after(on).get(holding.id, 0.0)
    return quantity * float(holding.multiplier if holding.multiplier is not None else 1)


def value_on(holding: Holding, on: date | None, prices: dict[int, float] | None = None) -> float:
    """The holding's value on a date: the units it had then (P8: not today's) at the latest price recorded by then;
    with no price recorded, at its current price. Today and later: its value now."""
    if on is None or on >= date.today():
        return holding.value
    price = (prices if prices is not None else prices_on(on)).get(holding.id)
    return held_units(holding, on) * (price if price is not None else holding.price)


def record_price(holding: Holding, price, on: date | None = None, native=None, currency: str | None = None) -> None:
    """Add (or correct) the price of a day; the newest one is also the holding's current price. `native` and
    `currency` (F43): the price as quoted, when not in euro; the rate used is kept with it."""
    on = on or date.today()
    point = HoldingPrice.query.filter_by(holding_id=holding.id, on=on).first()
    if point is None:
        point = HoldingPrice(holding_id=holding.id, on=on, price=price)
        db.session.add(point)
    else:
        point.price = price
    if native is not None and currency and currency != "EUR" and Decimal(str(native)) > 0:
        point.price_ccy, point.currency = native, currency[:3]
        point.fx_rate = (Decimal(str(price)) / Decimal(str(native))).quantize(Decimal("0.00000001"))
    else:  # a price in euro (typed, a trade's): the day's euro price is this one, with no quote in another currency
        point.price_ccy = point.currency = point.fx_rate = None
    if holding.price_date is None or on >= holding.price_date:
        holding.current_price, holding.price_date = price, on


def remove_price(point: HoldingPrice) -> None:
    """Delete a recorded price; the holding's current price follows what is left (or stays as it was)."""
    holding = db.session.get(Holding, point.holding_id)
    db.session.delete(point)
    db.session.flush()
    newest = HoldingPrice.query.filter_by(holding_id=holding.id).order_by(HoldingPrice.on.desc()).first()
    if newest is not None:
        holding.current_price, holding.price_date = newest.price, newest.on


def price_history(holding: Holding) -> list[HoldingPrice]:
    return HoldingPrice.query.filter_by(holding_id=holding.id).order_by(HoldingPrice.on).all()


def parse_prices(text: str) -> tuple[list[tuple[date, object]], list[str]]:
    """Lines «date;price» (or separated by a tab or a space; Italian or ISO dates) pasted from a spreadsheet or a CSV:
    the readable ones, and the lines that could not be read."""
    from app.services.parsing import to_date, to_decimal

    points, unread = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        # «;» or a tab between the two (a comma would be ambiguous with Italian decimals), else a space
        parts = re.split(r"[;\t]", line, maxsplit=1) if re.search(r"[;\t]", line) else line.split(None, 1)
        parts = [p.strip() for p in parts]
        when = to_date(parts[0]) if parts else None
        price = to_decimal(parts[1]) if len(parts) > 1 else None
        if when is None or price is None or price <= 0:
            unread.append(line.strip()[:40])
            continue
        points.append((when, price))
    return points, unread


def portfolio_summary(holdings: list[Holding]) -> dict:
    invested = [h for h in holdings if ASSET_CLASSES.get(h.asset_class, ("", False))[1]]
    cost = sum(h.cost for h in holdings)
    value = sum(h.value for h in holdings)
    allocation = defaultdict(float)
    by_class = defaultdict(float)  # F70: by asset class (azionario, obbligazionario, oro…), not by instrument
    for h in holdings:
        allocation[h.asset_class] += h.value
        by_class[asset_classes.of(h)] += h.value
    return {
        "value": _money(value),
        "cost": _money(cost),
        "gain": _money(value - cost),
        "gain_pct": round((value - cost) / cost * 100, 2) if cost else 0.0,
        "investments_value": _money(sum(h.value for h in invested)),
        "allocation": sorted(allocation.items(), key=lambda item: item[1], reverse=True),
        "classes": sorted(by_class.items(), key=lambda item: item[1], reverse=True),
        "domiciles": fund_facts.by_domicile(holdings),  # by the fund's domicile (sede): Irlanda, Lussemburgo…
    }


def dividends(start: date, end: date) -> float:
    """Income recorded under a dividend or coupon category."""
    total = (lines_query(func.coalesce(func.sum(LINE_VALUE), 0))
             .filter(Transaction.type == "income", Transaction.date >= start, Transaction.date < end,
                     func.lower(LINE_CATEGORY).op("~")("dividend|cedol")).scalar())
    return _money(float(total))


# ── Assets bought with a debt (F20) ────────────────────────────────────────────

def financed_assets(on: date | None = None) -> list[dict]:
    """The assets a debt is linked to: value, what is still owed on them, the part really owned (equity)."""
    on = on or date.today()
    owed = defaultdict(float)
    debts = defaultdict(list)
    for debt in Debt.query.filter(Debt.holding_id.isnot(None)).order_by(Debt.name):
        owed[debt.holding_id] += debt_summary(debt, on)["balance"]
        debts[debt.holding_id].append(debt)
    rows = []
    for holding in Holding.query.filter(Holding.id.in_(list(owed))).order_by(Holding.name):
        value = _money(holding.value)
        equity = _money(value - owed[holding.id])
        rows.append({"holding": holding, "debts": debts[holding.id], "value": value, "owed": _money(owed[holding.id]),
                     "equity": equity, "owned_pct": round(equity / value * 100, 1) if value else None})
    return rows


# ── Balance Sheet ──────────────────────────────────────────────────────────────

PEOPLE_OWE_ME, I_OWE_PEOPLE = N_("Crediti verso persone"), N_("Debiti verso persone")
OTHER_DEBTS = N_("Debiti vari")  # F40: what the Debiti account owes beyond the debts of the Debiti section


def debt_picture(on: date | None = None) -> dict:
    """F40: «Debiti totali» is the total of the Debiti section (loans, mortgages, cards). The Debiti account holds
    what its transactions explain; the rest of the total, which no transaction explains but must exist for the
    accounts to balance, is its «residuo non spiegato». When the account owes more than the section (debts written
    only as transactions) the difference is a debt of its own, «Debiti vari», and it is part of the total too: the
    same debt is never counted twice."""
    today = on or date.today()
    section = round(sum(max(0.0, debt_summary(d, today)["balance"]) for d in debts()), 2)
    explained = accounts.owed(on)
    return {"section": section, "explained": explained, "residual": round(max(0.0, section - explained), 2),
            "extra": round(max(0.0, explained - section), 2), "total": round(max(section, explained), 2)}


def _people_balances(on: date) -> tuple[float, float]:
    """What people owe me and what I owe them on a date (services.personal_loans)."""
    rows = (db.session.query(PersonalLoan.person, func.sum(PersonalLoan.amount)).filter(PersonalLoan.date <= on)
            .group_by(PersonalLoan.person))
    balances = [float(total or 0) for _person, total in rows]
    return sum(b for b in balances if b > 0), -sum(b for b in balances if b < 0)


def balance_sheet(on: date | None = None) -> dict:
    """
    Assets and liabilities on a date. Holdings are valued with the units they had that day (P8, 29 Nov 2026: before,
    today's units — a holding sold since vanished from the past, one bought later swelled it) at the latest price
    recorded by then (their current price when none was); debts follow their amortization plan, plus the «Debiti
    vari» and the money between people; cash is the balance of the transactions. The one net worth of the app: the
    card, «Andamento del patrimonio», Crescita, the bridge of the period and the projection all read it.
    """
    today = date.today()
    on = on or today
    assets = defaultdict(float)
    assets["Liquidità"] = cash_balance(on)
    prices = prices_on(on) if on < today else {}
    for h in holdings_on(on):
        assets[ASSET_CLASSES.get(h.asset_class, ("Altri beni", False))[0]] += value_on(h, on, prices)

    liabilities = defaultdict(float)
    debt_rows = []
    for debt in debts(by_name=True):
        summary = debt_summary(debt, on)
        if summary["balance"] <= 0:
            continue
        if debt.type == "Carta di Credito":
            line = N_("Carte di credito")
        elif summary["short_term"]:
            line = N_("Prestiti in scadenza entro 12 mesi")
        elif debt.type == "Mutuo":
            line = N_("Mutui")
        else:
            line = N_("Prestiti a lungo termine")
        liabilities[line] += summary["balance"]
        debt_rows.append({"name": debt.name, "type": debt.type, "line": line, "balance": summary["balance"]})
    picture = debt_picture(on)
    other_debts = picture["extra"]  # F40: only what the Debiti section does not already count
    if other_debts:
        liabilities[OTHER_DEBTS] += other_debts
    owed, owing = _people_balances(on)  # F22: money between people
    if owed:
        assets[PEOPLE_OWE_ME] += owed
    if owing:
        liabilities[I_OWE_PEOPLE] += owing

    current_assets = {k: _money(v) for k, v in assets.items() if k in CURRENT_ASSET_LINES}
    other_assets = {k: _money(v) for k, v in assets.items() if k not in CURRENT_ASSET_LINES and v}
    current_liabilities = {k: _money(v) for k, v in liabilities.items()
                           if k in ("Carte di credito", "Prestiti in scadenza entro 12 mesi", I_OWE_PEOPLE, OTHER_DEBTS)}
    long_liabilities = {k: _money(v) for k, v in liabilities.items() if k not in current_liabilities}

    total_assets = _money(sum(assets.values()))
    total_liabilities = _money(sum(liabilities.values()))
    return {
        "date": on,
        "current_assets": current_assets,
        "other_assets": other_assets,
        "current_liabilities": current_liabilities,
        "long_liabilities": long_liabilities,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "net_worth": _money(total_assets - total_liabilities),
        "cash": _money(assets["Liquidità"]),
        "investments": _money(assets[INVESTMENTS]),
        "debts": debt_rows,
        # F40: the Debiti section, what the Debiti accounts explain, and the debts in all (net_worth_growth.between)
        "debt_picture": picture,
    }


def month_ends(count: int = 12, today: date | None = None) -> list[date]:
    """Today and the last day of each of the previous `count - 1` months (choices for the Balance Sheet)."""
    today = today or date.today()
    return [today] + [add_months(today.replace(day=1), -i) - timedelta(days=1) for i in range(count - 1)]


# ── Snapshots ──────────────────────────────────────────────────────────────────

def take_snapshot(label: str | None = None, on: date | None = None) -> Snapshot:
    """Save today's balance sheet, so the net worth can be followed and compared over time."""
    sheet = balance_sheet(on)
    lines = {**sheet["current_assets"], **sheet["other_assets"]}
    liabilities = {**sheet["current_liabilities"], **sheet["long_liabilities"]}
    snapshot = Snapshot(
        taken_on=sheet["date"],
        label=label,
        cash=sheet["cash"],
        investments=sheet["investments"],
        other_assets=_money(sheet["total_assets"] - sheet["cash"] - sheet["investments"]),
        liabilities=sheet["total_liabilities"],
        net_worth=sheet["net_worth"],
        detail={"assets": lines, "liabilities": liabilities,
                "holdings": [{"name": h.name, "asset_class": h.asset_class, "value": _money(value_on(h, sheet["date"]))}
                             for h in holdings_on(sheet["date"])],
                "debts": sheet["debts"]},
    )
    db.session.add(snapshot)
    db.session.commit()
    return snapshot


def net_worth_trend(months: int = 12, today: date | None = None) -> dict:
    """Net worth at the end of each of the last `months` months (holdings at the price they had then)."""
    ends = list(reversed(month_ends(months, today)))
    return {"labels": [d.strftime("%m/%y") if i < len(ends) - 1 else "Oggi" for i, d in enumerate(ends)],
            "data": [balance_sheet(d)["net_worth"] for d in ends]}
