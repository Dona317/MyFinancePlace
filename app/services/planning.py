"""
Planning (F20): where the savings goals get to, and whether the money lasts after work.

Goals
- a goal linked to an account follows its balance; with a monthly saving and a yearly return it is projected month
  by month: the date it is reached, and the monthly saving needed to reach it by its date; three scenarios (return
  −2, as set, +2 points)

Retirement / FIRE (Monte Carlo)
- everything in today's euro: the yearly return drawn from a normal distribution (mean = expected return −
  inflation, the volatility given), the same seed every time so the page does not change at each visit
- until the retirement age: wealth × (1 + r) + yearly saving; after: wealth × (1 + r) − (expenses − pension)
- success = the money never runs out before the end of the horizon; the age of financial independence is the
  first at which the median wealth covers the yearly gap at the safe withdrawal rate
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from flask_babel import gettext as _

from app.extensions import db
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.wealth import Goal
from app.services import accounts, analytics, currency, periods, settings_store, wealth
from app.services.totals import value_total

RETIREMENT_KEY = "planning.retirement"
MAX_MONTHS = 600
RUNS = 1000
SEED = 20


# ── Goals ──────────────────────────────────────────────────────────────────────

def _account_saved(account: Account, on: date | None = None) -> float:
    """What a goal's account holds (never below zero), in the base currency; `on`: that day (None: everything)."""
    held = currency.to_base(accounts.balance(account, on), account.currency, on or date.today())
    return round(max(float(held), 0.0), 2)


def saved_now(goal: Goal) -> float:
    """What the goal has put aside, read without writing (the dashboard's GET must not dirty the session): the
    balance of its account when it is linked to one, else what was entered."""
    account = db.session.get(Account, goal.account_id) if goal.account_id else None
    return _account_saved(account) if account is not None else float(goal.saved_amount or 0)


def sync(goals: list[Goal]) -> None:
    """A goal linked to an account has saved what the account holds."""
    for goal in goals:
        if goal.account_id and db.session.get(Account, goal.account_id) is not None:
            goal.saved_amount = Decimal(str(saved_now(goal)))


def _monthly_rate(yearly: float) -> float:
    return (1 + yearly / 100) ** (1 / 12) - 1


def future_value(present: float, monthly: float, yearly_return: float, months: int) -> float:
    r = _monthly_rate(yearly_return)
    if r == 0:
        return present + monthly * months
    growth = (1 + r) ** months
    return present * growth + monthly * (growth - 1) / r


def months_to(target: float, present: float, monthly: float, yearly_return: float) -> int | None:
    """Months until `target` is reached (None: never, within fifty years)."""
    r, value = _monthly_rate(yearly_return), present
    for month in range(MAX_MONTHS + 1):
        if value >= target:
            return month
        value = value * (1 + r) + monthly
    return None


def required_monthly(target: float, present: float, yearly_return: float, months: int) -> float:
    """The monthly saving that reaches `target` in `months`."""
    if months <= 0:
        return max(target - present, 0.0)
    r = _monthly_rate(yearly_return)
    gap = target - present * (1 + r) ** months
    if gap <= 0:
        return 0.0
    return gap / months if r == 0 else gap * r / ((1 + r) ** months - 1)


@dataclass
class GoalPlan:
    goal: Goal
    monthly: float
    yearly_return: float
    months_left: int | None           # to the target date
    needed: float | None              # monthly saving to be on time
    reached_on: date | None           # with the saving and return set
    scenarios: list[tuple[float, date | None]] = field(default_factory=list)


def goal_plan(goal: Goal, today: date | None = None) -> GoalPlan:
    today = today or date.today()
    present, target = float(goal.saved_amount or 0), float(goal.target_amount)
    monthly, rate = float(goal.monthly_contribution or 0), float(goal.expected_return or 0)
    months_left = None
    if goal.target_date:
        months_left = max((goal.target_date.year - today.year) * 12 + goal.target_date.month - today.month, 0)
    needed = round(required_monthly(target, present, rate, months_left), 2) if months_left is not None else None

    def reached(r: float) -> date | None:
        n = months_to(target, present, monthly, r)
        return periods.add_months(today, n) if n is not None else None

    return GoalPlan(goal, monthly, rate, months_left, needed, reached(rate),
                    [(r, reached(r)) for r in (rate - 2, rate, rate + 2)])


