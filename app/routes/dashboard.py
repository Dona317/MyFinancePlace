from datetime import date, timedelta

from apiflask import APIBlueprint
from flask import current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_babel import format_date
from flask_babel import gettext as _

from app.models.wealth import Debt
from app.services import (
    analytics,
    budgets,
    dashboard_charts,
    dashboard_prefs,
    encrypted_backup,
    forecast,
    history_filler,
    i18n,
    market_data,
    onboarding,
    open_banking,
    performance,
    portfolio_models,
    portfolio_overview,
    price_feed,
    reports,
    sankey,
    settings_store,
    shared_period,
    valuations,
    wealth,
)
from app.services.periods import month_index, month_label, month_labels, month_start
from app.services.ui_settings import autonomy_target, current_settings

dashboard_bp = APIBlueprint(
    "dashboard",
    __name__,
    tag="Dashboard"
)


DRAWDOWN_MONTHS = 36  # «Calo dal massimo»: always the last 36 month-ends, whatever the period (UI-83)
TREND_LINES = 6  # categories drawn one by one in the monthly lines; the rest are added up in «Altre»
PIE_PARTS = ("year", "H1", "H2", "Q1", "Q2", "Q3", "Q4")  # the doughnuts: the whole year, a half or a quarter
COMPARE_SETTING = "dashboard.compare"
# Typical unexpected expenses («cigni neri»): what each would take from the savings
SHOCKS = (("car", 4000), ("appliance", 700), ("house", 8000), ("health", 2500))


def _translated(trend: dict) -> dict:
    """Series names like «Altre» / «Senza categoria» in the interface language (user categories stay as they are)."""
    return {**trend, "datasets": [{**ds, "key": ds["label"], "label": i18n.tr(ds["label"])} for ds in trend["datasets"]]}


def _forecast_figures(today: date) -> dict | None:
    """Income, expenses and savings rate the forecast gives for the period chosen in Settings (None: turned off, or
    the forecast is not «ok» — too little history, movements that stop, months too irregular: UI-90)."""
    choice = dashboard_prefs.forecast_choice()
    if choice == "off":
        return None
    prefs = forecast.preferences()
    fc = forecast.load(prefs["method"], prefs["window"], 12 if choice == "year" else 1, prefs["recurring"], today=today)
    if not fc.ok or not fc.months:  # fc.ok: at least forecast.MIN_HISTORY months, among the rest
        return None
    if choice == "current":
        rows, label = [fc.months[0]], fc.months[0]["label"]
    elif choice == "next" and len(fc.months) > 1:
        rows, label = [fc.months[1]], fc.months[1]["label"]
    else:
        rows, label = fc.months[1:], str(dashboard_prefs.FORECASTS["year"])
    income = round(sum(r["income"] for r in rows), 2)
    expenses = round(sum(r["expenses"] for r in rows), 2)
    return {"label": label, "income": income, "expenses": expenses, "savings_rate": analytics.savings_rate(income, expenses)}


def _rates() -> dict:
    """The debt block's rate: the average interest rate of the debts weighted by what is still owed. (The portfolio's
    returns computed here before were shown nowhere: a whole performance report at every opening, for nothing.)"""
    debts = [d for d in Debt.query.all() if (getattr(d, "active", True) is not False)]
    owed = [(float(d.balance or d.principal or 0), float(d.annual_rate or 0)) for d in debts]
    weight = sum(amount for amount, _rate in owed)
    return {"debt_rate": round(sum(amount * rate for amount, rate in owed) / weight, 2) if weight else None}


def _savings_flow(cash_flow: dict) -> dict:
    """The cash-flow chart's extra lines: saved each month, and saved since the first of the 12 months (bars)."""
    saved = [round(i - e, 2) for i, e in zip(cash_flow["income"], cash_flow["expenses"])]
    running, cumulative = 0.0, []
    for value in saved:
        running += value
        cumulative.append(round(running, 2))
    income_cum, expense_cum, a, b = [], [], 0.0, 0.0
    for i, e in zip(cash_flow["income"], cash_flow["expenses"]):
        a, b = a + i, b + e
        income_cum.append(round(a, 2))
        expense_cum.append(round(b, 2))
    return {"saved": saved, "saved_cumulative": cumulative, "income_cumulative": income_cum, "expenses_cumulative": expense_cum}


