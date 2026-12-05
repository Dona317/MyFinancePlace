"""
The figures of the dashboard's blocks (UI-18, 18 Nov 2026; UI-87, 5 Dec 2026), one function per block:
- «Questo mese»: the spending pace (all the month's expenses, day by day, against the month before and the
  budgets), the month's bridge (income, then the spending of each group, then what is left), the month's saving,
  each category against its monthly average and the budgets closest to their limit;
- the cards on top: the little line of the net worth and what needs fixing (deadlines of the week, suggested
  categories to confirm, transactions without a category, accounts to reconcile), each with the page where it is fixed;
- Net worth: what the net worth is made of today;
- Outlook: the balance of the next 12 months (the forecast, with the band where it stays 8 months out of 10:
  UI-90), when each goal gets there and the net worth in 10 years: each from the service its page uses too, so
  that page and block give the same figure.
"""
from __future__ import annotations

from datetime import date, timedelta

from flask import url_for
from flask_babel import gettext as _
from sqlalchemy import func

from app.extensions import db
from app.models.transaction import Transaction
from app.services import (
    analytics_clusters,
    budgets,
    clusters,
    data_health,
    deadlines,
    forecast,
    planning,
    sections,
    wealth,
)
from app.services.ai_classification import AI_TAG
from app.services.periods import add_months, first_of_month, month_bounds, month_index, month_label
from app.services.totals import analysed, value_total

SIZE = func.abs(func.coalesce(Transaction.amount_base, Transaction.amount))
TOP_BUDGETS = 5
WEEK = 7


def _by_day(kind: str, start: date, end: date) -> dict[int, float]:
    rows = (db.session.query(Transaction.date, func.sum(SIZE))
            .filter(Transaction.type == kind, Transaction.date >= start, Transaction.date < end, analysed())
            .group_by(Transaction.date).all())
    return {day.day: float(total or 0) for day, total in rows}


def _running(by_day: dict[int, float], days: int) -> list[float]:
    out, total = [], 0.0
    for day in range(1, days + 1):
        total += by_day.get(day, 0.0)
        out.append(round(total, 2))
    return out


def spending_pace(today: date) -> dict:
    """Every expense of the month up to each day (nothing past today), the same days of the month before, and the
    straight line to the month's budgets when there are any."""
    month = first_of_month(today)
    start, end = month_bounds(month.year, month.month)
    days, elapsed = (end - start).days, (today - start).days + 1
    actual = _running(_by_day("expense", start, end), days)
    before = add_months(month, -1)
    previous = _running(_by_day("expense", before, start), (start - before).days)
    previous += [previous[-1] if previous else 0.0] * (days - len(previous))
    planned = round(sum(line["available"] for line in budgets.status(month, today)), 2)
    spent = actual[elapsed - 1]
    return {
        "labels": [str(day) for day in range(1, days + 1)],
        "actual": actual[:elapsed] + [None] * (days - elapsed),
        "previous": previous[:days],
        "ideal": [round(planned * day / days, 2) for day in range(1, days + 1)] if planned else None,
        "spent": spent, "planned": planned or None,
        "previous_same_day": previous[elapsed - 1],
        "projected": round(spent / elapsed * days, 2) if elapsed < days else None,
        "month": month_label(month_index(month)),
    }


