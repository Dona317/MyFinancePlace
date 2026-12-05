"""22 Nov 2026: income and expenses of the period on top of «Panoramica»; the cash-flow chart shown again. UI-69
(29 Nov 2026) and UI-84 (4 Dec 2026): an arrangement saved before put back to the new default once. UI-87 (5 Dec
2026, the user's choices block by block): «Panoramica» is a short page of its own — the cards of today, «Entrate e
uscite», three rows of 2/3 + 1/3 each with the link to its tab — and every tab has its own blocks; four new charts
with a «NEW» tag."""
import re
from datetime import date, timedelta
from decimal import Decimal

from app.models.account import Account
from app.models.wealth import Debt, Holding
from app.services import accounts, dashboard_charts, dashboard_prefs, settings_store
from app.services.periods import add_months
from tests.conftest import make_tx

# the steps of REVEALED before UI-69, and the resets
BEFORE_RESET = ["period_totals", "cashflow", "sankey", "sankey-2x2", "tabs-ui49"]
RESETS = ["all-charts-ui68", "macro-micro-ui84", "overview-ui87"]
OVERVIEW = ["period_totals", "sankey_year", "pace", "net_worth", "cashflow_cum", "investments", "future_balance"]


def _blocks(page: str) -> list[str]:
    return re.findall(r'<section class="fc-widget" data-widget="(\w+)"', page)


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


def test_panoramica_is_a_page_of_its_own(client, db):
    """UI-87: the cards of today, «Entrate e uscite», then the year's flow | this month's pace, the net worth | the
    cumulated flow, the investments | the next 12 months — nothing hidden, no bands, each block linked to its tab."""
    assert [key for key, _span, _tab in dashboard_prefs.OVERVIEW] == OVERVIEW
    assert dashboard_prefs.DEFAULT_HIDDEN == frozenset()
    assert [(w["id"], w["span"]) for w in dashboard_prefs.default_layout()] == [
        ("period_totals", 3), ("sankey_year", 2), ("pace", 1), ("net_worth", 2), ("cashflow_cum", 1),
        ("investments", 2), ("future_balance", 1)]
    page = client.get("/dashboard").get_data(as_text=True)
    assert _blocks(page) == OVERVIEW and not re.findall(r'<section class="fc-widget"[^>]* hidden>', page)
    assert "dash-band" not in page and "Come sto" not in page
    assert page.count('class="dash-block-more"') == 6  # every block but «Entrate e uscite»
    for widget, tab in dashboard_prefs.OVERVIEW_TAB.items():
        assert f'href="/dashboard?view={tab}" class="dash-block-more"' in _block(page, widget), widget
    assert [k["id"] for k in dashboard_prefs.default_kpis()] == ["net_worth", "liquidity", "year_savings", "to_fix"]
    for view in ("month", "wealth", "investments", "time", "future"):
        assert "dash-block-more" not in client.get(f"/dashboard?view={view}").get_data(as_text=True), view


def test_the_tabs_in_the_users_order_each_with_its_blocks(client, db):
    assert list(dashboard_prefs.VIEWS) == ["overview", "month", "wealth", "investments", "time", "future"]
    page = client.get("/dashboard").get_data(as_text=True)
    tabs = [page.index(name) for name in ("Panoramica", "Questo mese · ", "Net worth", "Portfolio", "Trend", "Outlook")]
    assert tabs == sorted(tabs)
    for view, (_title, _icon, blocks) in dashboard_prefs.VIEWS.items():
        if view == "overview":
            continue
        assert sum(span for _key, span in blocks) % 3 == 0, view  # rows of 2/3 + 1/3, a block alone takes the row
        assert _blocks(client.get(f"/dashboard?view={view}").get_data(as_text=True)) == [key for key, _span in blocks], view
    assert [k for k, _s in dashboard_prefs.VIEWS["month"][2]] == ["pace", "month_savings", "sankey", "money_map",
                                                                   "month_vs_average", "bridge"]
    # the blocks taken off the dashboard (the user's choice of 5 Dec 2026)
    for gone in ("to_fix", "net_worth_bridge", "debt_summary", "future_income", "next_days", "month_totals", "fire",
                 "big_expenses", "debt_payoff", "year_total"):
        assert gone not in dashboard_prefs.WIDGETS, gone


