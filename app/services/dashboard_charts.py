"""
The figures of the dashboard's new blocks (UI-18, 18 Nov 2026), one function per block:
- «Questo mese»: the spending pace (all the month's expenses, day by day, against the month before and the
  budgets), the month's bridge (income, then the spending of each group, then what is left), the next 30 days of the
  liquid money (today's cash plus the deadlines of the Scadenzario) and the budgets closest to their limit;
- «Come sto»: what needs fixing (deadlines of the week, AI suggestions to confirm, transactions without a category,
  accounts to reconcile), each with the page where it is fixed;
- «Futuro»: the balance of the next 12 months (the forecast, with the band where it stays 8 months out of 10:
  UI-90), the big expenses of the next 12 months, month by month, and the retirement plan's fan (round 1 of GRAFICI_IN_ARRIVO); when the
  debts end, when each goal gets there and the income of the next 12 months (round 2); the net worth in 10 years
  (round 3): each from the service its page uses too, so that page and block give the same figure;
- «Nel tempo»: why the net worth changed over the period, as a bridge (round 3, the function of Crescita).
"""
from __future__ import annotations

from collections import Counter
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
    income_report,
    net_worth_growth,
    planning,
    sections,
    wealth,
)
from app.services.ai_classification import AI_TAG
from app.services.duplicates import meaningful_words
from app.services.periods import add_months, first_of_month, month_bounds, month_index, month_label
from app.services.totals import analysed, value_total

SIZE = func.abs(func.coalesce(Transaction.amount_base, Transaction.amount))
NEXT_DAYS = 30
TOP_BUDGETS = 5
BIG_EXPENSE = 300  # a deadline of at least this much is a «big expense» of the year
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


def next_days(today: date, days: int = NEXT_DAYS) -> dict:
    """Today's liquid money, then each deadline of the Scadenzario taken from it or added to it, day by day."""
    cash = float(wealth.balance_sheet(today)["cash"])
    due = deadlines.between(today + timedelta(days=1), today + timedelta(days=days))
    change: dict[date, float] = {}
    marks = []
    for d in due:
        if d.amount is None:
            continue
        value = float(d.amount) * (-1 if d.outgoing else 1)
        change[d.day] = change.get(d.day, 0.0) + value
        if abs(value) >= BIG_EXPENSE:
            marks.append({"day": d.day.isoformat(), "title": d.title, "amount": round(value, 2)})
    labels, balance, level = [], [], cash
    for offset in range(days + 1):
        day = today + timedelta(days=offset)
        level += change.get(day, 0.0) if offset else 0.0
        labels.append(day.strftime("%d/%m"))
        balance.append(round(level, 2))
    return {"labels": labels, "balance": balance, "start": round(cash, 2), "end": balance[-1],
            "lowest": min(balance), "marks": marks[:6], "count": len(due)}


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
         "label": _("Categorie proposte dall'AI da confermare"), "url": url_for("transactions.index", tag=AI_TAG)},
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


SAME_AMOUNT = 0.03   # a recurring movement within 3% of a deadline known otherwise (installment, policy) repeats it
SHARED_WORDS = 2     # … when, without the debt link, it also shares at least two words of its name (or all of them)
MONTHLY_GAP = 35     # a series whose dates are never more than 35 days apart comes back every month: ordinary spending…
BIG_OF_SERIES = 1.5  # … and one of its dates is big only at 1.5 times the series' usual amount (a final balloon)
ORDINARY_RULES = ("FREQ=WEEKLY", "FREQ=MONTHLY")  # the calendar rules of a series due every week or every month
# the words the Scadenzario puts in its own titles, in Italian and in English: not a sign of the same thing
TITLE_WORDS = {"rata", "polizza", "installment", "policy"}


def _series(d: deadlines.Deadline) -> str:
    """What a deadline repeats: its series, its debt's plan, or itself."""
    if d.series:
        return d.series
    if d.kind == "installment":
        return d.key.rsplit("-", 1)[0]
    return d.key or f"{d.kind}:{d.title}"


def _source(d: deadlines.Deadline) -> str:
    """The record a deadline the app knows otherwise comes from: «debt<id>» for an installment, «policy<id>»."""
    if d.kind == "installment" and d.debt_id:
        return f"debt{d.debt_id}"
    return d.key if d.kind == "policy" else ""