def month_bridge(today: date, month: date | None = None) -> dict:
    """The month as a bridge: what came in, what each spending group took, what is left. `month` (its first day):
    the month to show, the one of the shared period on the dashboard; the current one when not given.
    Only real income and spending: the giroconti between own accounts and the cash taken out at the ATM move money
    that stays the user's, and the categories left out of the analyses (a reconciliation) are neither — so what
    they move is part of what is left."""
    month = month or today.replace(day=1)
    start, end = month_bounds(month.year, month.month)
    in_month = (Transaction.date >= start, Transaction.date < end)
    income = value_total(Transaction.type == "income", *in_month)
    # each group with the one the rules give a transaction that has none (as on the Uscite page)
    grouped = analytics_clusters.cluster_breakdown(start, end)
    order = list(clusters.CLUSTERS)
    groups = [(g["label"], g["amount"], g["cluster"]) for g in sorted(grouped, key=lambda g: order.index(g["cluster"]))]
    expenses = value_total(Transaction.type == "expense", *in_month)
    unset = round(expenses - sum(amount for _name, amount, _key in groups), 2)
    if unset > 0:
        groups.append((_("Senza gruppo"), unset, None))
    spent = sum(amount for _name, amount, _key in groups)
    # a month that spent more than came in took the rest from the savings: that is money in too, shown grey on top of
    # the income, so the bridge always goes down — never a red column rising from under zero (21 Nov)
    drawn = round(max(0.0, spent - income), 2)
    steps = [{"label": _("Entrate"), "low": 0.0, "high": round(income, 2), "kind": "income"}]
    if drawn:
        steps.append({"label": _("Presi dai risparmi"), "low": round(income, 2), "high": round(income + drawn, 2),
                      "kind": "drawn"})
    level = income + drawn
    for name, amount, key in groups:
        if amount:  # the money put aside or invested is blue (UI-08), the spending red
            steps.append({"label": name, "low": round(max(0.0, level - amount), 2), "high": round(level, 2),
                          "kind": "saving" if key == clusters.SAVING else "expense"})
            level -= amount
    left = round(income - spent, 2)
    if left > 0:  # what was not spent: the month's savings (giroconti and cash taken out are in here)
        steps.append({"label": _("Risparmi"), "low": 0.0, "high": left, "kind": "left"})
    return {"steps": steps, "left": left, "income": round(income, 2),
            "month": month_label(month_index(start)), "current": start <= today < end}


def budgets_near_limit(today: date) -> list[dict]:
    lines = budgets.status(first_of_month(today), today)
    keys = ("category", "spent", "available", "share", "state", "pace")
    return [{key: line[key] for key in keys} for line in sorted(lines, key=lambda line: -line["share"])[:TOP_BUDGETS]]


def to_fix(today: date) -> list[dict]:
    """What needs a look, each with how many and where it is fixed (the ones at zero left out)."""
    week = deadlines.upcoming(today, WEEK)
    items = [
        {"key": "deadlines", "icon": "calendar-event", "count": len(week), "label": _("Scadenze nei prossimi 7 giorni"),
         "url": url_for("deadlines.index")},
        {"key": "ai", "icon": "stars", "count": Transaction.query.filter(Transaction.tags.any(AI_TAG)).count(),
         "label": _("Categorie proposte da confermare"), "url": url_for("transactions.index", tag=AI_TAG)},
    ]
    for check in data_health.run(today, (data_health._uncategorized, data_health._unreconciled)):
        items.append({"key": check.key, "icon": "tag" if check.key == "uncategorized" else "bank",
                      "count": check.count, "label": check.title, "url": check.url or url_for("health.index")})
    return [item for item in items if item["count"]]


ONE_OFFS_SHOWN = 3


def future_balance(today: date) -> dict:
    """The liquid money at the end of each of the next 12 months, as the forecast sees it (UI-90: from today's liquid
    money, the movements of the analyses, the one-offs not projected), inside the band where it stays 8 months out
    of 10. `state` (forecast.STATES): «few» and «stale» carry only their `message`; «irregular» draws the scheduled
    part alone, without a band, and says so."""
    prefs = forecast.preferences()
    fc = forecast.load(prefs["method"], prefs["window"], 12, prefs["recurring"], today=today)
    biggest = sorted(fc.one_offs, key=lambda o: -o.value)
    out = {"state": fc.state, "message": forecast.state_message(fc),
           "one_offs": [o.as_dict() for o in biggest[:ONE_OFFS_SHOWN]],
           "one_offs_more": max(len(biggest) - ONE_OFFS_SHOWN, 0)}
    if fc.state in ("few", "stale") or not fc.months:
        return out
    rows = fc.months
    out.update({"labels": [row["label"] for row in rows], "balance": [row["balance"] for row in rows],
                "low": [row["balance_low"] for row in rows], "high": [row["balance_high"] for row in rows],
                "start": fc.balance_now, "end": rows[-1]["balance"], "end_low": rows[-1]["balance_low"],
                "end_high": rows[-1]["balance_high"], "band": fc.ok})
    return out


SPARK_MONTHS = 6


def net_worth_spark(today: date) -> dict:
    """The net worth at the end of each of the last months and today (the little line of the card), and how much it
    changed since the end of last month."""
    first = first_of_month(today)
    ends = [add_months(first, -n) - timedelta(days=1) for n in range(SPARK_MONTHS - 1, -1, -1)] + [today]
    values = [round(float(wealth.balance_sheet(day)["net_worth"]), 2) for day in ends]
    return {"values": values, "change": round(values[-1] - values[-2], 2)}


