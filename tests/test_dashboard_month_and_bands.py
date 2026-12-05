"""22 Nov 2026: income and expenses of the period under «Come sto» (Panoramica), of the month under way in «Questo
mese»; «Nel tempo» and «Futuro» open; the cash-flow chart shown again. UI-69 (29 Nov 2026): every chart in
«Panoramica», and an arrangement saved before put back to the new default once (the one before can come back).
UI-84 (4 Dec 2026): the bands from the macro to the micro, a second reset of the same kind."""
from datetime import date, timedelta

from app.services import accounts, dashboard_charts, dashboard_prefs, settings_store
from app.services.periods import add_months
from tests.conftest import make_tx


def test_the_month_card_counts_the_month_only(client, db):
    today = date.today()
    first = today.replace(day=1)
    last_month = add_months(first, -1)
    db.session.add_all([
        make_tx(date=first, description="Stipendio", amount=2000, type="income", category="Stipendio"),
        make_tx(date=first, description="Affitto", amount=500, category="Casa"),
        make_tx(date=first, description="Riconciliazione", amount=900, category=accounts.reconciliation_category()),
        make_tx(date=last_month, description="Stipendio", amount=1800, type="income", category="Stipendio"),
        make_tx(date=last_month, description="Affitto", amount=600, category="Casa"),
        make_tx(date=first - timedelta(days=400), description="Molto prima", amount=9999, category="Casa"),
    ])
    db.session.commit()
    card = dashboard_charts.month_totals(today)
    assert card["now"]["income"] == 2000 and card["now"]["expenses"] == 500  # no reconciliation, no older months
    assert card["now"]["savings_rate"] == 75.0
    assert card["previous"]["income"] == 1800 and card["previous"]["expenses"] == 600
    assert card["average"] == {"income": 150.0, "expenses": 50.0, "savings_rate": 66.7}
    page = client.get("/dashboard?view=month").get_data(as_text=True)
    assert 'data-widget="month_totals"' in page and f"Entrate e uscite — {card['label']}" in page
    assert "Media 12 mesi" in page and 'data-widget="period_totals"' not in page


def test_panoramica_shows_the_period_card_first_and_every_band_open(client, db):
    page = client.get("/dashboard").get_data(as_text=True)
    assert page.index('data-widget="period_totals"') < page.index('data-band="wealth"')  # the head, no title
    assert all(f'data-band="{band}" open' in page for band in ("wealth", "investments", "time", "month", "future"))
    assert 'data-widget="cashflow"' in page and "mfp-dash-band-v2-" in page


# the steps of REVEALED before UI-69, and the resets
BEFORE_RESET = ["period_totals", "cashflow", "sankey", "sankey-2x2", "tabs-ui49"]
RESETS = ["all-charts-ui68", "macro-micro-ui84"]
DETAILS = {"to_fix", "month_totals", "income_trend", "income_pie", "next_days", "budget_top", "debt_payoff", "goals_eta"}


def test_panoramica_shows_every_chart_band_by_band(client, db):
    """UI-84: every chart in «Panoramica», band by band from the macro to the micro, in rows of 2/3 + 1/3; hidden the
    rows of details and two blocks that repeat figures of the page; each band links to its tab («Apri la scheda»)."""
    import re
    assert dashboard_prefs.DEFAULT_HIDDEN == DETAILS
    assert list(dashboard_prefs.BANDS) == ["now", "wealth", "investments", "time", "month", "future"]
    assert dashboard_prefs.BAND_OF["health"] == "wealth" and dashboard_prefs.BANDS["now"][1] == ("period_totals", "to_fix")
    assert dashboard_prefs.BANDS["month"][1][:4] == ("pace", "bridge", "sankey", "money_map")
    assert "year_total" not in dashboard_prefs.WIDGETS  # «Totale del periodo» is gone: it repeated «Entrate e uscite»
    widths = {w["id"]: (w["span"], w["height"]) for w in dashboard_prefs.default_layout()}
    assert widths["sankey"] == widths["pace"] == widths["net_worth"] == (2, 0)
    assert widths["bridge"] == widths["money_map"] == widths["net_worth_bridge"] == (1, 0)
    # every band but the head closes its rows: 2/3 + 1/3 (the month's totals, hidden, are a whole row)
    for band, (_title, members, _open) in dashboard_prefs.BANDS.items():
        if band != "now":
            assert sum(dashboard_prefs.WIDGETS[k][1] for k in members) % 3 == 0, band
    page = client.get("/dashboard").get_data(as_text=True)
    blocks = re.findall(r'<section class="fc-widget" data-widget="(\w+)"[^>]*?( hidden)?>', page)
    assert [b for b, _hidden in blocks] == [key for _title, members, _open in dashboard_prefs.BANDS.values() for key in members]
    assert {b for b, hidden in blocks if hidden} == DETAILS
    assert page.index('data-band="wealth"') < page.index('data-band="investments"') < page.index('data-band="time"')
    assert page.index('data-band="time"') < page.index('data-widget="pace"') < page.index('data-band="future"')
    assert page.count("Apri la scheda") == 5 and "Tutti i grafici" not in page and "Come sto" not in page
    for view in ("wealth", "investments", "time", "month", "future"):
        assert f"/dashboard?view={view}" in page
    time = client.get("/dashboard?view=time").get_data(as_text=True)
    assert 'data-widget="cashflow"' in time and 'data-widget="savings_trend"' in time
    assert 'data-widget="net_worth"' not in time  # one band, one tab: the net worth is in Net worth
    future = client.get("/dashboard?view=future").get_data(as_text=True)
    assert 'data-widget="future_net_worth"' in future and "Apri la scheda" not in future
    # UI-78: a real block; an empty archive has no saving yet, and the sketch says so (UI-19: the data miss)
    assert "Servono almeno 3 mesi completi di movimenti: poi la proiezione" in future and "Da costruire" not in future


