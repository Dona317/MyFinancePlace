"""The dashboard's top bar (UI-56, 28 Nov 2026): the shared period and «Confronta»; the three presets are gone."""
from datetime import date

from app.services import dashboard_prefs


def _bar(html: str) -> str:
    return html.split('class="topbar', 1)[1].split("</header>", 1)[0]


def test_the_bar_has_the_period_and_confronta_and_no_presets(client, db):
    year = date.today().year
    bar = _bar(client.get(f"/dashboard?year={year - 1}&year_to={year - 1}&part=Q2").get_data(as_text=True))
    assert 'class="dash-period-box"' in bar and f'<option value="{year - 1}" selected' in bar
    assert '<option value="Q2" selected' in bar and "Confronta" in bar
    assert "data-preset" not in bar and "preset-save" not in bar and "Preset 1" not in bar
    # the addresses of the presets are gone
    for action in ("use", "save", "rename"):
        assert client.post(f"/dashboard/presets/1/{action}", json={}).status_code == 404
    assert not hasattr(dashboard_prefs, "presets")


def test_confronta_shows_the_period_before_under_the_cards_and_is_kept(client, db):
    before = 'title="Il periodo della stessa durata appena prima"'  # the line under income, expenses and savings rate
    on = client.get("/dashboard?compare=1").get_data(as_text=True)
    assert 'class="preset-btn is-active" aria-pressed="true"' in _bar(on) and before in on
    # kept for the next visit, until switched off
    assert before in client.get("/dashboard").get_data(as_text=True)
    off = client.get("/dashboard?compare=0").get_data(as_text=True)
    assert 'aria-pressed="false"' in _bar(off) and before not in off
