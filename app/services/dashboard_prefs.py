"""
The dashboard's choices, saved for every visit (in app_settings, not in the browser):
- the forecast the top cards show under the figure (closing of this month, next month, next 12 months, none);
- the blocks below the cards: their order, their width (a third, two thirds or the whole row: never more than
  three per row) and whether they are hidden from the page. Settings → Dashboard lists them in the same order.
The cards that add up money (income, expenses, savings rate) follow the period of the page.
"""
from __future__ import annotations

from app.services import settings_store
from app.services.i18n import _l

# The top cards that add up money over the period of the page
WINDOW_CARDS = ("income", "expenses", "savings_rate")


# ── The forecast under the cards ──────────────────────────────────────────────

FORECASTS = {
    "next":    _l("Prossimo mese"),
    "current": _l("Chiusura del mese in corso"),
    "year":    _l("Prossimi 12 mesi"),
    "off":     _l("Nessuna previsione"),
}
DEFAULT_FORECAST = "next"
FORECAST_SETTING = "dashboard.forecast"
MIN_HISTORY = 3  # complete months of history before a forecast is worth showing


def forecast_choice() -> str:
    value = settings_store.get(FORECAST_SETTING, DEFAULT_FORECAST)
    return value if value in FORECASTS else DEFAULT_FORECAST


def save_forecast_choice(value: str) -> str:
    value = value if value in FORECASTS else DEFAULT_FORECAST
    settings_store.set(FORECAST_SETTING, value)
    return value


# ── The blocks below the cards ────────────────────────────────────────────────

# id: (title, default width in thirds of the row, the Settings switch that turns it on)
WIDGETS = {
    # «Come sto»
    "health":        (_l("Salute finanziaria"), 2, "dashboard_health"),
    "to_fix":        (_l("Da sistemare"), 1, "dashboard_health"),
    # «Questo mese»
    "pace":          (_l("Ritmo di spesa"), 2, "dashboard_month_charts"),
    "bridge":        (_l("Bridge del mese"), 2, "dashboard_month_charts"),
    "next_days":     (_l("Prossimi 30 giorni"), 1, "dashboard_month_charts"),
    "budget_top":    (_l("Budget più vicini al limite"), 1, "dashboard_month_charts"),
    # where the money goes: the map of the expenses (tiles as big as each category); the flow from the income to the
    # expenses (Sankey) is a block of its own
    "money_map":     (_l("Dove va il denaro"), 1, "dashboard_sankey"),
    "sankey":        (_l("Flusso del denaro"), 3, "dashboard_sankey"),
    "expense_pie":   (_l("Uscite per categoria"), 1, "dashboard_expense_pie"),
    "income_pie":    (_l("Entrate per categoria"), 1, "dashboard_income_pie"),
    "year_total":    (_l("Totale del periodo"), 1, "dashboard_net"),
    # what the old cards on top showed: income, expenses and savings rate of the period (with the forecast and the
    # comparison), and the debts — in the views «Questo mese» and «Patrimonio»
    "period_totals": (_l("Entrate e uscite del periodo"), 3, "dashboard_net"),
    # the month under way only (22 Nov 2026): the first block of «Questo mese», against last month and the average
    "month_totals":  (_l("Entrate e uscite del mese"), 3, "dashboard_net"),
    "debt_summary":  (_l("Debiti"), 1, "dashboard_net_worth_trend"),
    # «Nel tempo»
    "net_worth":     (_l("Andamento del patrimonio"), 2, "dashboard_net_worth_trend"),
    "net_worth_bridge": (_l("Variazione del patrimonio"), 1, "dashboard_net_worth_trend"),
    "cashflow":      (_l("Flusso di cassa e risparmio"), 2, "dashboard_cashflow_chart"),
    "savings_trend": (_l("Tasso di risparmio mese per mese"), 1, "dashboard_savings_trend"),
    "expense_trend": (_l("Uscite per categoria nel tempo"), 2, "dashboard_category_trends"),
    "income_trend":  (_l("Entrate per categoria nel tempo"), 1, "dashboard_category_trends"),
    # F48 (D13): the investments in short, next to the full overview in the Portfolio
    "investments":       (_l("Investimenti in breve"), 1, "dashboard_portfolio_blocks"),
    "investments_trend": (_l("Investimenti: valore e versato"), 1, "dashboard_portfolio_blocks"),
    "drawdown":      (_l("Calo dal massimo"), 1, "dashboard_portfolio_blocks"),
    # «Futuro»
    "future_balance": (_l("Saldo dei prossimi 12 mesi"), 2, "dashboard_future"),
    "big_expenses":  (_l("Uscite grosse dei prossimi 12 mesi"), 1, "dashboard_future"),
    "future_net_worth": (_l("Patrimonio tra 10 anni"), 2, "dashboard_future"),
    "fire":          (_l("Pensione e indipendenza finanziaria"), 1, "dashboard_future"),
    "goals_eta":     (_l("Obiettivi: quando ci arrivo"), 1, "dashboard_future"),
    "debt_payoff":   (_l("Debiti: quando finisco"), 1, "dashboard_future"),
    "future_income": (_l("Rendite dei prossimi 12 mesi"), 1, "dashboard_future"),
}
# P2 (GRAFICI_IN_ARRIVO): the section whose data a block shows. A user who may not use that section (switched off
# in Moduli, or blocked by an administrator) does not get the block, nor is its data computed.
BLOCK_SECTION = {
    "investments": "portfolio", "investments_trend": "portfolio", "drawdown": "portfolio", "future_income": "portfolio",
    "fire": "forecast", "future_net_worth": "forecast", "goals_eta": "goals", "debt_payoff": "debt",
}