def _names(due: list[deadlines.Deadline]) -> dict[str, tuple[set[str], set[str]]]:
    """{_source: (the words of its name, the words of its company)} of the debts and the policies among `due`, as
    saved: the Scadenzario's titles are translated («Installment», «Car policy») and say less than the record."""
    from app.models.wealth import Debt, InsurancePolicy

    debt_ids = {d.debt_id for d in due if d.kind == "installment" and d.debt_id}
    policy_ids = {int(d.key[len("policy"):]) for d in due
                  if d.kind == "policy" and d.key.startswith("policy") and d.key[len("policy"):].isdigit()}
    out: dict[str, tuple[set[str], set[str]]] = {}
    if debt_ids:
        for debt in Debt.query.filter(Debt.id.in_(debt_ids)):
            out[f"debt{debt.id}"] = (meaningful_words(debt.name), set())
    if policy_ids:
        for policy in InsurancePolicy.query.filter(InsurancePolicy.id.in_(policy_ids)):
            company = meaningful_words(policy.company)
            out[f"policy{policy.id}"] = (meaningful_words(policy.type) | company, company)
    return out


def _repeats(recurring: deadlines.Deadline, known: deadlines.Deadline, names: dict | None = None) -> bool:
    """A recurring movement that is the same commitment as a deadline the app knows otherwise (a debt installment,
    a policy, a PAC) in the same month: linked to the same debt, or — without the link — an amount within 3% and a
    name in common: at least two of its words, or all of them, or the policy's company. The name is the record's
    own (`names`, from _names), else the deadline's title without the Scadenzario's own words. One word alone is not
    enough: «Tagliando auto» is not «Polizza Auto · Allianz»."""
    if first_of_month(recurring.day) != first_of_month(known.day):
        return False
    if recurring.debt_id and known.debt_id:
        return recurring.debt_id == known.debt_id
    a, b = float(recurring.amount), float(known.amount)
    if abs(a - b) > SAME_AMOUNT * max(a, b):
        return False
    words, company = (names or {}).get(_source(known)) or (meaningful_words(known.title) - TITLE_WORDS, set())
    mine = meaningful_words(recurring.title)
    shared = words & mine
    return bool(words) and (len(shared) >= SHARED_WORDS or shared == words or bool(company and company <= mine))


def _comes_back_monthly(items: list[deadlines.Deadline]) -> bool:
    """A series due at least every month (rate, abbonamenti): a debt's installments (its plan is monthly by
    construction, wealth.schedule), a calendar rule that says so, or two dates or more never more than MONTHLY_GAP
    days apart — however many of them fall in the 12 months (a loan with its last installment, a series that starts
    in eight months)."""
    if any(d.kind == "installment" for d in items):
        return True
    if any(d.rrule.startswith(ORDINARY_RULES) and "INTERVAL=" not in d.rrule for d in items):
        return True
    days = sorted({d.day for d in items})
    return len(days) >= 2 and all((b - a).days <= MONTHLY_GAP for a, b in zip(days, days[1:]))


def _usual(items: list[deadlines.Deadline]) -> float:
    """The usual amount of a series: the most frequent one, the largest on a tie — a smaller last remainder of a
    loan ([450, 50]) is not the usual, and a final balloon after several regular dates is not either."""
    counts = Counter(float(d.amount) for d in items)
    return max(counts, key=lambda amount: (counts[amount], amount))


def _big_ones(due: list[deadlines.Deadline], names: dict | None = None) -> list[deadlines.Deadline]:
    """The big expenses among the outgoing deadlines with an amount: each commitment once (a recurring movement that
    repeats an installment or a policy is dropped: the plan or the policy is the more precise), none of those that
    come back every month (rate, abbonamenti: ordinary spending) unless one date is far above the usual, and at
    least BIG_EXPENSE. `names`: the records' own names (_names)."""
    known = [d for d in due if d.kind != "recurring"]
    once = [d for d in due if d.kind != "recurring" or not any(_repeats(d, k, names) for k in known)]
    by_series: dict[str, list] = {}
    for d in once:
        by_series.setdefault(_series(d), []).append(d)
    kept = []
    for items in by_series.values():
        if _comes_back_monthly(items):
            usual = _usual(items)
            items = [d for d in items if float(d.amount) >= BIG_OF_SERIES * usual]
        kept += [d for d in items if float(d.amount) >= BIG_EXPENSE]
    return kept


def big_expenses(today: date) -> dict:
    """The big expenses of the Scadenzario in the next 12 months (_big_ones: no commitment counted twice, no ordinary
    monthly installment), added up month by month."""
    first = first_of_month(today)
    months = [add_months(first, n) for n in range(12)]
    totals = {m: 0.0 for m in months}
    biggest: list[tuple[float, str, date]] = []
    due = [d for d in deadlines.between(today, add_months(first, 12) - timedelta(days=1))
           if d.amount is not None and d.outgoing]
    for d in _big_ones(due, _names(due)):
        totals[first_of_month(d.day)] = totals.get(first_of_month(d.day), 0.0) + float(d.amount)
        biggest.append((float(d.amount), d.title, d.day))
    biggest.sort(reverse=True)
    return {"labels": [month_label(month_index(m)) for m in months], "amounts": [round(totals[m], 2) for m in months],
            "total": round(sum(totals.values()), 2),
            "top": [{"amount": a, "title": t, "day": d} for a, t, d in biggest[:3]]}