def _health(kpis: dict, today: date) -> dict:
    """Months of spending covered without a salary (cash alone, cash and investments) and what a typical
    unexpected expense takes from the savings, in share of the liquid money and months of saving to rebuild it
    (the saving pace of the app, P9: the last 12 complete months)."""
    run = kpis["autonomy"]
    avg = run.get("avg_expenses")
    avg_saving = analytics.saving_pace(today)["monthly"]
    liquid = run.get("liquid") or 0.0
    shocks = [{"key": key, "amount": amount,
               "share": round(amount / liquid * 100, 1) if liquid > 0 else None,
               "months": round(amount / avg_saving, 1) if avg_saving > 0 else None} for key, amount in SHOCKS]
    return {
        "months_cash": round(liquid / avg, 1) if avg else None,
        "months_invested": round((liquid + kpis["total_investments"]) / avg, 1) if avg else None,
        "avg_saving": round(avg_saving, 2),
        "shocks": shocks,
    }


def part_label(year: int, part: str) -> str:
    """Short name of the charts' period: «2026», «1H26», «2Q26 (Apr–Giu)»."""
    if part == "year":
        return str(year)
    number, kind = part[1], part[0]
    if kind == "H":
        return f"{number}{kind}{year % 100:02d}"
    names = month_labels()
    first = (int(number) - 1) * 3
    return f"{number}{kind}{year % 100:02d} ({names[first]}–{names[first + 2]})"


def _this_month(today: date) -> tuple[date, date]:
    """UI-83: the month of the band «Questo mese» — always the current one, whatever the period bar says (the
    user's decision of 4 Dec 2026): [its first day, its next first day)."""
    first = today.replace(day=1)
    return first, month_start(month_index(first) + 1)


def _before_label(period: shared_period.Period, start: date, end: date) -> str:
    """UI-81: the name of the period «Confronta» puts beside the chosen one — the one of the same length just before,
    [start, end) — written as the period bar writes it: «2025», «Ott 2026», «1H26», «2021–2023»."""
    if period.unit == "years":
        length = period.year_to - period.year + 1
        return shared_period.Period(period.year - length, period.year_to - length).label()
    before = period.shift(-1)
    if before is not None:
        return before.label()
    names = month_labels()  # the last twelve months: the twelve before them
    last = end - timedelta(days=1)
    return f"{names[start.month - 1]} {start.year} – {names[last.month - 1]} {last.year}"


def _chart_months(start: date, end: date, today: date) -> range:
    """The month indexes of the charts' period, up to the current month."""
    return range(month_index(start), min(month_index(end) - 1, month_index(today)) + 1)


def _flow(months: range) -> dict:
    """Income and expenses of each month of the period, and the expenses of the same months a year before (F65)."""
    labels, income, expenses = [], [], []
    for index in months:
        totals = analytics.totals(month_start(index), month_start(index + 1))
        labels.append(month_label(index))
        income.append(totals["income"])
        expenses.append(totals["expenses"])
    before = analytics.monthly_totals(month_start(months[0] - 12), month_start(months[-1] - 11)) if months else {}
    return {"labels": labels, "income": income, "expenses": expenses,
            "expenses_previous": [before.get((month_start(index - 12), "expense"), 0.0) for index in months]}


def _net_worth_trend(months: range, today: date) -> dict:
    """Each month-end of the period (today for the current month), from the end of the month before it (so January
    alone has two points): cash, investments, other assets and debts, and the net worth they make."""
    ends = [min(month_start(index + 1) - timedelta(days=1), today) for index in range(months[0] - 1, months[-1] + 1)]
    rows = [wealth.balance_sheet(d) for d in ends]
    return {
        "labels": [d.strftime("%m/%y") for d in ends],
        "cash": [r["cash"] for r in rows],
        "investments": [r["investments"] for r in rows],
        "other": [round(r["total_assets"] - r["cash"] - r["investments"], 2) for r in rows],
        "debts": [-r["total_liabilities"] for r in rows],
        "net_worth": [r["net_worth"] for r in rows],
    }


@dashboard_bp.route("/")
def index():
    return redirect(url_for("dashboard.dashboard"))