def test_the_new_charts_say_so(client, db):
    assert dashboard_prefs.NEW_BLOCKS == {"sankey_year", "cashflow_cum", "net_worth_mix", "month_vs_average"}
    db.session.add(make_tx(date=date.today().replace(day=1), description="Spesa", amount=50, category="Casa"))
    db.session.commit()
    for view, widget in (("overview", "sankey_year"), ("overview", "cashflow_cum"), ("wealth", "net_worth_mix"),
                         ("month", "month_vs_average")):
        page = client.get(f"/dashboard?view={view}").get_data(as_text=True)
        assert 'class="badge badge-neutral badge-new">NEW<' in _block(page, widget), widget
    assert "badge-new" not in _block(client.get("/dashboard").get_data(as_text=True), "pace")


def test_the_cards_on_top(client, db):
    """UI-87: the net worth, the months the cash covers with the cash under them, the year's saving, what to fix
    with an icon and the number on the right."""
    today = date.today()
    bank = Account(name="Corrente", kind="current", opening_balance=Decimal("3000"))
    db.session.add(bank)
    db.session.flush()
    db.session.add_all([
        make_tx(date=date(today.year, 1, 2), description="Stipendio", amount=2000, type="income", category="Stipendio",
                account_id=bank.id),
        make_tx(date=date(today.year, 1, 3), description="Spesa", amount=500, category="Casa", account_id=bank.id),
        make_tx(date=date(today.year - 1, 12, 3), description="Anno prima", amount=900, category="Casa", account_id=bank.id),
        make_tx(date=date(today.year, 1, 4), description="Senza categoria", amount=10, category=None, account_id=bank.id),
    ])
    db.session.commit()
    page = client.get("/dashboard").get_data(as_text=True)
    cards = page.split('id="kpi-grid"', 1)[1].split('id="fc-grid-now"', 1)[0]
    year = cards.split('data-widget="year_savings"', 1)[1].split("</section>", 1)[0]
    assert "Risparmio dell’anno" in year and 'data-amount="1490.0"' in year and f"{today.year} fino a oggi" in year
    liquidity = cards.split('data-widget="liquidity"', 1)[1].split("</section>", 1)[0]
    assert 'class="kpi-sub kpi-sub-amount" data-amount="3590.0"' in liquidity  # 3000 + 2000 − 500 − 900 − 10
    fix = cards.split('data-widget="to_fix"', 1)[1].split("</section>", 1)[0]
    assert 'class="fix-list kpi-fix-list"' in fix and "<strong>1</strong>" in fix and "bi-tag" in fix
    assert 'data-widget="month_savings"' not in cards  # the month's saving is a block of «Questo mese» now
    assert "Categorie proposte da confermare" not in fix  # none to confirm: the line is left out
    assert "dall'AI" not in page


def test_entrate_e_uscite_of_the_year_under_way_stops_today(client, db):
    today = date.today()
    page = client.get(f"/dashboard?year={today.year}").get_data(as_text=True)
    head = _block(page, "period_totals")
    assert f"Entrate e uscite — {today.year} · fino a oggi" in head
    assert f"end={today.isoformat()}" in head
    past = _block(client.get(f"/dashboard?year={today.year - 1}").get_data(as_text=True), "period_totals")
    assert f"Entrate e uscite — {today.year - 1}" in past and f"{today.year - 1} · fino a oggi" not in past
    assert f"end={today.year - 1}-12-31" in past


