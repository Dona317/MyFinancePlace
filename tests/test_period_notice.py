"""T09 (16 Nov 2026): the horizon of Previsioni is chosen in the period box of the page bar and remembered; a period
brought by a link from another page says that it changed."""
from app.services import forecast, shared_period


def test_the_horizon_of_previsioni_is_in_the_period_box(app, client, db):
    page = client.get("/forecast/").get_data(as_text=True)
    row = page.split('<div class="period-row', 1)[1].split("<!-- /period-row -->", 1)[0]
    # UI-67: a scale of segments, the one on lit; each a link that the page remembers
    assert 'class="period-scale"' in row and 'title="Prossimi 12 mesi">12 mesi</a>' in row
    assert 'class="period-seg is-active" role="radio" aria-checked="true"' in row and "horizon=6" in row
    response = client.get("/forecast/?remember=1&horizon=6")  # what the box sends
    assert response.status_code == 302 and "remember" not in response.headers["Location"]
    with app.test_request_context():
        assert forecast.preferences()["horizon"] == 6
    client.get("/forecast/?horizon=24")  # a link with a horizon: shown, not kept
    with app.test_request_context():
        assert forecast.preferences()["horizon"] == 6
    client.post("/forecast/preferences", data={"method": "trend"})  # the settings below keep the horizon of the box
    with app.test_request_context():
        assert forecast.preferences() == {"method": "trend", "recurring": "media", "window": 6, "horizon": 6}


def test_a_period_brought_by_a_link_says_that_it_changed(app, client, db):
    page = client.get("/transactions/?year=2025&part=M03", headers={"Referer": "http://localhost/dashboard"})
    html = page.get_data(as_text=True)
    # UI-61: the «changed» state of the period row, not a message that pushes the tabs down
    row = html.split('<div class="period-row', 1)[1].split("<!-- /period-row -->", 1)[0]
    assert "is-changed" in row and 'class="period-changed"' in row and "Periodo: Mar 2025" in row and "alert-info" not in html
    with app.test_request_context():
        assert shared_period.saved().part == "M03"
    again = client.get("/transactions/?year=2025&part=M03", headers={"Referer": "http://localhost/dashboard"})
    assert "Periodo: Mar 2025" not in again.get_data(as_text=True)  # already the shared period: nothing changed
    box = client.get("/transactions/?year=2025&part=M04", headers={"Referer": "http://localhost/transactions/?q=x"})
    assert 'class="period-changed"' not in box.get_data(as_text=True)  # chosen in the chip of the page itself: no notice
    month = client.get("/transactions/?month=2025-06", headers={"Referer": "http://localhost/reports/"})
    assert "Periodo: Giu 2025" in month.get_data(as_text=True)  # a month clicked on a chart of another page