def block_allowed(block: str) -> bool:
    """The block may be shown: its section (BLOCK_SECTION), if it has one, is allowed to the user."""
    from app.services import sections  # not at the top: sections reads ui_settings, which reads this module

    section = BLOCK_SECTION.get(block)
    return section is None or sections.allowed(section)


# UI-18: the bands of the page, from the most urgent to the slowest, every one open (UI-25: «Nel tempo» and «Futuro»
# started closed, and nobody opened them).
# UI-69 (29 Nov 2026): «Panoramica» shows every chart again, read top to bottom as a story — how I am, where the money
# goes this month, how it goes over time, what is coming. At three columns each band closes in full rows: the whole
# row for the Sankey and the rows of figures, two thirds for the charts along the months or the days, a third for
# lists, doughnuts, cards and sketches; the two halves of a row speak of the same thing.
BANDS = {
    # the figures of the period of the bar, under the cards of «Come sto»; the Sankey comes right after
    "now":    (_l("Come sto"), ("period_totals", "to_fix"), True),
    # the flow of the money of the month first, the whole row; then the pace with the budgets, the categories of
    # the period (map and doughnuts), the bridge with the next 30 days
    "month":  (_l("Questo mese"), ("sankey", "pace", "budget_top", "money_map", "expense_pie", "income_pie", "bridge",
                                    "next_days", "month_totals", "year_total"), True),
    # the cash flow with the savings rate, the net worth with its change, the categories over time, the portfolio,
    # the financial health (the last 12 months) with the debts
    "time":   (_l("Nel tempo"), ("cashflow", "savings_trend", "net_worth", "net_worth_bridge", "expense_trend",
                                  "income_trend", "investments", "investments_trend", "drawdown", "health",
                                  "debt_summary"), True),
    "future": (_l("Futuro"), ("future_balance", "big_expenses", "future_net_worth", "fire", "goals_eta",
                               "debt_payoff", "future_income"), True),
}
# UI-49: the tab of a band, linked from the band's title in «Panoramica» («Apri la scheda →», UI-69)
BAND_VIEW = {"month": "month", "time": "time", "future": "future"}
BAND_OF = {widget: band for band, (_title, members, _open) in BANDS.items() for widget in members}

LAYOUT_SETTING = "dashboard.layout"
SPANS = (1, 2, 3)
HEIGHTS = (0, 1, 2, 3)  # 0: as tall as its content (and its row); 1–3: medium, tall, very tall