def test_confronta_on_a_year_under_way_takes_the_same_days_a_year_before(client, db):
    today = date.today()
    later = add_months(today, -12) + timedelta(days=1)  # a year before, the day after today: not in the comparison
    db.session.add_all([
        make_tx(date=date(today.year - 1, 1, 1), description="Gennaio prima", amount=100, category="Casa"),
        make_tx(date=later, description="Dopo", amount=7000, category="Casa"),
    ])
    db.session.commit()
    page = client.get(f"/dashboard?year={today.year}&compare=1").get_data(as_text=True)
    head = _block(page, "period_totals")
    if later.year == today.year - 1:  # not on 31 Dec, when the day after is in the next year
        assert f"{today.year - 1}: € 100,00" in head and "7.100" not in head


def test_the_month_against_its_average(app, client, db):
    """UI-87: each category of this month so far against its monthly average of the 12 months before (no
    reconciliation; older months left out)."""
    today = date.today()
    first = today.replace(day=1)
    db.session.add_all([
        make_tx(date=first, description="Affitto", amount=500, category="Casa"),
        make_tx(date=first, description="Cinema", amount=70, category="Svago"),
        make_tx(date=first, description="Riconciliazione", amount=900, category=accounts.reconciliation_category()),
        make_tx(date=add_months(first, -1), description="Affitto", amount=600, category="Casa"),
        make_tx(date=add_months(first, -12), description="Affitto", amount=600, category="Casa"),
        make_tx(date=add_months(first, -13), description="Molto prima", amount=9999, category="Casa"),
    ])
    db.session.commit()
    with app.test_request_context():
        mv = dashboard_charts.month_vs_average(today)
    assert mv["rows"] == [{"category": "Casa", "now": 500.0, "average": 100.0},
                          {"category": "Svago", "now": 70.0, "average": 0.0}]
    assert mv["now"] == 570.0 and mv["average"] == 100.0 and mv["history"]
    page = client.get("/dashboard?view=month").get_data(as_text=True)
    block = _block(page, "month_vs_average")
    assert 'id="monthVsAverageChart"' in block and "Speso finora <strong>€ 570,00</strong>" in block
    assert "makeBarChart('monthVsAverageChart'" in page and "horizontal: true" in page


def test_the_month_against_its_average_folds_the_small_ones(app, db):
    today = date.today()
    first = today.replace(day=1)
    db.session.add_all([make_tx(date=first, description=f"C{k}", amount=100 - k, category=f"Categoria {k}")
                        for k in range(10)])
    db.session.commit()
    with app.test_request_context():
        rows = dashboard_charts.month_vs_average(today)["rows"]
    assert len(rows) == dashboard_charts.VERSUS_LINES + 1 and rows[-1] == {
        "category": "Altre", "other": True, "now": 92.0 + 91.0, "average": 0.0}


def test_an_empty_month_against_its_average(client, db):
    block = _block(client.get("/dashboard?view=month").get_data(as_text=True), "month_vs_average")
    assert "Nessuna spesa questo mese né nei 12 mesi prima." in block and "monthVsAverageChart" not in block


def test_the_months_saving_is_a_block_of_questo_mese(client, db):
    first = date.today().replace(day=1)
    db.session.add_all([
        make_tx(date=first, description="Stipendio", amount=2000, type="income", category="Stipendio"),
        make_tx(date=first, description="Affitto", amount=500, category="Casa"),
    ])
    db.session.commit()
    block = _block(client.get("/dashboard?view=month").get_data(as_text=True), "month_savings")
    assert "Risparmio del mese" in block and "75%" in block and "€ 1.500,00 risparmiati finora" in block