PACE_MONTHS = 6  # without a monthly saving set, the pace is the growth of the linked account over these months
ETA_SHOWN = 5  # rows of the list


def is_emergency(goal: Goal) -> bool:
    return "emergenz" in (goal.name or "").lower()


def pace(goal: Goal, today: date) -> tuple[float | None, str | None]:
    """How much the goal gets each month and where that comes from: the monthly saving set («set»), else the growth
    of its account over the last PACE_MONTHS months («account»), else none (nothing set, or an account that did not
    grow: the list asks to set a saving, decision P)."""
    if goal.monthly_contribution and float(goal.monthly_contribution) > 0:
        return float(goal.monthly_contribution), "set"
    account = db.session.get(Account, goal.account_id) if goal.account_id else None
    if account is not None:
        grown = (_account_saved(account, today) - _account_saved(account, periods.add_months(today, -PACE_MONTHS))) / PACE_MONTHS
        if grown > 0:
            return round(grown, 2), "account"
    return None, None


def _eta_row(goal: Goal, present: float, today: date) -> dict:
    """One goal of the list «quando ci arrivo»: where it is, at what pace, when it gets there and whether in time."""
    target, rate = float(goal.target_amount), float(goal.expected_return or 0)
    monthly, source = pace(goal, today)
    months = months_to(target, present, monthly, rate) if monthly else None
    eta = periods.add_months(today, months) if months is not None else None
    dated, due = goal.target_date is not None, goal.target_date
    left = max((due.year - today.year) * 12 + due.month - today.month, 0) if dated else None
    if dated and due < today:
        state = "expired"
    elif monthly is None:
        state = "no_pace"
    elif not dated:
        state = "no_date"
    elif eta is None or (eta.year, eta.month) > (due.year, due.month):
        state = "late"
    else:
        state = "on_time"
    created = goal.created_at or today
    mark = None  # where it should be today: the share of the time from its creation to its date
    if dated and due > created:
        mark = round(min(max((today - created).days / (due - created).days * 100, 0.0), 100.0), 1)
    return {
        "id": goal.id, "name": goal.name, "emergency": is_emergency(goal), "state": state,
        "present": round(present, 2), "target": round(target, 2), "pct": round(min(present / target * 100, 100), 1) if target else 0.0,
        "pace": monthly, "pace_source": source, "rate": rate, "mark": mark,
        "eta": eta.strftime("%m/%Y") if eta else None, "months": months,
        "due": due.strftime("%m/%Y") if dated else None,
        "late_months": (eta.year - due.year) * 12 + eta.month - due.month if state == "late" and eta else None,
        "needed": round(required_monthly(target, present, rate, left), 2) if dated and state != "expired" else None,
        "account_id": goal.account_id,
    }


def goals_eta(today: date | None = None) -> dict:
    """The goals still open, each with the month it gets there at today's pace and whether that is in time (the
    dashboard's «Obiettivi: quando ci arrivo» and the top of the Obiettivi page). Read without writing: what is
    saved comes from saved_now(). Order: the emergency fund first, then the late and expired ones, then by date; at
    most ETA_SHOWN rows («more»: how many are left out). `shared`: the goals that follow the same account, whose
    money would be counted twice. JSON-safe: dates as «mm/aaaa»."""
    today = today or date.today()
    goals = Goal.query.order_by(Goal.target_date.is_(None), Goal.target_date, Goal.name).all()
    present = {g.id: saved_now(g) for g in goals}
    reached = [g for g in goals if present[g.id] >= float(g.target_amount)]
    rows = [_eta_row(g, present[g.id], today) for g in goals if g not in reached]
    urgent = ("late", "expired")
    rows.sort(key=lambda r: (not r["emergency"], r["state"] not in urgent, r["due"] is None,
                             (r["due"] or "")[3:] + (r["due"] or "")[:2], r["name"]))
    by_account: dict[int, list[str]] = {}
    for row in rows:
        if row["account_id"]:
            by_account.setdefault(row["account_id"], []).append(row["name"])
    return {
        "rows": rows[:ETA_SHOWN], "more": max(len(rows) - ETA_SHOWN, 0), "active_count": len(rows),
        "on_time_count": sum(r["state"] == "on_time" for r in rows),
        "dated_count": sum(r["due"] is not None for r in rows),
        "late_count": sum(r["state"] in urgent for r in rows), "late_names": [r["name"] for r in rows if r["state"] in urgent],
        "saved_total": round(sum(present.values()), 2), "target_total": round(sum(float(g.target_amount) for g in goals), 2),
        "completed_count": len(reached), "count": len(goals),
        "shared": [names for names in by_account.values() if len(names) > 1],
    }


