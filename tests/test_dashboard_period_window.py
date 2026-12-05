"""UI-83 (4 Dec 2026): the period of the dashboard. A new session starts on the year under way; the blocks over time
(Net worth, Trend) read a month, a quarter or a half as its year up to its end; «Questo mese» is today's month; the
cards on top are today's; «Calo dal massimo» is always the last 36 months."""
from datetime import date

from flask import session

from app.routes.dashboard import _this_month
from app.services import shared_period
from app.services.shared_period import LAST_12, Period
from tests.conftest import make_tx

TODAY = date(2026, 12, 4)


def test_the_time_window_is_the_year_up_to_the_part_chosen(app):
    window = shared_period.time_window
    assert window(Period(2026, 2026, "M11"), TODAY) == (date(2026, 1, 1), date(2026, 12, 1))
    assert window(Period(2026, 2026, "Q2"), TODAY) == (date(2026, 1, 1), date(2026, 7, 1))
    assert window(Period(2026, 2026, "H1"), TODAY) == (date(2026, 1, 1), date(2026, 7, 1))
    assert window(Period(2026, 2026, "M01"), TODAY) == (date(2026, 1, 1), date(2026, 2, 1))
    # a year, a range of years and the last twelve months are their own dates
    assert window(Period(2025, 2025), TODAY) == Period(2025, 2025).bounds(TODAY)
    assert window(Period(2024, 2026), TODAY) == Period(2024, 2026).bounds(TODAY)
    assert window(Period(2026, 2026, LAST_12), TODAY) == (date(2025, 12, 1), date(2026, 12, 1))
    with app.test_request_context():
        label = shared_period.window_label
        assert label(Period(2026, 2026, "M11"), TODAY) == "Gen–Nov 2026"
        assert label(Period(2026, 2026, "M01"), TODAY) == "Gen 2026"
        assert label(Period(2026, 2026, "H2"), TODAY) == "2026"  # up to December: the year
        assert label(Period(2026, 2026, "Q3"), TODAY) == "Gen–Set 2026"
        assert label(Period(2025, 2025), TODAY) == "2025"


def test_this_month_is_always_today_s():
    assert _this_month(TODAY) == (date(2026, 12, 1), date(2027, 1, 1))
    assert _this_month(date(2026, 2, 28)) == (date(2026, 2, 1), date(2026, 3, 1))


def test_a_new_session_starts_on_the_year_under_way(app, db):
    year = date.today().year
    shared_period.save(Period(2024, 2024, "M03"))
    with app.test_request_context("/dashboard"):
        assert shared_period.current() == shared_period.default()  # the first page of the session
        assert session.get(shared_period.FRESH_KEY) is True
        shared_period.save(Period(2025, 2025, "Q2"))
        assert shared_period.current() == Period(2025, 2025, "Q2")  # inside the session the choice holds
    assert shared_period.default().year == year


def test_signing_in_again_starts_on_the_year_under_way(client, db):
    year = date.today().year
    client.get("/dashboard?year=2024&year_to=2024&part=M03")
    assert shared_period.saved() == Period(2024, 2024, "M03")
    with client.session_transaction() as sess:  # a new session: the flag is gone (as after a sign-in)
        sess.pop(shared_period.FRESH_KEY, None)
    client.get("/dashboard")
    assert shared_period.saved() == shared_period.default()
    assert shared_period.saved().year == year


def test_net_worth_and_trend_show_the_year_up_to_the_month_chosen(client, db):
    today = date.today()
    year = today.year
    db.session.add_all([
        make_tx(date=date(year, 1, 5), description="Stipendio", amount=1500, type="income", category="Stipendio"),
        make_tx(date=date(year, 1, 9), description="Spesa", amount=80, category="Casa"),
    ])
    db.session.commit()
    page = client.get(f"/dashboard?year={year}&year_to={year}&part=M02").get_data(as_text=True)
    assert f"Andamento del patrimonio — Gen–Feb {year}" in page and f"Flusso cumulato — Gen–Feb {year}" in page
    assert f"Flusso del denaro — Gen–Feb {year}" in page  # UI-87: the year's flow in «Panoramica»
    # «Entrate e uscite» keeps the period itself
    assert f"Entrate e uscite — Feb {year}" in page
    time = client.get(f"/dashboard?view=time&year={year}&year_to={year}&part=M02").get_data(as_text=True)
    assert f"Flusso di cassa e risparmio — Gen–Feb {year}" in time
    investments = client.get(f"/dashboard?view=investments&year={year}&part=M02").get_data(as_text=True)
    assert "Calo dal massimo — ultimi 36 mesi" in investments