def test_reveal_with_nothing_saved(db):
    assert dashboard_prefs.reveal() == BEFORE_RESET + RESETS
    assert dashboard_prefs.layout() == dashboard_prefs.default_layout() and dashboard_prefs.previous_layout() is None
    assert dashboard_prefs.reveal() == []


def test_an_arrangement_saved_before_goes_to_the_new_default_once(client, db):
    """UI-69: once, the arrangement saved before is put back to the default and kept apart; the cards on top, the
    views and the switches of Impostazioni → Dashboard stay (but the Sankey's, on again as before)."""
    saved = [dict(w, span=1, height=1, visible=w["id"] == "cashflow") for w in dashboard_prefs.default_layout()]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, BEFORE_RESET)
    kpis = [{"id": "liquidity", "span": 2, "visible": True}]
    settings_store.set_json(dashboard_prefs.KPI_SETTING, kpis)
    month = [{"id": "pace", "span": 3, "height": 0, "visible": False}]
    settings_store.set_json(dashboard_prefs.VIEW_SETTING % "month", month)
    settings_store.set_json("ui.settings", {"dashboard_sankey": False, "dashboard_future": False})
    assert dashboard_prefs.reveal() == RESETS
    assert dashboard_prefs.layout() == dashboard_prefs.default_layout()
    # one copy, under the latest reset (UI-84)
    assert settings_store.get_json(dashboard_prefs.BEFORE_SETTINGS["macro-micro-ui84"], None, expect=list) == saved
    assert settings_store.get_json(dashboard_prefs.BEFORE_SETTINGS["all-charts-ui68"], None, expect=list) is None
    assert settings_store.get_json(dashboard_prefs.KPI_SETTING, None, expect=list) == kpis
    assert settings_store.get_json(dashboard_prefs.VIEW_SETTING % "month", None, expect=list) == month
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
    assert (layout["sankey"]["span"], layout["sankey"]["height"]) == (2, 0)  # not the 2×2 of «sankey-2x2»
    assert set(settings_store.get_json(dashboard_prefs.REVEALED_SETTING, [], expect=list)) == set(dashboard_prefs.REVEALED)


def test_the_reset_is_said_once_and_the_arrangement_before_can_come_back(client, db):
    saved = [dict(w, span=1, visible=w["id"] in ("cashflow", "sankey")) for w in dashboard_prefs.default_layout()]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, BEFORE_RESET)
    # saved on the page in bands, as a real arrangement is: without it upgrade() drops it before reveal() runs
    settings_store.set(dashboard_prefs.VERSION_SETTING, str(dashboard_prefs.LAYOUT_VERSION))
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'id="layout-notice"' in page and "Ripristina la disposizione di prima" in page
    assert 'action="/dashboard/layout/restore"' in page
    assert 'id="layout-notice"' not in client.get("/dashboard").get_data(as_text=True)  # once
    response = client.post("/dashboard/layout/restore")
    assert response.status_code == 302 and response.headers["Location"].endswith("/dashboard")
    assert dashboard_prefs.layout() == dashboard_prefs.normalize_layout(saved)
    assert dashboard_prefs.previous_layout() is None
    page = client.get("/dashboard").get_data(as_text=True)
    assert "Disposizione di prima ripristinata." in page and 'id="layout-notice"' not in page
    assert dashboard_prefs.layout() == dashboard_prefs.normalize_layout(saved)  # not reset again
    client.post("/dashboard/layout/restore")  # nothing left to put back
    assert "una disposizione di prima da ripristinare." in client.get("/dashboard").get_data(as_text=True)
    assert client.post("/dashboard/layout/restore", headers={"Origin": "http://elsewhere.example"}).status_code == 403