# ── Retirement / FIRE ──────────────────────────────────────────────────────────

@dataclass
class Retirement:
    age: int = 40
    retire_at: int = 65
    horizon: int = 95
    wealth: float = 0.0               # investable today (cash + investments)
    yearly_saving: float = 0.0        # until retirement
    expenses: float = 0.0             # a year, after retirement, in today's euro
    pension: float = 0.0              # a year from the state and pension funds, from the retirement age
    expected_return: float = 5.0      # % a year, nominal
    volatility: float = 12.0          # % a year
    inflation: float = 2.0            # % a year
    withdrawal_rate: float = 4.0      # % of the wealth taken each year (the «4 % rule»)
    # The glide path (F22): the share in bonds at retirement and at the end, rising in a straight line in between, so
    # that a crash in the first years of withdrawals hurts less. Both 0: no glide (expected_return/volatility only)
    bonds_at_retirement: float = 0.0  # %
    bonds_at_horizon: float = 0.0     # %
    bond_return: float = 3.0          # % a year, nominal
    bond_volatility: float = 5.0      # % a year

    @property
    def glides(self) -> bool:
        return bool(self.bonds_at_retirement or self.bonds_at_horizon)

    def bond_share(self, age: int) -> float:
        """The share in bonds at an age: the retirement one before, then a straight line to the horizon's."""
        if age <= self.retire_at:
            return self.bonds_at_retirement / 100
        step = (age - self.retire_at) / (self.horizon - self.retire_at)
        return (self.bonds_at_retirement + (self.bonds_at_horizon - self.bonds_at_retirement) * step) / 100

    def check(self) -> None:
        if not 18 <= self.age < self.retire_at < self.horizon <= 110:
            raise ValueError(_("Le età devono essere in ordine: oggi < pensione < fine dell'orizzonte (al massimo 110)."))
        if self.volatility < 0 or self.withdrawal_rate <= 0 or self.wealth < 0 or self.expenses < 0:
            raise ValueError(_("Patrimonio, spese, volatilità e prelievo non possono essere negativi."))
        if not (0 <= self.bonds_at_retirement <= 100 and 0 <= self.bonds_at_horizon <= 100) or self.bond_volatility < 0:
            raise ValueError(_("Quote in obbligazioni tra 0 e 100; la loro volatilità non può essere negativa."))


def suggested(today: date | None = None) -> Retirement:
    """A starting point from the archive: investable wealth, a year of expenses and of saving at the saving pace of
    the app (P9: the last 12 complete months, on average over the months the archive covers)."""
    today = today or date.today()
    sheet = wealth.balance_sheet()
    pace = analytics.saving_pace(today)
    return Retirement(wealth=round(sheet["cash"] + sheet["investments"], 2), expenses=round(pace["monthly_expenses"] * 12, 2),
                      yearly_saving=round(max(pace["monthly"] * 12, 0), 2))


def saved() -> tuple[Retirement, date | None] | None:
    """The plan saved on the Pensione page and the day it was saved (None for a plan saved before that was kept);
    None when nothing was saved — the figures of suggested() are not a plan (the age 40 is invented, UI-19)."""
    data = settings_store.get_json(RETIREMENT_KEY, {}, expect=dict)
    if not data:
        return None
    known = {k: v for k, v in data.items() if k in Retirement.__dataclass_fields__}
    try:
        on = date.fromisoformat(data["saved_on"]) if data.get("saved_on") else None
    except (TypeError, ValueError):
        on = None
    return Retirement(**known), on