@dashboard_bp.route("/dashboard")
def dashboard():
    # F109: an empty archive never set up starts with the tutorial (the tests turn it on where they need it)
    if (not current_app.testing or current_app.config.get("ONBOARDING")) and onboarding.needed():
        return redirect(url_for("onboarding.index"))
    valuations.refresh_daily()  # the depreciation of the cars and the like, once a day
    price_feed.refresh_in_background()  # the day's prices, once a day (when turned on)
    market_data.seed_in_background()  # F114: an empty price database from the shipped one, internet or not
    history_filler.run_in_background()  # F110: the past closes of the holdings and the ECB rates, once a day
    encrypted_backup.run_in_background()  # the automatic encrypted backup, when due
    open_banking.run_in_background()  # F107: the bank connections due, downloaded in a thread
    today = date.today()
    settings = current_settings()
    dashboard_prefs.upgrade()  # an arrangement saved before the bands (UI-18) goes to the new page once
    # blocks hidden before and shown now (income and expenses of the period, the cash flow); UI-69: the arrangement
    # saved before put back to the default once, with a message at the bottom that can bring it back
    revealed_now = dashboard_prefs.reveal()
    layout_notice = any(step in dashboard_prefs.RESET_STEPS for step in revealed_now) and bool(dashboard_prefs.previous_layout())
    # the tabs on top: «Panoramica» (the bands, as arranged in Modifica) or one of the views with its own blocks
    view = request.args.get("view", "overview")
    view = view if view in dashboard_prefs.VIEWS else "overview"
    arranged = dashboard_prefs.layout() if view == "overview" else dashboard_prefs.view_layout(view)
    layout = [w for w in arranged if settings.get(dashboard_prefs.WIDGETS[w["id"]][2], True)]
    # «Debito totale» in Settings switched the old card of the debts: now it switches the block that took its place
    layout = [w for w in layout if w["id"] != "debt_summary" or settings.get("dashboard_debt", True)]
    # and «Investimenti» the block of the investments in short
    layout = [w for w in layout if w["id"] != "investments" or settings.get("dashboard_investments", True)]
    # P2: a block of a section the user may not use (switched off, or blocked) is not on the page nor computed
    layout = [w for w in layout if dashboard_prefs.block_allowed(w["id"])]
    # UI-18: the blocks band by band (the order inside a band is the user's)
    band_order = list(dashboard_prefs.BANDS)
    if view == "overview":
        layout.sort(key=lambda w: band_order.index(dashboard_prefs.BAND_OF[w["id"]]))
    # a view is one grid, without bands
    band_of = dashboard_prefs.BAND_OF if view == "overview" else {w["id"]: "now" for w in layout}
    shown = {w["id"] for w in layout if w["visible"]}
    kpis = analytics.dashboard_kpis(today)
    last_12 = analytics.last_12_months(today)  # the savings card: the last 12 months, whatever the period
    # One period for the whole page, cards and charts — the shared one (F101): chosen here or on Entrate, Uscite,
    # Transazioni, Report, Budget. Any year can be chosen, from three before the first with data to the next one.
    years = shared_period.years(analytics.available_years(), today)
    period = shared_period.current(today)
    pie_start, pie_end = period.bounds(today)
    year, year_to, part = pie_start.year, (pie_end - timedelta(days=1)).year, period.part
    # UI-83: the charts over time (Trend, Net worth) read a month, a quarter or a half as its year up to its end, so
    # they never shrink to one point; «Entrate e uscite» keeps the period itself; «Questo mese» is today's month
    win_start, win_end = shared_period.time_window(period, today)
    chart_months = _chart_months(win_start, win_end, today)
    cash_flow = _flow(chart_months)
    trend_end = month_start(chart_months[-1] + 1) if chart_months else win_start + timedelta(days=1)
    month_first, month_end = _this_month(today)

    def trend_of(kind: str) -> dict:
        return _translated(analytics.category_trend(win_start, trend_end, TREND_LINES, kind, other=True))

    period_totals = analytics.totals(pie_start, pie_end)
    # F101: «Confronta con il periodo prima» — the period of the same length just before, under the cards (kept)
    if request.args.get("compare") in ("0", "1"):
        settings_store.set(COMPARE_SETTING, request.args["compare"])
    compare = settings_store.get(COMPARE_SETTING, "0") == "1"
    before_start, before_end = reports.previous_range(pie_start, pie_end)
    before_totals = analytics.totals(before_start, before_end) if compare else None
    before_label = _before_label(period, before_start, before_end)
    # UI-83: the cards on top are today's; «Portafoglio e debiti» (in «Entrate e uscite») and «Debiti» (in Net worth)
    # are at the end of the period, today for the period under way
    as_of = min(pie_end - timedelta(days=1), today)
    sheet = wealth.balance_sheet(as_of) if as_of != today else None
    period_end = {"as_of": as_of, "total_debt": sheet["total_liabilities"] if sheet else kpis["total_debt"],
                  # the Portafoglio page's «Valore totale» (property and vehicles included) on the same day: P8, with
                  # the units and the prices of that day (today's for the period under way)
                  "portfolio_value": round(sum(wealth.value_on(h, as_of) for h in wealth.holdings_on(as_of)), 2)}
    cards = {card: {"start": pie_start, "end": pie_end, "totals": period_totals} for card in dashboard_prefs.WINDOW_CARDS}
    # UI-18: the new blocks, each computed only when it is on the page
    new_blocks = {
        "pace": dashboard_charts.spending_pace,
        # UI-83: the bridge is the band «Questo mese»: today's month, whatever the period
        "bridge": dashboard_charts.month_bridge,
        "next_days": dashboard_charts.next_days, "budget_top": dashboard_charts.budgets_near_limit,
        "month_totals": dashboard_charts.month_totals,
        "future_balance": dashboard_charts.future_balance,
        "big_expenses": dashboard_charts.big_expenses,
        "fire": dashboard_charts.retirement_fan,
        # round 2: from today, whatever the period (the same services as Debiti, Obiettivi and Rendite)
        "debt_payoff": dashboard_charts.debt_payoff,
        "goals_eta": dashboard_charts.goals_eta,
        "future_income": dashboard_charts.future_income,
        # round 3: why the net worth changed over the time window (Crescita's function), and where it goes in 10
        # years from today (the assumptions of Pensione e FIRE)
        "net_worth_bridge": lambda day: dashboard_charts.net_worth_bridge(win_start, win_end - timedelta(days=1), day),
        "future_net_worth": dashboard_charts.future_net_worth,
        # the peak always from the start of the history; shown: the last 36 month-ends (Portfolio looks at today)
        "drawdown": lambda day: performance.underwater(portfolio_models.investments(), day, months=DRAWDOWN_MONTHS),
    }
    # computed for the blocks on the page, hidden ones too: Modifica shows a hidden block without a reload (UI-49:
    # most of them start hidden in «Panoramica»)
    on_page = {w["id"] for w in layout}
    extra = {key: compute(today) if key in on_page else None for key, compute in new_blocks.items()}
    # «Come sto»: the cards on top (and the «Da sistemare» block, when shown)
    kpi_shown = {k["id"] for k in dashboard_prefs.kpi_layout() if k["visible"]} if view == "overview" else set()
    extra["to_fix"] = dashboard_charts.to_fix(today) if {"to_fix"} & (shown | kpi_shown) else []
    extra["spark"] = dashboard_charts.net_worth_spark(today) if "net_worth" in kpi_shown else None
    extra["month_saving"] = dashboard_charts.month_saving(today, last_12) if "month_savings" in kpi_shown else None
    return render_template(
        "dashboard/index.html",
        kpis=kpis, period_end=period_end, today=today,
        cards=cards,
        forecast_figures=_forecast_figures(today),
        rates=_rates() if "debt_summary" in shown else {},
        cash_flow=cash_flow,
        savings_flow=_savings_flow(cash_flow),
        year=year, year_to=year_to, years=years, part=part, pie_parts=PIE_PARTS, pie_start=pie_start, pie_last=pie_end - timedelta(days=1),
        period=period,
        win_start=win_start, win_last=win_end - timedelta(days=1), window_label=shared_period.window_label(period, today),
        compare=compare, before_totals=before_totals, before_label=before_label,
        expense_breakdown=analytics.category_breakdown(win_start, win_end, "expense"),
        income_breakdown=analytics.category_breakdown(win_start, win_end, "income"),
        # UI-83: «Dove va il denaro» is the band «Questo mese»: the expenses of today's month
        month_breakdown=analytics.category_breakdown(month_first, month_end, "expense") if "money_map" in shown else [],
        expense_trend=trend_of("expense"),
        income_trend=trend_of("income"),
        period_totals=period_totals,
        part_labels={p: part_label(year, p) for p in PIE_PARTS},
        period_label=period.label(),
        savings=analytics.savings_rates_by_year(today),
        # the flow of the money of the month under way, up to today (UI-45; UI-83: whatever the period bar says)
        sankey=sankey.flow(month_first, today + timedelta(days=1)) if "sankey" in shown else None,
        sankey_start=month_first, sankey_last=today,
        sankey_month=month_label(month_index(month_first)),
        sankey_previous_month=month_label(month_index(month_first) - 1),
        month_first=month_first, month_last=month_end - timedelta(days=1),
        month_title=format_date(today, "LLLL y"),  # «dicembre 2026», in the title of the band «Questo mese»
        net_worth_trend=_net_worth_trend(chart_months, today) if "net_worth" in shown and chart_months else None,
        extra=extra,
        bands=dashboard_prefs.BANDS, band_of=band_of, view=view, band_views=dashboard_prefs.BAND_VIEW,
        view_tabs=[(key, url_for("dashboard.dashboard", view=None if key == "overview" else key), title, icon)
                   for key, (title, icon, _blocks) in dashboard_prefs.VIEWS.items()],
        health=_health(kpis, today),
        investments=portfolio_overview.dashboard_blocks(today) if shown & {"investments", "investments_trend"} else None,
        budget_alerts=budgets.alerts(today),
        autonomy_target=autonomy_target(),
        layout=layout,
        widgets=dashboard_prefs.WIDGETS, block_sections=dashboard_prefs.BLOCK_SECTION,
        kpi_layout=dashboard_prefs.kpi_layout(), kpi_titles=dashboard_prefs.KPI_CARDS,
        period_on_page=view in dashboard_prefs.PERIOD_VIEWS,
        layout_notice=layout_notice,
    )