# Hidden at first (Modifica shows them again). UI-69: only three blocks that are not charts and repeat figures already
# on the page — the month's totals (in the Sankey's header now), the period's total (the figures of «Come sto» drawn
# as bars), «Da sistemare» (the card on top, with its links)
DEFAULT_HIDDEN = {"to_fix", "month_totals", "year_total"}
# UI-49 (26 Nov 2026, replaced by UI-69): «Panoramica» kept «Come sto» and one chart of each band; the others went to
# the tabs. Kept for the step «tabs-ui49» below, which an older archive may still have pending.
MOVED_TO_TABS = ("month_totals", "pace", "bridge", "money_map", "budget_top", "next_days", "expense_pie", "income_pie",
                 "year_total", "net_worth", "investments_trend", "savings_trend", "net_worth_bridge", "expense_trend",
                 "income_trend", "investments", "debt_summary", "drawdown", "big_expenses", "future_net_worth", "fire",
                 "goals_eta", "debt_payoff", "future_income")
# Changes made once on an arrangement saved before (22 Nov 2026: income and expenses of the period, and the cash-flow
# chart, were hidden); what the user changes afterwards in Modifica stays
REVEALED = ("period_totals", "cashflow", "sankey", "sankey-2x2", "tabs-ui49", "all-charts-ui68")
# a step of REVEALED that also gives a block its size: «sankey-2x2» = the Sankey two columns wide and two rows tall
REVEALED_SHAPES = {"sankey-2x2": ("sankey", {"span": 2, "height": 2})}
# a step of REVEALED that hides blocks instead (they went to a tab of their own)
HIDDEN_STEPS = {"tabs-ui49": MOVED_TO_TABS}
# a step of REVEALED that puts the arrangement back to the default once, keeping a copy of the one saved before
# (UI-69: every chart in «Panoramica», in the new order and sizes); the steps before it are marked done unapplied
RESET_STEPS = ("all-charts-ui68",)
BEFORE_SETTING = "dashboard.layout.before_ui68"
REVEALED_SETTING = "dashboard.revealed"
UI_SETTINGS_KEY = "ui.settings"  # ui_settings.SETTINGS_KEY (not imported: ui_settings reads this module)


def default_layout() -> list[dict]:
    """Band by band (BANDS), in the sketch's order and widths."""
    return [{"id": key, "span": WIDGETS[key][1], "height": 0, "visible": key not in DEFAULT_HIDDEN}
            for _title, members, _open in BANDS.values() for key in members]


def normalize_layout(items) -> list[dict]:
    """Known blocks once each, in the given order, width 1–3, height 0–3; blocks missing from it are added at the end."""
    out, seen = [], set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("id") not in WIDGETS or item["id"] in seen:
            continue
        seen.add(item["id"])
        try:
            span = int(item.get("span"))
        except (TypeError, ValueError):
            span = WIDGETS[item["id"]][1]
        height = item.get("height", 0)
        out.append({"id": item["id"], "span": span if span in SPANS else WIDGETS[item["id"]][1],
                    "height": height if height in HEIGHTS else 0, "visible": item.get("visible", True) is not False})
    return out + [w for w in default_layout() if w["id"] not in seen]


def layout() -> list[dict]:
    return normalize_layout(settings_store.get_json(LAYOUT_SETTING, [], expect=list))


def save_layout(items) -> list[dict]:
    items = normalize_layout(items)
    settings_store.set_json(LAYOUT_SETTING, items)
    _mark_current()  # arranged on the new page: no upgrade over it,
    settings_store.set_json(REVEALED_SETTING, list(REVEALED))  # and no step of reveal() either
    return items


def reset_layout() -> list[dict]:
    settings_store.set(LAYOUT_SETTING, None)
    settings_store.set(KPI_SETTING, None)
    return default_layout()


# The cards on top: their order, width (one or two columns) and whether they are shown. "tbd" keeps a place for
# what comes next.
KPI_CARDS = {
    # UI-18: «Come sto» — net worth, the month's saving, the months the cash covers, what to fix. The old cards
    # (income, expenses, savings rate of the period, investments, debts) are blocks of the views now.
    "net_worth":     _l("Patrimonio netto"),
    "month_savings": _l("Risparmio del mese"),
    "liquidity":     _l("Liquidità"),
    "to_fix":        _l("Da sistemare"),
}
KPI_SETTING = "dashboard.kpis"
KPI_SPANS = (1, 2)