def load() -> Retirement:
    plan = saved()
    return plan[0] if plan else suggested()


def save(plan: Retirement, today: date | None = None) -> None:
    plan.check()
    settings_store.set_json(RETIREMENT_KEY, {**asdict(plan), "saved_on": (today or date.today()).isoformat()})


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(int(q * len(ordered)), len(ordered) - 1)]


BANDS = (0.1, 0.25, 0.5, 0.75, 0.9)  # the percentiles of the fan (G59)


def simulate(plan: Retirement, runs: int = RUNS, seed: int = SEED, glide: bool = True, compare: bool = True) -> dict:
    """The Monte Carlo of the plan; with a glide path, also the same run without it, to compare (`compare=False`
    skips that second run and keeps the glide path: the dashboard's block shows only the plan)."""
    plan.check()
    result = _simulate(plan, runs, seed, glide and plan.glides)
    if glide and plan.glides and compare:
        without = _simulate(plan, runs, seed, False)
        result["without"] = {"success": without["success"], "p10_end": without["p10"][-1], "p50_end": without["p50"][-1]}
        result["bonds"] = [round(plan.bond_share(age) * 100, 1) for age in result["ages"]]
    return result


def _simulate(plan: Retirement, runs: int, seed: int, glide: bool) -> dict:
    rng = random.Random(seed)
    mean, vol = (plan.expected_return - plan.inflation) / 100, plan.volatility / 100
    bond_mean, bond_vol = (plan.bond_return - plan.inflation) / 100, plan.bond_volatility / 100
    ages = list(range(plan.age, plan.horizon + 1))
    paths, successes, ran_out = [], 0, []
    gap = max(plan.expenses - plan.pension, 0.0)
    for _run in range(runs):
        value, path, broke = plan.wealth, [plan.wealth], None
        for age in ages[1:]:
            r = rng.gauss(mean, vol)
            if glide:
                share = plan.bond_share(age)
                r = (1 - share) * r + share * rng.gauss(bond_mean, bond_vol)
            value = value * (1 + r) + (plan.yearly_saving if age <= plan.retire_at else -gap)
            if value < 0 and broke is None:
                broke = age
            value = max(value, 0.0)
            path.append(value)
        paths.append(path)
        if broke is None:
            successes += 1
        else:
            ran_out.append(broke)
    bands = {q: [round(_percentile([p[i] for p in paths], q), 0) for i in range(len(ages))] for q in BANDS}
    retire_index = ages.index(plan.retire_at)
    at_retirement = bands[0.5][retire_index]
    needed = gap / (plan.withdrawal_rate / 100) if gap else 0.0
    fire_age = next((age for age, value in zip(ages, bands[0.5]) if needed and value >= needed), None)
    return {
        "ages": ages, "p10": bands[0.1], "p25": bands[0.25], "p50": bands[0.5], "p75": bands[0.75], "p90": bands[0.9],
        "retire_at": plan.retire_at, "retire_index": retire_index,
        "success": round(successes / runs * 100, 1),
        "median_at_retirement": at_retirement,
        "sustainable": round(at_retirement * plan.withdrawal_rate / 100, 0),
        "needed": round(needed, 0),
        "fire_age": fire_age,
        "first_broke": min(ran_out) if ran_out else None,
        "gap": round(gap, 0),
    }


# ── The net worth in 10 years (P10 of GRAFICI_IN_ARRIVO) ──────────────────────

PATH_MONTHS = 120
PATH_PAST_YEARS = 5
BAND = 2.0  # the band: the return 2 points lower and higher (decision F, as the goals' scenarios)
MIN_HISTORY = 3  # complete months of saving before the projection is worth drawing (dashboard_prefs.MIN_HISTORY)
INVESTED_LINES = (wealth.INVESTMENTS, "Previdenza complementare")  # what grows at the expected return


