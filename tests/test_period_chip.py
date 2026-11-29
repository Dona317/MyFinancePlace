"""UI-67 (28 Nov 2026): the period chip «‹ │ ▦ 2026 ▾ │ ›» — the steps of a period, the quick choices of its panel,
the links of ‹ › kept on the page, the grey «in corso» tag, «Torna a…», and the single-choice pages (a series in time
gets the chip, a horizon from today the segmented scale, one option stays written out)."""
import re
from datetime import date

from app.services import shared_period
from app.services.shared_period import LAST_12, Period

TODAY = date(2026, 11, 28)


def _row(html: str) -> str:
    return html.split('<div class="period-row', 1)[1].split("<!-- /period-row -->", 1)[0]


def test_a_period_knows_its_unit_and_steps_by_it():
    assert [Period(2026, 2026, p).unit for p in ("M11", "Q4", "H2", "year", LAST_12)] == ["month", "quarter", "half", "year", "last12"]
    assert Period(2024, 2026).unit == "years"
    assert Period(2026, 2026, "M12").shift(1) == Period(2027, 2027, "M01")  # December › January of the next year
    assert Period(2026, 2026, "M01").shift(-1) == Period(2025, 2025, "M12")
    assert Period(2026, 2026, "Q4").shift(1) == Period(2027, 2027, "Q1")
    assert Period(2026, 2026, "Q1").shift(-5) == Period(2024, 2024, "Q4")
    assert Period(2026, 2026, "H2").shift(1) == Period(2027, 2027, "H1")
    assert Period(2026, 2026).shift(-1) == Period(2025, 2025)
    assert Period(2024, 2026).shift(1) == Period(2025, 2027)  # a range of years shifts whole
    assert Period(2026, 2026, LAST_12).shift(1) is None  # always up to today
    assert Period(2026, 2026, "M11").contains(TODAY) and not Period(2026, 2026, "M10").contains(TODAY)
    assert Period(2026, 2026, LAST_12).contains(TODAY)


def test_the_chip_names_are_the_short_ones(app):
    assert Period(2026, 2026, "Q4").title() == "4Q26" and Period(2026, 2026, "H2").title() == "2H26"
    assert Period(2024, 2026).title() == "2024–2026" and Period(2024, 2026).title(short=True) == "2024–26"
    assert Period(2026, 2026, "M11").title(short=True) == "Nov 2026"
    with app.test_request_context():
        assert Period(2026, 2026, "M11").title() == "Novembre 2026"
    assert Period(2026, 2026, "M11").range_parts(TODAY) == ("1–30 nov 2026", True)
    assert Period(2025, 2025).range_parts(TODAY) == ("1 gen – 31 dic 2025", False)
    assert shared_period.split_running("") == ("", False)


def test_the_quick_choices_neighbors_and_home():
    labels = [label for label, _ in shared_period.quick_choices(TODAY)]
    assert labels == ["Questo mese", "Mese scorso", "Quest'anno", "Anno scorso", "Ultimi 12 mesi"]
    assert [p for _, p in shared_period.quick_choices(date(2026, 1, 10))][:2] == [Period(2026, 2026, "M01"), Period(2025, 2025, "M12")]
    offered = shared_period.years([2023, 2024, 2025], TODAY)  # 2027 down to 2020
    assert shared_period.neighbors(Period(2027, 2027), offered) == (Period(2026, 2026), None)  # no year after the next one
    assert shared_period.neighbors(Period(2020, 2020, "M01"), offered) == (None, Period(2020, 2020, "M02"))
    assert shared_period.neighbors(Period(2026, 2026, LAST_12), offered) == (None, None)
    assert shared_period.neighbors(Period(2026, 2026), []) == (None, None)
    assert shared_period.home(Period(2026, 2026, "M11"), TODAY) is None
    assert shared_period.home(Period(2025, 2025, "M03"), TODAY) == Period(2026, 2026, "M11")
    assert shared_period.home(Period(2025, 2025, "Q1"), TODAY) == Period(2026, 2026, "Q4")
    assert shared_period.home(Period(2025, 2025, "H1"), TODAY) == Period(2026, 2026, "H2")
    assert shared_period.home(Period(2023, 2024), TODAY) == Period(2025, 2026)
    assert shared_period.home(Period(2024, 2024), TODAY) == Period(2026, 2026)