MIX_LINES = 6  # «Composizione del patrimonio»: the biggest asset lines one by one, the rest in «Altri beni»
VERSUS_LINES = 8  # «Il mese contro la media»: the categories drawn


def net_worth_mix(today: date) -> dict:
    """UI-87: what the net worth is made of today — the asset lines of the balance sheet (cash, investments, property,
    vehicles…), biggest first, and the debts that take from them. The same balance sheet as the card."""
    sheet = wealth.balance_sheet(today)
    lines = {**sheet["current_assets"], **sheet["other_assets"]}
    assets = sorted(((name, amount) for name, amount in lines.items() if amount > 0), key=lambda line: -line[1])
    if len(assets) > MIX_LINES:
        assets = assets[:MIX_LINES - 1] + [("Altri beni", round(sum(a for _n, a in assets[MIX_LINES - 1:]), 2))]
    return {"assets": [{"name": name, "amount": round(amount, 2),
                        "kind": "cash" if name == "Liquidità" else ("investments" if name == wealth.INVESTMENTS else "other")}
                       for name, amount in assets],
            "total_assets": sheet["total_assets"], "debts": sheet["total_liabilities"], "net_worth": sheet["net_worth"]}


def month_vs_average(today: date) -> dict:
    """UI-87: this month's spending by category, up to today, against the monthly average of the 12 complete months
    before it (the doughnuts' rule: no reconciliation, no reversal; «Spese non annotate» apart). The categories with
    the most spending this month or on average, the rest added up in «Altre»."""
    from app.services import analytics

    start, end = month_bounds(today.year, today.month)
    now = {c["category"]: c["amount"] for c in analytics.category_breakdown(start, end, "expense") if not c.get("apart")}
    year = {c["category"]: c["amount"] / 12
            for c in analytics.category_breakdown(add_months(start, -12), start, "expense") if not c.get("apart")}
    names = sorted(now.keys() | year.keys(), key=lambda name: -max(now.get(name, 0), year.get(name, 0)))
    shown, rest = names[:VERSUS_LINES], names[VERSUS_LINES:]
    rows = [{"category": name, "now": round(now.get(name, 0), 2), "average": round(year.get(name, 0), 2)} for name in shown]
    if rest:
        rows.append({"category": "Altre", "other": True, "now": round(sum(now.get(n, 0) for n in rest), 2),
                     "average": round(sum(year.get(n, 0) for n in rest), 2)})
    return {"month": month_label(month_index(start)), "start": start, "last": end - timedelta(days=1), "rows": rows,
            "now": round(sum(now.values()), 2), "average": round(sum(year.values()), 2), "history": bool(year)}


def month_saving(today: date, last_12: dict) -> dict:
    """The share of this month's income that is left, and the same over the last 12 months."""
    start, end = month_bounds(today.year, today.month)
    # without the categories left out of the analyses (Riconciliazione…) and the reversals: they are not savings
    income = float(db.session.query(func.sum(SIZE)).filter(
        Transaction.type == "income", Transaction.date >= start, Transaction.date < end, analysed()).scalar() or 0)
    expenses = float(db.session.query(func.sum(SIZE)).filter(
        Transaction.type == "expense", Transaction.date >= start, Transaction.date < end, analysed()).scalar() or 0)
    year_in, year_out = sum(last_12.get("income", [])), sum(last_12.get("expenses", []))
    return {"rate": round((income - expenses) / income * 100, 1) if income else None,
            "average": round((year_in - year_out) / year_in * 100, 1) if year_in else None,
            "saved": round(income - expenses, 2)}


def goals_eta(today: date) -> dict | None:
    """«Obiettivi: quando ci arrivo»: planning.goals_eta, the same list as on top of the Obiettivi page, read without
    writing. None: Obiettivi not allowed."""
    return planning.goals_eta(today) if sections.allowed("goals") else None


def future_net_worth(today: date) -> dict | None:
    """«Patrimonio tra 10 anni»: planning.net_worth_path, with the assumptions of Pensione e FIRE. None: Previsioni
    not allowed."""
    return planning.net_worth_path(today) if sections.allowed("forecast") else None