@dataclass
class Start:
    """Today's net worth in the buckets that move differently: the liquid money (0 % nominal: it loses the
    inflation), the investments (the expected return), the house and the other things that keep their value in
    today's euro, the vehicles (their value at the end of each month, worked out already), the debts with a plan
    (`debts`: each one's `path` — owed today and at the end of each month after — its `installment` and whether it
    is on a loan account, `account`) and the other debts, which stay as they are (no plan, Debiti vari, people)."""
    liquid: float = 0.0
    invested: float = 0.0
    real: float = 0.0
    vehicles: list[float] = field(default_factory=list)
    debts: list[dict] = field(default_factory=list)
    other_debts: float = 0.0


def _at(path: list[float], k: int) -> float:
    return path[min(k, len(path) - 1)] if path else 0.0


def project(start: Start, saving: float, share: float, rate: float, inflation: float, months: int = PATH_MONTHS,
            retire_month: int | None = None, retire_saving: float = 0.0) -> list[float]:
    """The net worth at the end of each month from today (month 0) to `months`, in today's euro. Every month the
    investments grow at the real return and get `share` of the saving, the liquid money loses the inflation and gets
    the rest; a saving below zero comes out of the liquid money, and the liquid money does not go below zero while
    there are investments to sell. A debt repaid gives its installment back to the saving (decision H); one on a
    loan account takes its capital out of the liquid money (that installment is a giroconto, not in the saving).
    The debts and the vehicles are in euro of their day, brought to today's. From `retire_month` the saving is
    `retire_saving` (the pension less the expenses) and nothing else."""
    grow = ((1 + rate / 100) / (1 + inflation / 100)) ** (1 / 12)
    lose = (1 + inflation / 100) ** (-1 / 12)
    liquid, invested, out = start.liquid, start.invested, []
    for k in range(months + 1):
        owed = start.other_debts + sum(_at(d["path"], k) for d in start.debts)
        out.append(liquid + invested + start.real + (_at(start.vehicles, k) - owed) * lose ** k)
        if k == months:
            break
        later = lose ** (k + 1)
        if retire_month is not None and k >= retire_month:
            month_saving = retire_saving
        else:
            freed = sum(d["installment"] for d in start.debts
                        if not d["account"] and _at(d["path"], 0) > 0 and _at(d["path"], k) <= 0)
            month_saving = saving + freed * later
        for d in start.debts:  # the capital of a loan account's installment leaves the cash as the debt goes down
            if d["account"]:
                liquid -= (_at(d["path"], k) - _at(d["path"], k + 1)) * later
        liquid, invested = liquid * lose, invested * grow
        if month_saving >= 0:
            invested += share * month_saving
            liquid += (1 - share) * month_saving
        else:
            liquid += month_saving
        if liquid < 0 < invested:
            taken = min(-liquid, invested)
            invested, liquid = invested - taken, liquid + taken
    return out


def _start(today: date) -> tuple[Start, dict]:
    """Today's balance sheet (the card's) in the buckets of project()."""
    sheet = wealth.balance_sheet(today)
    other = sheet["other_assets"]
    cars = [(h.value, float(h.depreciation_rate or 0)) for h in wealth.holdings_on(today) if h.asset_class == "Veicolo"]
    vehicles = [sum(value * (1 - rate / 100) ** (k / 12) for value, rate in cars) for k in range(PATH_MONTHS + 1)]
    paths = wealth.payoff_paths(today, PATH_MONTHS)
    start = Start(
        liquid=sum(sheet["current_assets"].values()) + other.get(wealth.PEOPLE_OWE_ME, 0.0),
        invested=sum(other.get(line, 0.0) for line in INVESTED_LINES),
        real=other.get("Immobili", 0.0) + other.get("Altri beni", 0.0) - vehicles[0],
        vehicles=vehicles if cars else [], debts=paths,
        other_debts=round(sheet["total_liabilities"] - sum(_at(d["path"], 0) for d in paths), 2))
    return start, sheet


def _invested_share(today: date, saved_total: float) -> float:
    """The share of the saving that went into the investments over the last 12 complete months: the money put into
    them (bought less sold) over what was saved, between 0 and 1."""
    from app.services import net_worth_growth  # here: net_worth_growth reads wealth and income_report

    if saved_total <= 0:
        return 0.0
    first, end = periods.last_complete_months(today, 12)
    ids = {h.id for h in wealth.holdings_on(today)
           if wealth.ASSET_CLASSES.get(h.asset_class, ("", False))[0] in INVESTED_LINES}
    flows = net_worth_growth.holding_flows(first - timedelta(days=1), end - timedelta(days=1))
    return min(max(sum(v for hid, v in flows.items() if hid in ids) / saved_total, 0.0), 1.0)