def test_the_links_keep_the_page_parameters(app):
    assert shared_period.page_url() == "/"
    with app.test_request_context("/transactions/?q=x"):
        assert shared_period.page_url({"q": "x", "year": "2020", "page": ""}, year=2026) == "/transactions/?q=x&year=2026"
        nav = shared_period.nav(Period(2026, 2026, "M11"), [2025, 2026, 2027], {"q": "x"}, TODAY)
        assert nav["before"]["url"] == "/transactions/?q=x&year=2026&year_to=2026&part=M10"
        assert nav["after"]["url"] == "/transactions/?q=x&year=2026&year_to=2026&part=M12"
        assert [on for _, _, on in nav["quick"]] == [True, False, False, False, False]
        assert nav["base"] == "/transactions/?q=x" and nav["year"] == 2026 and nav["home"] is None
        november = nav["rows"][3]["months"][1]
        assert november["current"] and november["today"] and nav["rows"][3]["head"]["holds"] and nav["rows"][3]["months"][2]["future"]
        assert nav["halves"][1]["holds"] and nav["halves"][2]["holds"] and not nav["halves"][0]["holds"]
        past = shared_period.nav(Period(2024, 2025), [2025, 2026], {}, TODAY)
        assert past["year"] == 2025 and past["home"]["text"] == "Torna al 2025–2026" and (past["from"], past["to"]) == (2024, 2025)
        rolling = shared_period.nav(Period(2026, 2026, LAST_12), [2025, 2026], {}, TODAY)
        assert rolling["before"] is None and rolling["after"] is None and (rolling["from"], rolling["to"]) == (2025, 2026)
        assert rolling["chosen_year"] == "" and rolling["year"] == 2026


def test_the_chip_on_a_shared_page(client, db):
    year = date.today().year
    row = _row(client.get(f"/transactions/?year={year - 1}&year_to={year - 1}&part=M03&q=x").get_data(as_text=True))
    assert f'href="/transactions/?q=x&amp;year={year - 1}&amp;year_to={year - 1}&amp;part=M02" rel="prev"' in row
    assert 'class="period-step is-off"' not in row and 'class="period-shared"' in row and "∞" in row
    assert 'class="period-today"' in row and "Torna a " in row  # a month that does not hold today
    month = shared_period.month_labels()[date.today().month - 1].lower()
    assert re.search(rf"Torna a {month}\w* {year}</a>", row)  # the month in lower case, mid-sentence
    assert 'class="period-tag"' not in row and "<select" not in row
    assert re.search(r'class="pill-switch" href="[^"]*part=last12">Ultimi 12 mesi</a>', row)
    rolling = _row(client.get(f"/transactions/?year={year}&part=last12").get_data(as_text=True))
    assert rolling.count('class="period-step is-off"') == 2 and "Gli ultimi 12 mesi arrivano sempre a oggi" in rolling
    # a switched-off arrow keeps a name for a screen reader, with why
    assert 'role="link" aria-label="Periodo precedente: Gli ultimi 12 mesi arrivano sempre a oggi"' in rolling
    assert 'class="period-tag">in corso</span>' in rolling and 'class="period-today"' not in rolling


def test_the_single_choice_pages(client, db):
    # a series in time: the chip, ‹ › to the option next to it, the panel listing them
    budget = _row(client.get("/lifestyle/budget").get_data(as_text=True))
    assert 'class="period-chip"' in budget and 'rel="prev"' in budget and 'class="period-pop is-list"' in budget
    assert 'class="period-cell is-current"' in budget and "Vale anche per Dashboard" in budget
    assert 'href="/lifestyle/budget?month=' in budget
    # the years of Fisco (newest first): › to the year after, ‹ off on the oldest, the page's own parameters kept
    year = date.today().year
    years = _row(client.get(f"/tax/duties?year={year - 1}&x=1").get_data(as_text=True))
    assert 'class="period-chip"' in years and f'href="/tax/duties?x=1&amp;year={year}" rel="next"' in years
    assert 'class="period-step is-off" aria-disabled="true" title="Niente prima"' in years  # the oldest year offered
    # a horizon from today: the segmented scale, one click
    subscriptions = _row(client.get("/subscriptions/").get_data(as_text=True))
    assert 'class="period-scale-lead" aria-hidden="true">Prossimi</span>' in subscriptions and 'role="radiogroup"' in subscriptions
    assert 'href="/subscriptions/?kind=' in subscriptions and "period-chip" not in subscriptions
