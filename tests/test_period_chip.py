"""UI-67 (28 Nov 2026): the period chip «‹ │ ▦ 2026 ▾ │ ›» — the steps of a period, the quick choices of its panel,
the links of ‹ › kept on the page, the grey «in corso» tag, «Torna a…», and the single-choice pages (a series in time
gets the chip, a horizon from today the segmented scale, one option stays written out)."""
import calendar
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
    assert Period(2026, 2026, LAST_12).shift(1) is None  # always the twelve months before this one
    assert Period(2026, 2026, "M11").contains(TODAY) and not Period(2026, 2026, "M10").contains(TODAY)
    # the twelve closed months (Nov 2025 – Oct 2026 on 28 Nov): never the calendar year, today outside
    assert Period(2026, 2026, LAST_12).bounds(TODAY) == (date(2025, 11, 1), date(2026, 11, 1))
    assert not Period(2026, 2026, LAST_12).contains(TODAY)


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
    assert rolling.count('class="period-step is-off"') == 2 and "Gli ultimi 12 mesi finiscono sempre con il mese scorso" in rolling
    # a switched-off arrow keeps a name for a screen reader, with why
    assert 'role="link" aria-label="Periodo precedente: Gli ultimi 12 mesi finiscono sempre con il mese scorso"' in rolling
    assert 'class="period-tag">in corso</span>' not in rolling and 'class="period-today"' not in rolling  # closed months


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


# ── The parts left for later, done on 29 Nov 2026: the phone's sheet, «giorno 28 di 30», the keyboard, the quick
# dates of Stato patrimoniale, the steppers of «Più anni», the prefetch of ‹ › ─────────────────────────────────────

def test_how_far_the_current_month_has_gone(app):
    with app.test_request_context():
        assert shared_period.month_day_text(date(2026, 11, 1), TODAY) == "giorno 28 di 30"
        assert shared_period.month_day_text("2026-11", TODAY) == "giorno 28 di 30"
        assert shared_period.month_day_text("2026-02", date(2026, 2, 3)) == "giorno 3 di 28"
        assert shared_period.month_day_text(date(2026, 10, 1), TODAY) == ""  # not the current month: nothing
        assert shared_period.month_day_text(date(2025, 11, 1), TODAY) == ""
        assert shared_period.month_day_text("boh", TODAY) == ""


def test_the_budget_says_the_day_of_the_month(client, db):
    today = date.today()
    row = _row(client.get(f"/lifestyle/budget?month={today:%Y-%m}").get_data(as_text=True))
    days = calendar.monthrange(today.year, today.month)[1]
    assert f'<span class="period-day"> · giorno {today.day} di {days}</span></span> <span class="period-tag">in corso</span>' in row
    past = _row(client.get(f"/lifestyle/budget?month={today.year - 1}-{today.month:02d}").get_data(as_text=True))
    assert 'class="period-day"' not in past and "giorno " not in past


def test_the_chip_steps_a_year_with_page_up_and_down(app):
    with app.test_request_context("/dashboard"):
        nav = shared_period.nav(Period(2026, 2026, "Q2"), [2025, 2026, 2027], {}, TODAY)
        assert nav["year_before"] == "/dashboard?year=2025&year_to=2025&part=Q2"
        assert nav["year_after"] == "/dashboard?year=2027&year_to=2027&part=Q2"
        alone = shared_period.nav(Period(2026, 2026, "M03"), [2026], {}, TODAY)
        assert alone["year_before"] == "" and alone["year_after"] == ""  # past the years offered
        years = shared_period.nav(Period(2024, 2026), list(range(2020, 2028)), {}, TODAY)
        assert years["year_before"] == "/dashboard?year=2023&year_to=2025&part=year"  # a range shifts whole
        rolling = shared_period.nav(Period(2026, 2026, LAST_12), [2025, 2026, 2027], {}, TODAY)
        assert rolling["year_before"] == "" and rolling["year_after"] == ""


