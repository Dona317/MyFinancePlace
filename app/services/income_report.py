"""
Passive income (F20): dividends, coupons and interest, by month, by year and by holding, with the yield on what was
paid and on what it is worth now; the next twelve months month by month (next_12): the coupons of the bonds held,
certain, and the dividends and interest estimated from the last twelve months on the units owned today.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from flask_babel import gettext as _

from app.models.transaction import Transaction
from app.models.wealth import Holding
from app.services import categories, periods
from app.services.i18n import N_

DIVIDENDS, INTEREST = "Dividendi e cedole", "Interessi"
KINDS = {"dividend": N_("Dividendi"), "coupon": N_("Cedole"), "interest": N_("Interessi")}


@dataclass
class Payment:
    tx: Transaction
    kind: str
    amount: Decimal


@dataclass
class HoldingIncome:
    holding: Holding
    year: Decimal
    last_12: Decimal

    @property
    def yield_on_cost(self) -> float | None:
        return float(self.last_12) / self.holding.cost * 100 if self.holding.cost else None

    @property
    def yield_on_value(self) -> float | None:
        return float(self.last_12) / self.holding.value * 100 if self.holding.value else None


def _kind(tx: Transaction, holding: Holding | None) -> str:
    if categories.top(tx.category) == INTEREST and holding is None:
        return "interest"
    if (holding is not None and holding.asset_class == "Obbligazione") or "cedol" in (tx.description or "").lower():
        return "coupon"
    return "dividend" if holding is not None or categories.top(tx.category) == DIVIDENDS else "interest"


def payments(start: date | None = None, end: date | None = None) -> list[Payment]:
    """Every dividend, coupon and interest received in [start, end]."""
    query = Transaction.query.filter(Transaction.type == "income")
    if start:
        query = query.filter(Transaction.date >= start)
    if end:
        query = query.filter(Transaction.date <= end)
    holdings = {h.id: h for h in Holding.query.all()}
    found = []
    for tx in query.order_by(Transaction.date).all():
        holding = holdings.get(tx.holding_id)
        if holding is None and categories.top(tx.category) not in (DIVIDENDS, INTEREST):
            continue
        amount = abs(Decimal(tx.amount_base if tx.amount_base is not None else tx.amount))
        found.append(Payment(tx, _kind(tx, holding), amount))
    return found


def report(year: int, today: date | None = None) -> dict:
    today = today or date.today()
    every = payments()
    months = {kind: [Decimal(0)] * 12 for kind in KINDS}
    by_year, per_holding, per_holding_12 = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    since = periods.add_months(today, -12)
    for p in every:
        by_year[p.tx.date.year] += p.amount
        if p.tx.date.year == year:
            months[p.kind][p.tx.date.month - 1] += p.amount
            if p.tx.holding_id:
                per_holding[p.tx.holding_id] += p.amount
        if since < p.tx.date <= today and p.tx.holding_id:
            per_holding_12[p.tx.holding_id] += p.amount
    last_12 = sum((p.amount for p in every if since < p.tx.date <= today), Decimal(0))
    holdings = {h.id: h for h in Holding.query.filter(Holding.id.in_(set(per_holding) | set(per_holding_12)))}
    rows = sorted((HoldingIncome(holdings[i], per_holding[i], per_holding_12[i]) for i in holdings),
                  key=lambda r: (-r.year, -r.last_12, r.holding.name))
    return {"year": year, "months": months, "total": sum((sum(v) for v in months.values()), Decimal(0)),
            "by_year": sorted(by_year.items()), "holdings": rows, "last_12": last_12,
            "monthly_average": (last_12 / 12).quantize(Decimal("0.01")),
            "years": sorted({p.tx.date.year for p in every} | {today.year}, reverse=True)}


# ── The next 12 months (GRAFICI_IN_ARRIVO, round 2) ───────────────────────────

NEXT_MONTHS = 12
NEXT_SHOWN = 3  # the next payments listed under the chart


def _bucket(today: date, day: date) -> int:
    """Which of the next 12 months (0–11) a day in (today, today + 12 months] falls in: month k is
    (today + k months, today + k + 1 months]."""
    k = 0
    while k < NEXT_MONTHS - 1 and day > periods.add_months(today, k + 1):
        k += 1
    return k


def _bucket_label(today: date, k: int) -> str:
    """One of the next 12 months, named by the calendar month that holds most of it («12/26»)."""
    return (periods.add_months(today, k) + timedelta(days=15)).strftime("%m/%y")


def next_12(today: date | None = None) -> dict:
    """What the holdings owned today should pay in the next 12 months (today excluded: the window of the coupons of
    bonds.upcoming), month by month:
    - **coupons**, certain: the calendar of each bond held (bonds.schedule), net of the tax (the gross for the
      tooltip); a redemption at maturity is no income: listed apart, not in the bars;
    - **dividends**, estimated: each dividend of the last 12 months of a holding that is neither a bond nor
      accumulating, per unit owned that day (P7, net_worth_growth.units_on) × the units owned today, on the same day
      a year later. A holding sold has no estimate, one sold by half half of it; a bond's coupons recorded among the
      income are never repeated (its calendar has them already);
    - **interest** of the accounts, estimated: the last 12 months' again, on the same days.
    `missing`: what cannot be foreseen (a bond without a maturity, a distributing holding with no payment in the last
    12 months: left out with a note, decision N). State «none»: no holding owned and nothing expected; «acc_only»:
    only accumulating funds, which pay nothing; else «ok». JSON-safe: only numbers and strings."""
    from app.services import bonds, net_worth_growth, wealth

    today = today or date.today()
    until = periods.add_months(today, NEXT_MONTHS)
    # the investments owned today (a house or a pension fund pays no dividend)
    owned = [h for h in wealth.holdings_on() if h.units > 0
             and (bonds.is_bond(h) or wealth.ASSET_CLASSES.get(h.asset_class, ("", False))[1])]
    coupons, gross, dividends, interest = ([0.0] * NEXT_MONTHS for _series in range(4))
    coming, redemptions, missing = [], [], []
    for h in owned:
        if not bonds.is_bond(h):
            continue
        if h.maturity_date is None:
            missing.append(h.name)
        for c in bonds.schedule(h, today, until):
            if c.gross:
                k = _bucket(today, c.on)
                coupons[k] += c.net
                gross[k] += c.gross
                coming.append((c.on, h.name, c.net, "coupon"))
            if c.redemption:
                redemptions.append({"day": c.on.strftime("%d/%m/%Y"), "label": h.name, "amount": round(c.redemption, 2)})
    paying = {h.id: h for h in owned if not bonds.is_bond(h) and h.distribution != "acc"}
    held_on: dict[date, dict[int, float]] = {}
    paid = set()
    for p in payments(periods.add_months(today, -NEXT_MONTHS) + timedelta(days=1), today):
        on = periods.add_months(p.tx.date, NEXT_MONTHS)
        holding = paying.get(p.tx.holding_id)
        if p.kind == "interest" and p.tx.holding_id is None:
            interest[_bucket(today, on)] += float(p.amount)
            coming.append((on, _("Interessi"), float(p.amount), "interest"))
        elif p.kind == "dividend" and holding is not None:
            if p.tx.date not in held_on:
                held_on[p.tx.date] = net_worth_growth.units_on(p.tx.date)
            then = held_on[p.tx.date].get(holding.id, 0.0)
            if then <= 0:
                continue
            amount = float(p.amount) / then * float(holding.quantity)
            dividends[_bucket(today, on)] += amount
            coming.append((on, holding.name, amount, "dividend"))
            paid.add(holding.id)
    missing += [h.name for h in paying.values() if h.distribution == "dist" and h.id not in paid]
    certain, estimated = sum(coupons), sum(dividends) + sum(interest)
    total = certain + estimated
    coming.sort(key=lambda item: (item[0], item[1]))
    if not owned and not total:
        state = "none"
    elif not total and not any(bonds.is_bond(h) for h in owned) and all(h.distribution == "acc" for h in owned):
        state = "acc_only"
    else:
        state = "ok"
    return {
        "state": state,
        "labels": [_bucket_label(today, k) for k in range(NEXT_MONTHS)],
        "ranges": [f"{periods.add_months(today, k) + timedelta(days=1):%d/%m} – {periods.add_months(today, k + 1):%d/%m/%y}"
                   for k in range(NEXT_MONTHS)],
        "coupons": [round(v, 2) for v in coupons], "coupons_gross": [round(v, 2) for v in gross],
        "dividends": [round(v, 2) for v in dividends], "interest": [round(v, 2) for v in interest],
        "total": round(total, 2), "monthly": round(total / NEXT_MONTHS, 2),
        "certain": round(certain, 2), "estimated": round(estimated, 2), "gross": round(sum(gross), 2),
        "next": [{"day": on.strftime("%d/%m/%Y"), "label": label, "amount": round(amount, 2), "kind": kind}
                 for on, label, amount, kind in coming[:NEXT_SHOWN]],
        "redemptions": redemptions, "redemption_total": round(sum(r["amount"] for r in redemptions), 2),
        "missing": missing,
    }