def test_the_flow_of_money_is_in_questo_mese_and_its_switch_is_on_again(client, db):
    assert dashboard_prefs.BAND_OF["sankey"] == "month" and "sankey" not in dashboard_prefs.DEFAULT_HIDDEN
    saved = [dict(item, visible=item["id"] != "sankey") for item in dashboard_prefs.default_layout()]
    settings_store.set_json(dashboard_prefs.LAYOUT_SETTING, saved)
    settings_store.set_json("ui.settings", {"dashboard_sankey": False})
    settings_store.set_json(dashboard_prefs.REVEALED_SETTING, ["cashflow", "period_totals"])
    assert dashboard_prefs.reveal() == ["sankey", "sankey-2x2", "tabs-ui49"] + RESETS
    block = next(w for w in dashboard_prefs.layout() if w["id"] == "sankey")
    assert block["visible"] and (block["span"], block["height"]) == (2, 0)
    assert settings_store.get_json("ui.settings", expect=dict)["dashboard_sankey"] is True
    assert dashboard_prefs.reveal() == []


def test_an_arrangement_saved_now_needs_no_step(db):
    dashboard_prefs.save_layout([{"id": "sankey", "span": 2, "height": 2}])
    assert dashboard_prefs.reveal() == []
    assert next(w for w in dashboard_prefs.layout() if w["id"] == "sankey")["height"] == 2


def test_the_flow_of_money_covers_the_current_month(client, db):
    today = date.today()
    page = client.get(f"/dashboard?year={today.year}").get_data(as_text=True)
    assert "Flusso del denaro — " in page
    # drawn for the month under way (its «i» says so), or an empty month: the grey sketch (UI-19, UI-70)
    drawn = f'data-start="{today.replace(day=1).isoformat()}"' in page and "Sempre il mese in corso, aggiornato a oggi" in page
    assert drawn or "Il flusso si disegna appena il mese ha entrate o uscite." in page


def test_questo_mese_does_not_follow_a_single_month_chosen(client, db):
    """UI-83: the band «Questo mese» is always today's month, whatever the period bar says."""
    today = date.today()
    db.session.add_all([
        make_tx(date=date(2024, 3, 1), description="Stipendio", amount=1000, type="income", category="Stipendio"),
        make_tx(date=date(2024, 3, 10), description="Spesa marzo", amount=50, category="Casa"),
        make_tx(date=today.replace(day=1), description="Stipendio", amount=2000, type="income", category="Stipendio"),
        make_tx(date=today.replace(day=1), description="Spesa oggi", amount=70, category="Svago"),
    ])
    db.session.commit()
    page = client.get("/dashboard?year=2024&part=M03").get_data(as_text=True)
    assert f'data-start="{today.replace(day=1).isoformat()}"' in page and 'data-start="2024-03-01"' not in page
    money_map = page.split('data-widget="money_map"', 1)[1].split("</section>", 1)[0]
    assert "Svago" in money_map and "Casa" not in money_map
    assert f"type=expense&amp;start={today.replace(day=1).isoformat()}" in money_map
    assert 'data-band="month"' in page and "Questo mese · " in page
    month = client.get("/dashboard?view=month").get_data(as_text=True)
    assert 'class="period-range"' not in month  # no period bar on a tab that does not follow it


def test_conti_e_carte_opens_on_the_accounts_without_an_overview(client, db):
    page = client.get("/accounts/").get_data(as_text=True)
    assert "I saldi per tipo di conto" not in page and "bi-grid-1x2" not in page
    assert client.get("/accounts/?tab=overview").status_code == 200  # an old link lands on the accounts
    # UI-48: the second tab of Transazioni, with its own tabs below; no longer in the side menu
    tabs = page.split('aria-label="Transazioni"')[1]
    assert tabs.index("/transactions/") < tabs.index("/accounts/") and "Sezioni di conti e carte" in page
    assert 'href="/accounts/"' not in page.split('class="sidebar-nav"')[1].split("</nav>")[0]
    assert 'aria-label="Transazioni"' in client.get("/banking/").get_data(as_text=True)


def test_the_debt_and_investment_blocks_show_their_rates(client, db):
    from datetime import date as day

    from app.models.wealth import Debt, Holding
    db.session.add(Holding(name="ETF", isin="IE00BK5BQT80", asset_class="ETF", quantity=10, avg_price=100,
                           opening_quantity=10, opening_price=100))
    db.session.add(Debt(name="Mutuo", type="Mutuo", principal=100000, annual_rate=3, term_months=240,
                        start_date=day(2024, 1, 1)))
    db.session.commit()
    saved = [dict(w, visible=True) if w["id"] in ("debt_summary", "investments") else w
             for w in dashboard_prefs.default_layout()]
    dashboard_prefs.save_layout(saved)  # arranged on the current page: no upgrade over it
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'data-widget="debt_summary"' in page and "TAN medio" in page


def test_the_budget_history_tab(client, db):
    page = client.get("/lifestyle/budget?month=2026-06&tab=history")
    assert page.status_code == 200