def test_the_chip_markup_for_the_sheet_and_the_keyboard(client, db):
    year = date.today().year
    row = _row(client.get(f"/dashboard?year={year}&year_to={year}&part=Q2").get_data(as_text=True))
    # PageUp / PageDown: the same quarter a year before or after
    assert f'data-year-prev="/dashboard?year={year - 1}&amp;year_to={year - 1}&amp;part=Q2"' in row
    assert f'data-year-next="/dashboard?year={year + 1}&amp;year_to={year + 1}&amp;part=Q2"' in row
    # «p» opens it: said in the title of its centre
    assert re.search(r'class="period-trigger" aria-haspopup="dialog" aria-label="[^"]*" title="[^"]* \(P\)" aria-keyshortcuts="p"', row)
    # on a phone: the dimmed page behind and the sheet's head with ✕ (drawn by the CSS there only)
    assert '<div class="period-scrim" data-period-scrim aria-hidden="true"></div>' in row
    assert 'class="period-sheet-title">Scegli il periodo</span>' in row and 'data-period-close aria-label="Chiudi"' in row
    budget = _row(client.get("/lifestyle/budget").get_data(as_text=True))
    assert "data-period-scrim" in budget and "data-period-close" in budget and "data-year-prev" not in budget


def test_more_years_with_steppers(client, db):
    low = shared_period.years([], date.today())[-1]
    html = client.get(f"/dashboard?year={low}&year_to={low}&part=year").get_data(as_text=True)
    form = html.split("data-more-years", 1)[1].split("</form>", 1)[0]
    assert '<input type="number"' not in form and f'name="year" value="{low}"' in form and f'name="year_to" value="{low}"' in form
    # the first year at the oldest offered and equal to the second: only «Al: un anno dopo» can be pressed
    assert form.count(" disabled>") == 3 and 'aria-label="Al: un anno dopo">' in form
    assert 'class="period-stepper-num" aria-live="polite">' + str(low) in form


def test_the_balance_sheet_quick_dates(client, db):
    today = date.today()
    last_month = date.fromordinal(today.replace(day=1).toordinal() - 1)
    row = _row(client.get("/accounting/balance-sheet").get_data(as_text=True))
    assert f'class="pill-switch is-active" href="/accounting/balance-sheet?date={today.isoformat()}" aria-current="true">Oggi</a>' in row
    assert f'href="/accounting/balance-sheet?date={last_month.isoformat()}">Fine mese scorso</a>' in row
    # the end of last year only when it is among the dates offered, and once (in January it is the last month's end)
    assert ("Fine anno scorso" in row) == (2 <= today.month <= 11)
    # then the ends of the months under their heading, today not among them
    assert 'class="period-list-head" id="period-date-head">Fine mese</p>' in row
    assert 'class="period-list" role="group" aria-labelledby="period-date-head"' in row
    assert f'class="period-cell" href="/accounting/balance-sheet?date={last_month.isoformat()}" title="Al ' in row
    assert f'class="period-cell" href="/accounting/balance-sheet?date={today.isoformat()}"' not in row
    chosen = _row(client.get(f"/accounting/balance-sheet?date={last_month.isoformat()}").get_data(as_text=True))
    assert f'class="pill-switch is-active" href="/accounting/balance-sheet?date={last_month.isoformat()}" aria-current="true">Fine mese scorso</a>' in chosen
    assert f'class="period-cell is-current" href="/accounting/balance-sheet?date={last_month.isoformat()}"' in chosen
    # a date of the address outside the twelve offered: listed and chosen, the quick choices the same as ever
    old = date(today.year - 2, 12, 31)
    other = _row(client.get(f"/accounting/balance-sheet?date={old.isoformat()}").get_data(as_text=True))
    assert re.search(rf'class="period-cell is-current" href="/accounting/balance-sheet\?date={old.isoformat()}" title="Al [^"]*" aria-current="true">', other)
    quick = other.split('<div class="period-quick">', 1)[1].split("</div>", 1)[0]  # not «Confronta», a pill too
    assert "is-active" not in quick and "Oggi</a>" in quick and ("Fine anno scorso" in quick) == (2 <= today.month <= 11)


def test_a_page_fetched_ahead_shares_nothing(app, client, db):
    with app.test_request_context():
        before = shared_period.saved()
        assert not shared_period.prefetched()
    url = "/dashboard?year=2024&year_to=2024&part=Q3"
    for header in ({"Sec-Purpose": "prefetch"}, {"Purpose": "prefetch"}, {"X-Moz": "prefetch"}):
        html = client.get(url, headers=header).get_data(as_text=True)
        assert "data-period-unshared" in html and "3Q24" in html  # the page drawn for that period, marked
        with app.test_request_context():
            assert shared_period.saved() == before
    client.head(url)  # what main.js asks once the page fetched ahead is shown
    with app.test_request_context():
        assert shared_period.saved() == Period(2024, 2024, "Q3")
    assert "data-period-unshared" not in client.get(url).get_data(as_text=True)
