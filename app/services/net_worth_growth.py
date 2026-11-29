"""
Where the net worth growth comes from (F20), for any span of days (`between`) and month by month (`months`, the
sum of `between` over each month — so Crescita, the year in review and the dashboard's bridge never diverge):

    change of the net worth = savings + income + markets + fees + taxes + debts + assets + other

- savings: income minus expenses of the analyses (a mortgage instalment counts whole as an expense…), without the
  income of the holdings and the costs of investing, which have their own steps
- income: dividends, coupons and interest (the holdings' income and the categories «Dividendi e cedole», «Interessi»)
- markets: what the financial holdings gained or lost, net of the money put in and taken out in the span
- fees: the commissions of investing — of a trade (saved with it, F17), or in the «Commissioni» category on a
  holding or a securities account (negative); a bank's fee on a current account stays in the savings
- taxes: the taxes of the holdings and of the securities accounts, and the stamp duty (category «Bollo») (negative)
- debts: …and the capital the plans repaid comes back here; a new debt with no money arriving (a mortgage for a
  house) is negative. A debt whose movements are on a Debiti account (F30, F34) is already in the cash
- assets: houses, cars and valuables — their new value (a car loses value here, not in «markets») — and the
  holdings that appear without money put in (a position found later, a gift)
- other: whatever is left (exchange rates, corrections of balances, the categories left out of the analyses, money
  between people)

The net worth at both ends is wealth.balance_sheet's (P8 of GRAFICI_IN_ARRIVO): the units of each holding that day,
the «Debiti vari» and the money between people — the same figure as the card and «Andamento del patrimonio».
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from flask_babel import gettext as _
from sqlalchemy import and_, case, false, func, or_

from app.extensions import db
from app.models.transaction import Transaction
from app.services import broker, categories, income_report, request_cache, wealth
from app.services.i18n import N_
from app.services.totals import VALUE, value_total

STEPS = ("savings", "income", "markets", "fees", "taxes", "debts", "assets")
LABELS = {"savings": N_("Risparmio"), "income": N_("Rendite"), "markets": N_("Mercati"), "fees": N_("Commissioni"),
          "taxes": N_("Tasse e bollo"), "debts": N_("Debiti"), "assets": N_("Beni"), "other": N_("Altro"),
          "change": N_("Variazione")}
REAL_LINES = ("Immobili", "Altri beni")  # wealth.ASSET_CLASSES lines whose change is «assets», not «markets»
STAMP_CATEGORY = "bollo"  # the stamp duty (decision D): a category of this name, whatever its parent
OTHER_AT_LEAST, OTHER_SHARE = 1.0, 0.005  # «Altro» drawn in the bridge from 1 € and 0.5 % of the change


@dataclass
class Change:
    """The net worth from the end of the day before `first` (`opening`) to the end of `end` (`net_worth`), and the
    steps between them."""
    first: date
    end: date
    opening: float
    net_worth: float
    savings: float
    income: float
    markets: float
    fees: float
    taxes: float
    debts: float
    assets: float
    partial: bool = False  # the span asked goes past today: it stops today

    @property
    def change(self) -> float:
        return round(self.net_worth - self.opening, 2)

    @property
    def other(self) -> float:
        return round(self.change - sum(getattr(self, step) for step in STEPS), 2)

    def totals(self) -> dict[str, float]:
        """Every step, «other» and «change», by name (plain numbers: the year in review keeps them)."""
        return {**{step: getattr(self, step) for step in STEPS}, "other": self.other, "change": self.change}


Month = Change  # a row of months()


def units_after(on: date) -> dict[int, float]:
    """Units bought minus sold after `on`, by holding (wealth.units_after)."""
    return wealth.units_after(on)


def units_on(on: date) -> dict[int, float]:
    """P7 (GRAFICI_IN_ARRIVO): the quantity of each holding owned at the end of `on` — today's, less what was bought
    after that day, plus what was sold after it. Every holding is in it (0 or less: not owned then)."""
    later = units_after(on)
    return {h.id: float(h.quantity or 0) - later.get(h.id, 0.0) for h in wealth.holdings_on()}


def _sheet(on: date) -> dict:
    """wealth.balance_sheet(on), once per request (two months share their boundary)."""
    store = request_cache.data().setdefault("growth_sheets", {})
    if on not in store:
        store[on] = wealth.balance_sheet(on)
    return store[on]


def _owned(holding, on: date) -> bool:
    return holding.purchase_date is None or holding.purchase_date <= on


def _real(holding) -> bool:
    """A house, a car, a valuable: its line of the Balance Sheet is «Immobili» or «Altri beni»."""
    return wealth.ASSET_CLASSES.get(holding.asset_class, ("Altri beni", False))[0] in REAL_LINES


def holding_flows(start: date, end: date) -> dict[int, float]:
    """Money put into each holding in (start, end]: bought from an account minus sold to one — the transfers that
    wealth.cash_balance takes out of the cash and brings back."""
    signed = case((Transaction.counter_account_id.is_(None), VALUE), else_=-VALUE)
    rows = (db.session.query(Transaction.holding_id, func.sum(signed))
            .filter(Transaction.type == "transfer", Transaction.holding_id.isnot(None),
                    Transaction.date > start, Transaction.date <= end,
                    or_(Transaction.counter_account_id.is_(None), Transaction.account_id.is_(None)))
            .group_by(Transaction.holding_id))
    return {holding_id: float(total or 0) for holding_id, total in rows}


def _holdings(start: date, end: date) -> tuple[float, float]:
    """(markets, assets) in (start, end]: each holding's value at the end less at the start less the money put in;
    the real assets and the holdings that appear without money put in are «assets»."""
    today = date.today()
    before = wealth.prices_on(start) if start < today else {}
    after = wealth.prices_on(end) if end < today else {}
    flows = holding_flows(start, end)
    markets = assets = 0.0
    for h in wealth.holdings_on(end):
        then = wealth.value_on(h, start, before) if _owned(h, start) else 0.0
        delta = wealth.value_on(h, end, after) - then - flows.get(h.id, 0.0)
        appeared = not _owned(h, start) and h.id not in flows
        if _real(h) or appeared:
            assets += delta
        else:
            markets += delta
    return markets, assets


def _income_categories() -> list[str]:
    """«Dividendi e cedole», «Interessi» and their subcategories (income_report.payments counts the same)."""
    mains = (income_report.DIVIDENDS, income_report.INTEREST)
    return list(mains) + [child for child, main in categories.parents().items() if main in mains]


def between(first: date, last: date, today: date | None = None) -> Change | None:
    """The change of the net worth from the end of the day before `first` to the end of `last` (or of today, when
    `last` has not come yet: `partial`), split into its steps. None for a span that starts after today."""
    today = today or date.today()
    if first > today or last < first:
        return None
    start, end = first - timedelta(days=1), min(last, today)
    period = (Transaction.date > start, Transaction.date <= end)
    income, expense = Transaction.type == "income", Transaction.type == "expense"
    saved = value_total(income, *period) - value_total(expense, *period)
    received = value_total(income, *period, or_(Transaction.holding_id.isnot(None),
                                                Transaction.category.in_(_income_categories())))
    # the commission of a trade is left out of the analyses (totals.analysed): it is counted here, all of it
    linked_fees = float(db.session.query(func.coalesce(func.sum(VALUE), 0))
                        .filter(expense, Transaction.fee_for_id.isnot(None), *period).scalar())
    # the costs of investing: the movements of a financial holding or of a securities account (a dossier's stamp duty
    # or fee imported from the broker's statement has the dossier, not a holding); an expense of a car or a house
    # linked to it, or a bank's fee on a current account, stays a spending
    financial = [h.id for h in wealth.holdings_on() if not _real(h)]
    investing = or_(Transaction.holding_id.in_(financial) if financial else false(),
                    Transaction.securities_account_id.isnot(None))
    loose_fees = value_total(expense, *period, Transaction.category == broker.FEE_CATEGORY, investing)
    # a tax: such a movement that is not a trade nor a commission (portfolio_ops.kind_of), or the stamp duty
    not_a_fee = or_(Transaction.category.is_(None), Transaction.category != broker.FEE_CATEGORY)
    taxes = value_total(expense, *period, not_a_fee, or_(and_(investing, Transaction.units.is_(None)),
                                                         func.lower(Transaction.category) == STAMP_CATEGORY))
    markets, assets = _holdings(start, end)
    opening, closing = _sheet(start), _sheet(end)
    # what the debts changed beyond what their movements already did: a Debiti account owes what its transactions
    # say (in the savings or the cash already); the rest of the change is a plan repaid, or a debt with no money
    before, after = opening["debt_picture"], closing["debt_picture"]
    debts = (before["total"] - after["total"]) + (after["explained"] - before["explained"])
    return Change(first=first, end=end, opening=round(opening["net_worth"], 2), net_worth=round(closing["net_worth"], 2),
                  savings=round(saved - received + loose_fees + taxes, 2), income=round(received, 2),
                  markets=round(markets, 2), fees=round(-(linked_fees + loose_fees), 2), taxes=round(-taxes, 2),
                  debts=round(debts, 2), assets=round(assets, 2), partial=last > today)


def _other_shown(change: Change) -> bool:
    """«Altro» is a bar of its own from 1 € and 0.5 % of the change (below that it is rounding, not news)."""
    return abs(change.other) >= max(OTHER_AT_LEAST, OTHER_SHARE * abs(change.change))


def bridge(first: date, last: date, today: date | None = None) -> dict:
    """UI-77: the change of between() as floating bars from zero — each step from where the one before ended, the
    steps at zero left out, «Altro» only when it counts — and the change itself, from zero, last. The net worth at
    the start and at the end go in the header. JSON-safe (dates «dd/mm/aaaa»). `empty`: «future» (the span has not
    started), «none» (nothing to show: no net worth and no movement)."""
    change = between(first, last, today)
    if change is None:
        return {"empty": "future"}
    values = [(step, getattr(change, step)) for step in STEPS] + ([("other", change.other)] if _other_shown(change) else [])
    if not change.opening and not change.net_worth and not any(value for _step, value in values):
        return {"empty": "none"}
    total, level, steps = change.change, 0.0, []

    def bar(key: str, low: float, high: float, value: float) -> dict:
        return {"key": key, "label": _(LABELS[key]), "low": round(low, 2), "high": round(high, 2), "value": round(value, 2),
                "share": round(value / abs(total) * 100, 1) if total else None}

    for key, value in values:
        if value:
            steps.append(bar(key, min(level, level + value), max(level, level + value), value))
            level += value
    steps.append(bar("change", min(0.0, total), max(0.0, total), total))
    return {"empty": None, "steps": steps, "opening": change.opening, "closing": change.net_worth, "change": total,
            "pct": round(total / change.opening * 100, 1) if change.opening > 0 else None, "partial": change.partial,
            "first": change.first.strftime("%d/%m/%Y"), "last": change.end.strftime("%d/%m/%Y")}


def months(count: int = 12, today: date | None = None) -> list[Change]:
    """The last `count` months (the current one up to today), oldest first: between() over each."""
    ends = list(reversed(wealth.month_ends(count + 1, today)))
    return [between(start + timedelta(days=1), end, end) for start, end in zip(ends, ends[1:])]


def velocity(rows: list[Change]) -> dict:
    """Average monthly growth and the share of it that came from saving."""
    if not rows:
        return {"monthly": 0.0, "savings": 0.0, "markets": 0.0, "savings_share": None}
    n = len(rows)
    change, savings, markets = (sum(getattr(r, field) for r in rows) / n for field in ("change", "savings", "markets"))
    return {"monthly": round(change, 2), "savings": round(savings, 2), "markets": round(markets, 2),
            "savings_share": round(savings / change * 100, 1) if change > 0 else None}