SPARK_MONTHS = 6


def net_worth_spark(today: date) -> dict:
    """The net worth at the end of each of the last months and today (the little line of the card), and how much it
    changed since the end of last month."""
    first = first_of_month(today)
    ends = [add_months(first, -n) - timedelta(days=1) for n in range(SPARK_MONTHS - 1, -1, -1)] + [today]
    values = [round(float(wealth.balance_sheet(day)["net_worth"]), 2) for day in ends]
    return {"values": values, "change": round(values[-1] - values[-2], 2)}


def month_totals(today: date) -> dict:
    """Income, expenses and savings rate of the month under way, against last month and the monthly average of the
    12 months before it (the analyses' rule: no reconciliation, no reversal)."""
    from app.services import analytics

    start, end = month_bounds(today.year, today.month)
    previous_start = add_months(start, -1)
    average_start = add_months(start, -12)
    by_month = analytics.monthly_totals(average_start, start)
    months = 12
    avg_income = sum(v for (_day, kind), v in by_month.items() if kind == "income") / months
    avg_expenses = sum(v for (_day, kind), v in by_month.items() if kind == "expense") / months
    return {
        "label": month_label(month_index(start)), "start": start, "last": end - timedelta(days=1),
        "now": analytics.totals(start, end),
        "previous": analytics.totals(previous_start, start), "previous_label": month_label(month_index(previous_start)),
        "average": {"income": round(avg_income, 2), "expenses": round(avg_expenses, 2),
                    "savings_rate": analytics.savings_rate(avg_income, avg_expenses)},
    }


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


FAN_KEYS = ("ages", "p10", "p25", "p50", "p75", "p90", "needed", "retire_at", "retire_index", "success", "fire_age",
            "median_at_retirement", "first_broke", "gap")


def retirement_fan(today: date) -> dict | None:
    """The plan saved on the Pensione page as a fan of its Monte Carlo (the same seed as the page: the same figures),
    in today's euro. «unset»: no plan saved (its figures would be invented, UI-19); «invalid»: the saved plan does
    not pass its checks; «empty»: nothing to simulate (no wealth, saving or expenses). None: Previsioni not allowed."""
    if not sections.allowed("forecast"):
        return None
    found = planning.saved()
    if found is None:
        return {"state": "unset"}
    plan, saved_on = found
    try:
        plan.check()
    except ValueError:
        return {"state": "invalid"}
    if not (plan.wealth or plan.yearly_saving or plan.expenses):
        return {"state": "empty"}
    result = planning.simulate(plan, compare=False)
    fan = {key: result[key] for key in FAN_KEYS}
    return {"state": "ok", **fan, "horizon": plan.horizon,
            "saved_on": saved_on.strftime("%d/%m/%Y") if saved_on else None}


def debt_payoff(today: date) -> dict | None:
    """«Debiti: quando finisco»: wealth.payoff (P5), the same as Debiti → Panoramica. None: Debiti not allowed."""
    return wealth.payoff(today) if sections.allowed("debt") else None


def goals_eta(today: date) -> dict | None:
    """«Obiettivi: quando ci arrivo»: planning.goals_eta, the same list as on top of the Obiettivi page, read without
    writing. None: Obiettivi not allowed."""
    return planning.goals_eta(today) if sections.allowed("goals") else None


def future_income(today: date) -> dict | None:
    """«Rendite dei prossimi 12 mesi»: income_report.next_12, the estimate of Portafoglio → Rendite. None: Portafoglio
    not allowed."""
    return income_report.next_12(today) if sections.allowed("portfolio") else None


def net_worth_bridge(first: date, last: date, today: date) -> dict:
    """«Variazione del patrimonio»: net_worth_growth.bridge over the shared period (from the end of the day before it
    to its last day, or today), the same function as Contabilità → Crescita and the year in review."""
    return net_worth_growth.bridge(first, last, today)


def future_net_worth(today: date) -> dict | None:
    """«Patrimonio tra 10 anni»: planning.net_worth_path, with the assumptions of Pensione e FIRE. None: Previsioni
    not allowed."""
    return planning.net_worth_path(today) if sections.allowed("forecast") else None
