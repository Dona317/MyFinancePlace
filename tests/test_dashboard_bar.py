"""The dashboard's head (UI-56, UI-57…63, 28 Nov 2026): the top bar holds no control; the views are the tabs with
Modifica and Gestisci on their right; the shared period sits in the period row under them, only in the views whose
blocks follow the period; «Confronta» is in the card «Entrate e uscite», the only one it changes (UI-81). The three
presets are gone."""
from datetime import date

from app.routes.dashboard import _before_label
from app.services import dashboard_prefs, reports
from app.services.shared_period import LAST_12, Period


def _header(html: str) -> str:
    return html.split("<header", 1)[1].split("</header>", 1)[0]


def _head(html: str) -> str:
    return html.split('<div class="page-head', 1)[1].split("<!-- /page-head -->", 1)[0]


def _totals_head(html: str) -> str:
    return html.split('<div class="card" id="period-totals">', 1)[1].split('<div class="card-body">', 1)[0]


def _period(html: str) -> str:
    return html.split('<div class="period-row', 1)[1].split("<!-- /period-row -->", 1)[0] if 'class="period-row' in html else ""


def test_the_top_bar_is_empty_and_the_period_is_under_the_tabs(client, db):
    year = date.today().year
    html = client.get(f"/dashboard?year={year - 1}&year_to={year - 1}&part=Q2").get_data(as_text=True)
    header = _header(html)
    assert "<form" not in header and "<select" not in header and "Modifica" not in header
    head, period = _head(html), _period(html)
    assert 'class="report-tabs' in head and 'id="layout-edit"' in head and 'id="layout-manage"' in head
    # UI-67: the period chip — ‹ and › to the quarters next to it, the panel with the quarter chosen
    assert 'class="period-chip"' in period and "<select" not in period and f"2Q{(year - 1) % 100:02d}" in period
    assert f'href="/dashboard?year={year - 1}&amp;year_to={year - 1}&amp;part=Q1" rel="prev"' in period
    assert f'href="/dashboard?year={year - 1}&amp;year_to={year - 1}&amp;part=Q3" rel="next"' in period
    assert 'data-part="Q2" title=' in period and 'class="period-cell period-cell-head is-current"' in period
    assert "Confronta" not in period and 'class="period-range"' in period
    assert html.index('<div class="page-head') < html.index('<div class="period-row') < html.index('id="kpi-grid"')
    assert "data-preset" not in html and "preset-save" not in html and "topbar-menu-btn" not in html
    for action in ("use", "save", "rename"):
        assert client.post(f"/dashboard/presets/1/{action}", json={}).status_code == 404
    assert not hasattr(dashboard_prefs, "presets")


def test_the_period_row_only_in_the_views_that_follow_the_period(client, db):
    for view in ("time", "wealth"):
        period = _period(client.get(f"/dashboard?view={view}").get_data(as_text=True))
        # the period chip keeps the view in its links; «Confronta» is not in the period row (UI-81)
        assert f'href="/dashboard?view={view}&amp;year=' in period and f'name="view" value="{view}"' in period, view
        assert "Confronta" not in period, view
    for view in ("month", "future", "investments"):  # UI-83: «Questo mese» is always today's month
        html = client.get(f"/dashboard?view={view}").get_data(as_text=True)
        assert 'class="period-row' not in html and 'id="layout-edit"' in _head(html), view


def test_confronta_shows_the_period_before_under_the_cards_and_is_kept(client, db):
    year = date.today().year
    client.get(f"/dashboard?year={year}&year_to={year}&part=year")
    before = f'title="{year - 1}: il periodo della stessa durata appena prima"'  # under income, expenses, savings rate
    on = client.get("/dashboard?compare=1").get_data(as_text=True)
    # UI-81: the switch is in the card it changes, named after the period it brings, and its link comes back there
    head = _totals_head(on)
    assert 'class="pill-switch is-active" aria-pressed="true"' in head and f"Confronta con {year - 1}" in head
    assert 'href="/dashboard?compare=0#period-totals"' in head and before in on and "Confronta" not in _period(on)
    # kept for the next visit, until switched off
    assert before in client.get("/dashboard").get_data(as_text=True)
    off = client.get("/dashboard?compare=0").get_data(as_text=True)
    assert 'aria-pressed="false"' in _totals_head(off) and before not in off
    assert 'href="/dashboard?compare=1#period-totals"' in _totals_head(off)


def test_the_period_compared_is_named_as_the_period_bar_names_it(app):
    today = date(2026, 12, 3)
    with app.test_request_context():
        for period, name in ((Period(2026, 2026), "2025"), (Period(2026, 2026, "M01"), "Dic 2025"),
                             (Period(2026, 2026, "H1"), "2H25"), (Period(2026, 2026, "Q1"), "4Q25 (Ott–Dic)"),
                             (Period(2024, 2026), "2021–2023"), (Period(2026, 2026, LAST_12), "Dic 2024 – Nov 2025")):
            start, end = reports.previous_range(*period.bounds(today))
            assert _before_label(period, start, end) == name, period
