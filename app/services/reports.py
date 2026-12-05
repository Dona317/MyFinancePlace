"""
Reports: spending, income and cash flow over a chosen period, optionally for one account, with the split by
category, the transactions grouped by day and a summary. Amounts are in the base currency (`amount_base`).
"""
from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.models.transaction import Transaction, TransactionSplit
from app.services import categories
from app.services.analytics import UNCATEGORIZED, breakdown  # noqa: F401  (reports.breakdown)
from app.services.i18n import _l
from app.services.periods import add_months, month_index, month_label, month_start, year_bounds
from app.services.totals import VALUE, analysed

TABS = {"spending": _l("Spese"), "income": _l("Entrate"), "cashflow": _l("Flusso di cassa")}
TAB_TYPE = {"spending": "expense", "income": "income"}
PERIODS = {
    "this_month": _l("Questo mese"), "last_month": _l("Mese scorso"), "last_3": _l("Ultimi 3 mesi"),
    "last_6": _l("Ultimi 6 mesi"), "last_12": _l("Ultimi 12 mesi"), "this_year": _l("Quest'anno"),
    "last_year": _l("Anno scorso"), "custom": _l("Personalizzato"),
}
SORTS = {"date": _l("Data (recenti prima)"), "amount": _l("Importo (più alti prima)")}
DEFAULT_PERIOD = "this_month"


def period_range(period: str, start: date | None = None, end: date | None = None,
                 today: date | None = None) -> tuple[date, date]:
    """[first day, day after the last) of a period keyword; `custom` uses start/end (inclusive end)."""
    today = today or date.today()
    this_month = month_index(today)
    if period == "custom" and start and end:
        first, last = min(start, end), max(start, end)
        return first, last + timedelta(days=1)
    if period == "last_month":
        return month_start(this_month - 1), month_start(this_month)
    if period in ("last_3", "last_6", "last_12"):  # the months closed before this one, as the shared period
        months = int(period.split("_")[1])
        return month_start(this_month - months), month_start(this_month)
    if period == "this_year":
        return year_bounds(today.year)
    if period == "last_year":
        return year_bounds(today.year - 1)
    return month_start(this_month), month_start(this_month + 1)


def base_query(start: date, end: date, account: str = ""):
    """Transactions of the period; `account` = an id, "none" (without account) or "" (all)."""
    query = Transaction.query.filter(Transaction.date >= start, Transaction.date < end)
    if account == "none":
        query = query.filter(Transaction.account_id.is_(None), Transaction.counter_account_id.is_(None))
    elif account.isdigit():
        query = query.filter((Transaction.account_id == int(account)) | (Transaction.counter_account_id == int(account)))
    return query


def value(tx: Transaction) -> float:
    """What the transaction counts for in the list: with a category filter, only its parts in that category."""
    return getattr(tx, "shown_value", tx.magnitude)


def signed(tx: Transaction) -> float:
    """Value with its direction: income positive, expense negative, transfer counted as zero."""
    return {"income": 1, "expense": -1}.get(tx.type, 0) * value(tx)


def transactions(query, tx_type: str | None, category: str | None, sort: str = "date") -> list[Transaction]:
    if tx_type:
        query = query.filter(Transaction.type == tx_type)
    else:
        query = query.filter(Transaction.type.in_(("income", "expense")))
    query = query.options(selectinload(Transaction.splits))
    if category:  # a main category covers its subcategories too; a split transaction matches by any of its parts
        names = None if category == UNCATEGORIZED else categories.with_children(category)
        in_names = (lambda column: column.is_(None)) if names is None else (lambda column: column.in_(names))
        query = query.filter(in_names(Transaction.category)
                             | Transaction.splits.any(in_names(TransactionSplit.category)))
    if sort == "amount":
        rows = query.order_by(func.abs(Transaction.amount_base).desc(), Transaction.date.desc()).all()
    else:
        rows = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    if category:
        for tx in rows:
            tx.shown_value = sum(v for c, v in tx.parts() if (c is None if names is None else c in names))
    return rows


def by_day(rows: list[Transaction]) -> list[dict]:
    """The transactions grouped by day (in the order given), each day with its net total."""
    days: dict[date, dict] = {}
    for tx in rows:
        day = days.setdefault(tx.date, {"day": tx.date, "total": 0.0, "rows": []})
        day["rows"].append(tx)
        day["total"] += signed(tx)
    return list(days.values())


def summary(rows: list[Transaction]) -> dict:
    """Count, largest, average and total of the transactions (magnitudes: they are all of one kind)."""
    values = [value(tx) for tx in rows]
    largest = max(rows, key=value) if rows else None
    return {"count": len(rows), "largest": largest, "average": sum(values) / len(values) if values else 0.0,
            "total": sum(values)}


def cash_flow(query, start: date, end: date) -> dict:
    """Income, expenses and net for each month of the period, with the totals and the savings rate."""
    first, last = month_index(start), month_index(end - timedelta(days=1))
    months = {index: {"income": 0.0, "expenses": 0.0} for index in range(first, last + 1)}
    for tx in query.filter(Transaction.type.in_(("income", "expense"))).all():
        month = months.get(month_index(tx.date))
        if month is not None:
            month["income" if tx.type == "income" else "expenses"] += tx.magnitude
    income = sum(m["income"] for m in months.values())
    expenses = sum(m["expenses"] for m in months.values())
    return {
        "labels": [month_label(index) for index in months],
        "income": [round(m["income"], 2) for m in months.values()],
        "expenses": [round(m["expenses"], 2) for m in months.values()],
        "net": [round(m["income"] - m["expenses"], 2) for m in months.values()],
        "total_income": income, "total_expenses": expenses, "net_total": income - expenses,
        "savings_rate": (income - expenses) / income * 100 if income else None,
    }


def month_count(start: date, end: date) -> int:
    return month_index(end - timedelta(days=1)) - month_index(start) + 1


def previous_range(start: date, end: date) -> tuple[date, date]:
    """The period of the same length just before (for whole months, the same number of months)."""
    if start.day == 1 and end.day == 1:
        months = month_count(start, end)
        return add_months(start, -months), start
    return start - (end - start), start


def total(query, tx_type: str) -> float:
    return float(query.filter(Transaction.type == tx_type, analysed()).with_entities(func.coalesce(func.sum(VALUE), 0)).scalar())