def test_the_composition_of_the_net_worth(app, client, db):
    bank = Account(name="Corrente", kind="current", opening_balance=Decimal("4000"))
    db.session.add_all([bank, Holding(name="ETF", isin="IE00BK5BQT80", asset_class="ETF", quantity=10, avg_price=100,
                                      current_price=150, opening_quantity=10, opening_price=100),
                        Debt(name="Mutuo", type="Mutuo", principal=100000, annual_rate=3, term_months=240,
                             start_date=date(2024, 1, 1))])
    db.session.commit()
    with app.test_request_context():
        mix = dashboard_charts.net_worth_mix(date.today())
    kinds = {a["kind"]: a["amount"] for a in mix["assets"]}
    assert kinds["cash"] == 4000.0 and kinds["investments"] == 1500.0 and mix["debts"] > 0
    assert mix["net_worth"] == round(mix["total_assets"] - mix["debts"], 2)
    page = client.get("/dashboard?view=wealth").get_data(as_text=True)
    block = _block(page, "net_worth_mix")
    assert 'id="netWorthMixChart"' in block and "Portafoglio investimenti" in block and "Liquidità" in block
    assert 'class="acc-debt">−' in block and "nw-mix-total" in block and "/accounting/balance-sheet" in block
    assert "makeDoughnutChart('netWorthMixChart'" in page


def test_the_composition_of_an_empty_archive(client, db):
    block = _block(client.get("/dashboard?view=wealth").get_data(as_text=True), "net_worth_mix")
    assert "Nessun bene registrato" in block and "netWorthMixChart" not in block


def test_the_composition_folds_the_small_lines(app, db, monkeypatch):
    from app.services import wealth

    lines = {f"Bene {k}": 100.0 * (k + 1) for k in range(8)}
    sheet = {"current_assets": {"Liquidità": 50.0}, "other_assets": lines, "total_assets": 3650.0,
             "total_liabilities": 0.0, "net_worth": 3650.0}
    monkeypatch.setattr(wealth, "balance_sheet", lambda day: sheet)
    with app.test_request_context():
        assets = dashboard_charts.net_worth_mix(date.today())["assets"]
    assert len(assets) == dashboard_charts.MIX_LINES and assets[-1]["name"] == "Altri beni"
    assert assets[-1]["amount"] == 300.0 + 200.0 + 100.0 + 50.0 and assets[0] == {"name": "Bene 7", "amount": 800.0, "kind": "other"}


def test_the_cumulated_flow_and_the_years_flow(client, db):
    today = date.today()
    db.session.add_all([
        make_tx(date=date(today.year, 1, 5), description="Stipendio", amount=1500, type="income", category="Stipendio"),
        make_tx(date=date(today.year, 1, 9), description="Spesa", amount=80, category="Casa"),
    ])
    db.session.commit()
    page = client.get(f"/dashboard?year={today.year}").get_data(as_text=True)
    cum = _block(page, "cashflow_cum")
    assert 'id="cashFlowCumChart"' in cum and "€ 1.420,00" in cum and f"Flusso cumulato — {today.year}" in cum
    assert "makeLineChart('cashFlowCumChart'" in page
    flow = _block(page, "sankey_year")
    assert f'data-start="{today.year}-01-01"' in flow and f'data-end="{today.isoformat()}"' in flow
    assert "sankey-versus" not in flow and "apri il report del periodo" in flow  # no ▲▼ against a month
    past = _block(client.get(f"/dashboard?year={today.year - 1}").get_data(as_text=True), "sankey_year")
    assert "ghost-card" in past and "Il flusso si disegna appena il periodo ha entrate o uscite." in past


def test_reveal_with_nothing_saved(db):
    assert dashboard_prefs.reveal() == BEFORE_RESET + RESETS
    assert dashboard_prefs.layout() == dashboard_prefs.default_layout() and dashboard_prefs.previous_layout() is None
    assert dashboard_prefs.reveal() == []