def default_kpis() -> list[dict]:
    """The four cards of «Come sto» shown, the net worth two columns wide; the others hidden (Modifica shows them)."""
    return [{"id": key, "span": 2 if key == "net_worth" else 1, "visible": True} for key in KPI_CARDS]


def normalize_kpis(items) -> list[dict]:
    """Known cards once each, in the given order, width 1–2; cards missing from it are added at the end."""
    out, seen = [], set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("id") not in KPI_CARDS or item["id"] in seen:
            continue
        seen.add(item["id"])
        span = item.get("span", 1)
        out.append({"id": item["id"], "span": span if span in KPI_SPANS else 1, "visible": item.get("visible", True) is not False})
    return out + [k for k in default_kpis() if k["id"] not in seen]


def kpi_layout() -> list[dict]:
    return normalize_kpis(settings_store.get_json(KPI_SETTING, [], expect=list))


def save_kpis(items) -> list[dict]:
    items = normalize_kpis(items)
    settings_store.set_json(KPI_SETTING, items)
    _mark_current()
    return items


# The views of the page (the tabs on top): «Panoramica» is the page in bands, as arranged in Modifica; the others
# show their own blocks, in this order and width, whatever is hidden in the overview.
# UI-63: the views with blocks that follow the shared period show the period row; «Futuro» and «Investimenti» start
# from today and have none
PERIOD_VIEWS = ("overview", "month", "time", "wealth")

VIEWS = {
    "overview":    (_l("Panoramica"), "grid-1x2", ()),
    "month":       (_l("Questo mese"), "calendar-month", (("month_totals", 3), ("pace", 2), ("bridge", 1),
                    ("money_map", 1), ("budget_top", 1), ("next_days", 1), ("sankey", 3), ("expense_pie", 1), ("income_pie", 1),
                    ("year_total", 1), ("cashflow", 3), ("expense_trend", 3))),
    # UI-49: the bands «Nel tempo» and «Futuro» of the overview, each a tab with all its charts
    "time":        (_l("Nel tempo"), "graph-up", (("cashflow", 2), ("net_worth", 1), ("savings_trend", 1),
                    ("net_worth_bridge", 1), ("investments_trend", 1), ("expense_trend", 2), ("income_trend", 2),
                    ("investments", 1), ("debt_summary", 1), ("drawdown", 1))),
    "future":      (_l("Futuro"), "hourglass-split", (("future_balance", 2), ("big_expenses", 1), ("future_net_worth", 2),
                    ("fire", 1), ("goals_eta", 1), ("debt_payoff", 1), ("future_income", 1))),
    "wealth":      (_l("Patrimonio"), "bank", (("net_worth", 3), ("net_worth_bridge", 1), ("health", 1),
                    ("debt_summary", 1), ("debt_payoff", 1), ("future_net_worth", 2), ("big_expenses", 1))),
    "investments": (_l("Investimenti"), "briefcase", (("investments", 1), ("investments_trend", 2), ("drawdown", 1),
                    ("future_income", 1), ("fire", 1))),
}


VIEW_SETTING = "dashboard.view.%s"


def default_view_layout(view: str) -> list[dict]:
    return [{"id": key, "span": span, "height": 0, "visible": True} for key, span in VIEWS[view][2]]


def _normalize_view(view: str, items) -> list[dict]:
    """The view's own blocks once each, in the given order (width 1–3, height 0–3, shown or hidden); its blocks
    missing from it at the end, as in the view's default; other blocks dropped."""
    own = {key for key, _span in VIEWS[view][2]}
    kept = [w for w in normalize_layout(items) if w["id"] in own]
    given = {item.get("id") for item in items if isinstance(item, dict)} if isinstance(items, list) else set()
    out = [w for w in kept if w["id"] in given]
    return out + [w for w in default_view_layout(view) if w["id"] not in {x["id"] for x in out}]


def view_layout(view: str) -> list[dict]:
    """A view's blocks as arranged in its Modifica (the default the first time)."""
    return _normalize_view(view, settings_store.get_json(VIEW_SETTING % view, [], expect=list))


def save_view_layout(view: str, items) -> list[dict]:
    items = _normalize_view(view, items)
    settings_store.set_json(VIEW_SETTING % view, items)
    return items