@dashboard_bp.route("/dashboard/layout/restore", methods=["POST"])
def restore_layout():
    """UI-69: «Ripristina la disposizione di prima» — the arrangement of «Panoramica» saved before the new default."""
    if dashboard_prefs.restore_previous_layout():
        flash(_("Disposizione di prima ripristinata."), "success")
    else:
        flash(_("Non c'è una disposizione di prima da ripristinare."), "info")
    return redirect(url_for("dashboard.dashboard"))


@dashboard_bp.route("/dashboard/layout", methods=["POST"])
def save_layout():
    """Blocks of the page, in order, each 1–3 thirds of the row, shown or hidden: {"widgets": [...]}; the cards on
    top the same way, 1–2 columns: {"kpis": [...]}; or {"reset": true} for both."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error=_("Atteso un oggetto JSON.")), 400
    # a view other than «Panoramica» (?view=month): its own blocks, saved apart
    view = request.args.get("view", "overview")
    if view != "overview":
        if view not in dashboard_prefs.VIEWS:
            return jsonify(error=_("Vista sconosciuta.")), 400
        if data.get("reset"):
            return jsonify(layout=dashboard_prefs.reset_view_layout(view))
        if not isinstance(data.get("widgets"), list):
            return jsonify(error=_("Manca l'elenco dei blocchi.")), 400
        return jsonify(layout=dashboard_prefs.save_view_layout(view, data["widgets"]))
    if data.get("reset"):
        return jsonify(layout=dashboard_prefs.reset_layout())
    if not isinstance(data.get("widgets"), list) and not isinstance(data.get("kpis"), list):
        return jsonify(error=_("Manca l'elenco dei blocchi.")), 400
    saved = {}
    if isinstance(data.get("widgets"), list):
        saved["layout"] = dashboard_prefs.save_layout(data["widgets"])
    if isinstance(data.get("kpis"), list):
        saved["kpis"] = dashboard_prefs.save_kpis(data["kpis"])
    return jsonify(**saved)