def test_an_arrangement_saved_before_goes_to_the_new_default_once(client, db):
    """UI-87: once, the arrangement saved before is put back to the default and kept apart; the cards on top, the
    switches of Impostazioni → Dashboard stay (but the Sankey's, on again as before)."""
    saved = [{"id": "sankey", "span": 1, "height": 1, "visible": True}, {"id": "cashflow", "span": 3, "visible": False}]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, BEFORE_RESET)
    kpis = [{"id": "liquidity", "span": 2, "visible": True}]
    settings_store.set_json(dashboard_prefs.KPI_SETTING, kpis)
    settings_store.set_json("ui.settings", {"dashboard_sankey": False, "dashboard_future": False})
    assert dashboard_prefs.reveal() == RESETS
    assert dashboard_prefs.layout() == dashboard_prefs.default_layout()
    # one copy, under the latest reset (UI-87)
    assert settings_store.get_json(dashboard_prefs.BEFORE_SETTINGS["overview-ui87"], None, expect=list) == saved
    for step in ("all-charts-ui68", "macro-micro-ui84"):
        assert settings_store.get_json(dashboard_prefs.BEFORE_SETTINGS[step], None, expect=list) is None
    assert settings_store.get_json(dashboard_prefs.KPI_SETTING, None, expect=list) == kpis
    switches = settings_store.get_json("ui.settings", expect=dict)
    assert switches["dashboard_sankey"] is True and switches["dashboard_future"] is False  # a switch turned off stays off
    assert dashboard_prefs.reveal() == []  # once
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'data-widget="future_balance"' not in page and 'id="layout-notice"' not in page


def test_older_pending_steps_are_marked_done_without_applying_them(db):
    saved = [dict(w, visible=True) for w in dashboard_prefs.default_layout()]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, ["cashflow", "period_totals"])
    assert dashboard_prefs.reveal() == ["sankey", "sankey-2x2", "tabs-ui49"] + RESETS
    layout = {w["id"]: w for w in dashboard_prefs.layout()}
    assert layout["pace"]["visible"] and layout["net_worth"]["visible"]  # «tabs-ui49» would have hidden them
    assert "sankey" not in layout  # the month's flow is in «Questo mese» only
    assert set(settings_store.get_json(dashboard_prefs.REVEALED_SETTING, [], expect=list)) == set(dashboard_prefs.REVEALED)


def test_the_reset_is_said_once(client, db):
    """UI-87: said once at the bottom, without the way back (the old blocks are in the tabs now); the route that put
    the arrangement back still answers an old page."""
    saved = [dict(w, span=1) for w in dashboard_prefs.default_layout()]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, BEFORE_RESET)
    # saved on the page in bands, as a real arrangement is: without it upgrade() drops it before reveal() runs
    settings_store.set(dashboard_prefs.VERSION_SETTING, str(dashboard_prefs.LAYOUT_VERSION))
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'id="layout-notice"' in page and "La Panoramica è nuova" in page
    assert "Ripristina la disposizione di prima" not in page and 'action="/dashboard/layout/restore"' not in page
    assert 'id="layout-notice"' not in client.get("/dashboard").get_data(as_text=True)  # once
    response = client.post("/dashboard/layout/restore")
    assert response.status_code == 302 and response.headers["Location"].endswith("/dashboard")
    assert dashboard_prefs.layout() == dashboard_prefs.normalize_layout(saved) and dashboard_prefs.previous_layout() is None
    client.post("/dashboard/layout/restore")  # nothing left to put back
    assert "una disposizione di prima da ripristinare." in client.get("/dashboard").get_data(as_text=True)
    assert client.post("/dashboard/layout/restore", headers={"Origin": "http://elsewhere.example"}).status_code == 403


def test_the_flow_of_money_is_in_questo_mese_and_its_switch_is_on_again(client, db):
    assert ("sankey", 2) in dashboard_prefs.VIEWS["month"][2]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, dashboard_prefs.default_layout())
    settings_store.set_json("ui.settings", {"dashboard_sankey": False})
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, ["cashflow", "period_totals"])
    assert dashboard_prefs.reveal() == ["sankey", "sankey-2x2", "tabs-ui49"] + RESETS
    assert settings_store.get_json("ui.settings", expect=dict)["dashboard_sankey"] is True
    assert dashboard_prefs.reveal() == []
    assert 'data-widget="sankey"' in client.get("/dashboard?view=month").get_data(as_text=True)