def reset_view_layout(view: str) -> list[dict]:
    settings_store.set(VIEW_SETTING % view, None)
    return default_view_layout(view)


LAYOUT_VERSION = 3  # 2: the dashboard in bands (UI-18, 20 Nov 2026); 3: the cards of «Come sto», map and flow apart
VERSION_SETTING = "dashboard.layout_version"


def _mark_current() -> None:
    settings_store.set(VERSION_SETTING, str(LAYOUT_VERSION))


def upgrade() -> bool:
    """An arrangement saved before the bands goes to the new page once: blocks and cards. True when it did."""
    try:
        version = int(settings_store.get(VERSION_SETTING, 0) or 0)
    except (TypeError, ValueError):
        version = 0
    if version >= LAYOUT_VERSION:
        return False
    settings_store.set(LAYOUT_SETTING, None)
    settings_store.set(KPI_SETTING, None)
    settings_store.set(VERSION_SETTING, str(LAYOUT_VERSION))
    return True


def reveal() -> list[str]:
    """The blocks of REVEALED shown once on an arrangement saved before them, or hidden once (HIDDEN_STEPS: moved to
    a tab), or the whole arrangement put back to the default once (RESET_STEPS: the one saved before is kept in
    BEFORE_SETTING, and the steps before the reset are marked done without applying them); returns the steps done
    now. What the user changes afterwards stays; the cards on top, the views' arrangements and the switches of
    Impostazioni → Dashboard are not touched (but the Sankey's, as when it was shown again)."""
    done = set(settings_store.get_json(REVEALED_SETTING, [], expect=list))
    todo = [key for key in REVEALED if key not in done]
    if not todo:
        return []
    resets = [i for i, key in enumerate(todo) if key in RESET_STEPS]
    changes: dict[str, dict] = {}
    if resets:
        saved = settings_store.get_json(LAYOUT_SETTING, None, expect=list)
        if saved:  # kept, so that «Ripristina la disposizione di prima» can put it back
            settings_store.set_json(BEFORE_SETTING, saved)
            settings_store.set(LAYOUT_SETTING, None)
        changes["sankey"] = {"visible": True}  # the Sankey leads «Questo mese»: its switch on again (below)
    # after a reset only the steps that come later apply (an older one would hide again what the default shows)
    for key in todo[resets[-1] + 1:] if resets else todo:
        if key in HIDDEN_STEPS:
            for block in HIDDEN_STEPS[key]:
                changes[block] = {"visible": False}
            continue
        block, shape = REVEALED_SHAPES.get(key, (key, {}))
        changes.setdefault(block, {"visible": True}).update(shape)

    saved = settings_store.get_json(LAYOUT_SETTING, None, expect=list)
    if saved:
        for item in saved:
            if isinstance(item, dict) and item.get("id") in changes:
                item.update(changes[item["id"]])
        settings_store.set_json(LAYOUT_SETTING, saved)
    if "sankey" in changes:  # its switch in Impostazioni → Dashboard, on again with it
        ui = settings_store.get_json(UI_SETTINGS_KEY, None, expect=dict)
        if isinstance(ui, dict) and ui.get("dashboard_sankey") is False:
            settings_store.set_json(UI_SETTINGS_KEY, {**ui, "dashboard_sankey": True})
    settings_store.set_json(REVEALED_SETTING, sorted(done | set(todo)))
    return todo


def previous_layout() -> list | None:
    """The arrangement saved before the reset of UI-69, while it can still be put back."""
    return settings_store.get_json(BEFORE_SETTING, None, expect=list) or None


def restore_previous_layout() -> bool:
    """Puts back the arrangement saved before the reset of UI-69 (its copy is then dropped); False when there is none."""
    saved = previous_layout()
    if not saved:
        return False
    settings_store.set_json(LAYOUT_SETTING, saved)
    settings_store.set(BEFORE_SETTING, None)
    _mark_current()
    return True


def settings_order() -> list[str]:
    """The Settings switches of the blocks, in the order of the dashboard (each switch once)."""
    return list(dict.fromkeys(WIDGETS[w["id"]][2] for w in layout()))
