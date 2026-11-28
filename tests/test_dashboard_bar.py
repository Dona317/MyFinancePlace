"""The dashboard's head (UI-56, UI-57…63, 28 Nov 2026): the top bar holds no control; the views are the tabs with
Modifica and Gestisci on their right; the shared period and «Confronta» sit in the period row under them, only in the
views whose blocks follow the period. The three presets are gone."""
from datetime import date

from app.services import dashboard_prefs


def _header(html: str) -> str:
    return html.split("<header", 1)[1].split("</header>", 1)[0]


def _head(html: str) -> str:
    return html.split('<div class="page-head', 1)[1].split("<!-- /page-head -->", 1)[0]


def _period(html: str) -> str:
    return html.split('<div class="period-row', 1)[1].split("<!-- /period-row -->", 1)[0] if 'class="period-row' in html else ""


def test_the_top_bar_is_empty_and_the_period_is_under_the_tabs(client, db):
    year = date.today().year
    html = client.get(f"/dashboard?year={year - 1}&year_to={year - 1}&part=Q2").get_data(as_text=True)
    header = _header(html)
    assert "<form" not in header and "<select" not in header and "Modifica" not in header
    head, period = _head(html), _period(html)
    assert 'class="report-tabs' in head and 'id="layout-edit"' in head and 'id="layout-manage"' in head
    assert 'class="dash-period-box"' in period and f'<option value="{year - 1}" selected' in period
    assert '<option value="Q2" selected' in period and "Confronta" in period and 'class="period-range"' in period
    assert html.index('<div class="page-head') < html.index('<div class="period-row') < html.index('id="kpi-grid"')
    assert "data-preset" not in html and "preset-save" not in html and "topbar-menu-btn" not in html
    for action in ("use", "save", "rename"):
        assert client.post(f"/dashboard/presets/1/{action}", json={}).status_code == 404
    assert not hasattr(dashboard_prefs, "presets")


def test_the_period_row_only_in_the_views_that_follow_the_period(client, db):
    for view in ("month", "time", "wealth"):
        period = _period(client.get(f"/dashboard?view={view}").get_data(as_text=True))
        # the period box keeps the view, «Confronta» only in Panoramica
        assert f'name="view" value="{view}"' in period and "Confronta" not in period, view
    for view in ("future", "investments"):
        html = client.get(f"/dashboard?view={view}").get_data(as_text=True)
        assert 'class="period-row' not in html and 'id="layout-edit"' in _head(html), view


def test_confronta_shows_the_period_before_under_the_cards_and_is_kept(client, db):
    before = 'title="Il periodo della stessa durata appena prima"'  # the line under income, expenses and savings rate
    on = client.get("/dashboard?compare=1").get_data(as_text=True)
    assert 'class="pill-switch is-active" aria-pressed="true"' in _period(on) and before in on
    # kept for the next visit, until switched off
    assert before in client.get("/dashboard").get_data(as_text=True)
    off = client.get("/dashboard?compare=0").get_data(as_text=True)
    assert 'aria-pressed="false"' in _period(off) and before not in off