def test_an_arrangement_saved_now_needs_no_step(db):
    dashboard_prefs.save_layout([{"id": "sankey_year", "span": 2, "height": 2}, {"id": "sankey", "span": 2}])
    assert dashboard_prefs.reveal() == []
    layout = dashboard_prefs.layout()
    assert next(w for w in layout if w["id"] == "sankey_year")["height"] == 2
    assert "sankey" not in {w["id"] for w in layout}  # not a block of «Panoramica»


def test_the_flow_of_money_covers_the_current_month(client, db):
    today = date.today()
    page = client.get(f"/dashboard?view=month&year={today.year}").get_data(as_text=True)
    assert "Flusso del denaro — " in page
    # drawn for the month under way (its «i» says so), or an empty month: the grey sketch (UI-19, UI-70)
    drawn = f'data-start="{today.replace(day=1).isoformat()}"' in page and "Sempre il mese in corso, aggiornato a oggi" in page
    assert drawn or "Il flusso si disegna appena il mese ha entrate o uscite." in page


def test_questo_mese_does_not_follow_a_single_month_chosen(client, db):
    """UI-83: the tab «Questo mese» is always today's month, whatever the period bar says."""
    today = date.today()
    db.session.add_all([
        make_tx(date=date(2024, 3, 1), description="Stipendio", amount=1000, type="income", category="Stipendio"),
        make_tx(date=date(2024, 3, 10), description="Spesa marzo", amount=50, category="Casa"),
        make_tx(date=today.replace(day=1), description="Stipendio", amount=2000, type="income", category="Stipendio"),
        make_tx(date=today.replace(day=1), description="Spesa oggi", amount=70, category="Svago"),
    ])
    db.session.commit()
    page = client.get("/dashboard?view=month&year=2024&part=M03").get_data(as_text=True)
    assert f'data-start="{today.replace(day=1).isoformat()}"' in page and 'data-start="2024-03-01"' not in page
    money_map = _block(page, "money_map")
    assert "Svago" in money_map and "Casa" not in money_map
    assert f"type=expense&amp;start={today.replace(day=1).isoformat()}" in money_map
    assert "Questo mese · " in page and 'class="period-range"' not in page  # no period bar on a tab that does not follow it


def test_conti_e_carte_opens_on_the_accounts_without_an_overview(client, db):
    page = client.get("/accounts/").get_data(as_text=True)
    assert "I saldi per tipo di conto" not in page and "bi-grid-1x2" not in page
    assert client.get("/accounts/?tab=overview").status_code == 200  # an old link lands on the accounts
    # UI-48: the second tab of Transazioni, with its own tabs below; no longer in the side menu
    tabs = page.split('aria-label="Transazioni"')[1]
    assert tabs.index("/transactions/") < tabs.index("/accounts/") and "Sezioni di conti e carte" in page
    assert 'href="/accounts/"' not in page.split('class="sidebar-nav"')[1].split("</nav>")[0]
    assert 'aria-label="Transazioni"' in client.get("/banking/").get_data(as_text=True)


def test_the_investments_block_in_panoramica(client, db):
    db.session.add(Holding(name="ETF", isin="IE00BK5BQT80", asset_class="ETF", quantity=10, avg_price=100,
                           opening_quantity=10, opening_price=100))
    db.session.commit()
    block = _block(client.get("/dashboard").get_data(as_text=True), "investments")
    assert 'data-span="2"' in block and "XIRR" in block and 'id="dashInvClassChart"' in block


def test_the_budget_history_tab(client, db):
    page = client.get("/lifestyle/budget?month=2026-06&tab=history")
    assert page.status_code == 200