def _retirement(today: date) -> tuple[int | None, float, int | None]:
    """(month from today, monthly saving from then, year) of the retirement of the saved plan, when it falls within
    the projection. The figures of suggested() are not a plan (UI-19): without a saved plan, no retirement."""
    found = saved()
    if found is None:
        return None, 0.0, None
    plan, saved_on = found
    since = (today.year - saved_on.year) * 12 + today.month - saved_on.month if saved_on else 0
    month = (plan.retire_at - plan.age) * 12 - since
    if not 0 <= month <= PATH_MONTHS:
        return None, 0.0, None
    return month, -max(plan.expenses - plan.pension, 0.0) / 12, periods.add_months(today, month).year


def net_worth_path(today: date | None = None) -> dict:
    """P10: today's net worth carried month by month for 10 years, in today's euro (decision E) — the saving pace of
    the app (P9) less the holdings' income (the return is a total one), invested in the share of the last 12
    months, the return and the inflation of Pensione e FIRE (decision G; without a saved plan, its proposal), the
    liquid money at 0 % nominal, the debts down their plans with the installment of a debt repaid back in the saving
    (decision H), the vehicles losing value, the retirement of the saved plan when it comes within the 10 years. The
    band: the return 2 points lower and higher (decision F). The past: the net worth at the end of the last years
    (the Balance Sheet, P8) and today's, the same as the card. A point a year. JSON-safe. `empty`: «few» (less than
    3 complete months of saving), «none» (no net worth and no saving)."""
    today = today or date.today()
    pace = analytics.saving_pace(today)
    if pace["months"] < MIN_HISTORY:
        return {"empty": "few"}
    first, end = periods.last_complete_months(today, 12)
    received = value_total(Transaction.type == "income", Transaction.holding_id.isnot(None),
                           Transaction.date >= first, Transaction.date < end)
    saving = round(pace["monthly"] - received / pace["months"], 2)
    start, sheet = _start(today)
    now = round(sheet["net_worth"], 2)
    if not now and not saving:
        return {"empty": "none"}
    share = _invested_share(today, saving * pace["months"])
    plan = load()
    rate, inflation = float(plan.expected_return), float(plan.inflation)
    retire_month, retire_saving, retire_year = _retirement(today)
    low, central, high = (project(start, saving, share, r, inflation, PATH_MONTHS, retire_month, retire_saving)
                          for r in (rate - BAND, rate, rate + BAND))
    oldest = min(analytics.available_years())
    years = [y for y in range(today.year - PATH_PAST_YEARS, today.year) if y >= oldest]
    past = [round(wealth.balance_sheet(date(y, 12, 31))["net_worth"], 2) for y in years]
    marks = list(range(12, PATH_MONTHS + 1, 12))

    def ahead(values: list[float]) -> list:
        return [None] * len(past) + [now] + [round(values[k], 0) for k in marks]

    owed = [sum(_at(d["path"], k) for d in start.debts) for k in range(PATH_MONTHS + 1)]
    free = next((k for k, value in enumerate(owed) if value <= 0), None) if start.debts else None
    return {
        "empty": None,
        "labels": [str(y) for y in years] + [_("Oggi")] + [str(periods.add_months(today, k).year) for k in marks],
        "past": past + [now] + [None] * len(marks), "central": ahead(central), "low": ahead(low), "high": ahead(high),
        "today": now, "end": round(central[-1], 0), "end_low": round(low[-1], 0), "end_high": round(high[-1], 0),
        "end_year": periods.add_months(today, PATH_MONTHS).year, "monthly_saving": saving,
        "invested_share": round(share * 100, 0), "rate": rate, "inflation": inflation, "plan_saved": saved() is not None,
        "retire_year": retire_year,
        # the year the debts with a plan are repaid, when they are the only ones
        "debt_free_year": periods.add_months(today, free).year if free and not start.other_debts else None,
    }
