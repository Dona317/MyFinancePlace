"""Round 3 of GRAFICI_IN_ARRIVO (29 Nov 2026): «Variazione del patrimonio» and «Patrimonio tra 10 anni» are real
blocks (UI-77, UI-78) — the bridge of the period from net_worth_growth.between, the projection from
planning.net_worth_path — with the real reason when they cannot be drawn."""
import json
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.services import dashboard_charts, dashboard_prefs, planning, sections
from app.services.periods import add_months, first_of_month
from tests.conftest import make_tx


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


@pytest.fixture()
def months(db):
    """A current account and six complete months of salary and spending before this one."""
    bank = Account(name="Corrente", kind="current", opening_balance=Decimal("5000"))
    db.session.add(bank)
    db.session.flush()
    first = first_of_month(date.today())
    for k in range(1, 7):
        start = add_months(first, -k)
        db.session.add_all([
            make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("2500"),
                    date=start.replace(day=5), account_id=bank.id),
            make_tx(description="Spesa", amount=Decimal("1700"), category="Alimentari", date=start.replace(day=10),
                    account_id=bank.id),
        ])
    db.session.commit()
    return bank


def test_the_bridge_of_the_period(client, db, months):
    page = client.get("/dashboard?view=wealth").get_data(as_text=True)  # UI-84: in Net worth
    block = _block(page, "net_worth_bridge")
    assert 'id="netWorthBridgeChart"' in block and "ghost-card" not in block and "In arrivo" not in block
    assert "Variazione del patrimonio —" in block and "/accounting/growth" in block and "Da " in block
    assert 'makeBarChart("netWorthBridgeChart"' in page and "horizontal: true" in page
    # a period still to come says so, with no sketch
    block = _block(client.get(f"/dashboard?view=wealth&year={date.today().year + 1}").get_data(as_text=True), "net_worth_bridge")
    assert "deve ancora arrivare" in block and "ghost-card" not in block and 'id="netWorthBridgeChart"' not in block


def test_the_bridge_of_an_empty_archive_says_why(client, db):
    block = _block(client.get("/dashboard?view=wealth").get_data(as_text=True), "net_worth_bridge")
    assert "Nessun patrimonio e nessun movimento" in block and "ghost-card" not in block


def test_the_net_worth_in_ten_years(client, db, months):
    page = client.get("/dashboard?view=future").get_data(as_text=True)
    block = _block(page, "future_net_worth")
    assert 'id="futureNetWorthChart"' in block and "ghost-card" not in block
    assert "Cambia le ipotesi" in block and "/forecast/retirement" in block and "in euro di oggi" in block
    assert "risparmio € 800 al mese" in block  # 2500 − 1700, the saving pace (P9)
    assert "salva il piano in Pensione" in block  # no plan saved: its proposal's return and inflation
    assert 'makeLineChart("futureNetWorthChart"' in page or "makeLineChart('futureNetWorthChart'" in page


def test_the_net_worth_in_ten_years_needs_three_months(client, db):
    block = _block(client.get("/dashboard?view=future").get_data(as_text=True), "future_net_worth")
    # the data really miss: the grey sketch stays (UI-19), with the reason
    assert "ghost-card" in block and "Servono almeno 3 mesi completi" in block


def test_the_projection_follows_its_section(client, db, months, monkeypatch):
    assert dashboard_prefs.BLOCK_SECTION["future_net_worth"] == "forecast"
    monkeypatch.setattr(sections, "blocked", lambda key, user=None: key == "forecast")
    monkeypatch.setattr(dashboard_charts, "future_net_worth", lambda today: pytest.fail("computed"))
    for url in ("/dashboard", "/dashboard?view=future", "/dashboard?view=wealth"):
        page = client.get(url).get_data(as_text=True)
        assert 'data-widget="future_net_worth"' not in page, url
        assert 'data-widget="net_worth_bridge"' in page or url == "/dashboard?view=future"


def test_not_computed_when_not_on_the_page(client, db, monkeypatch):
    monkeypatch.setattr(dashboard_charts, "future_net_worth", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(dashboard_charts, "net_worth_bridge", lambda *a: pytest.fail("computed"))
    assert client.get("/dashboard?view=month").status_code == 200


def test_the_figures_agree(app, client, db, months):
    """The card «Patrimonio netto», the end of «Andamento del patrimonio», the end of the bridge and the point
    «Oggi» of the projection: the same figure on the same day."""
    from app.services import wealth

    page = client.get("/dashboard").get_data(as_text=True)
    with app.test_request_context():
        today = date.today()
        sheet = wealth.balance_sheet(today)
        bridge = dashboard_charts.net_worth_bridge(date(today.year, 1, 1), date(today.year, 12, 31), today)
        path = planning.net_worth_path(today)
    assert bridge["closing"] == sheet["net_worth"] == path["today"] == path["past"][path["labels"].index("Oggi")]
    trend = json.loads(re.search(r"const worth = (\{.*?\});", page).group(1))
    assert trend["net_worth"][-1] == sheet["net_worth"]  # «Andamento del patrimonio» ends today
    extra = json.loads(re.search(r"const extra = (\{.*?\});\n", page).group(1))
    assert extra["net_worth_bridge"]["closing"] == extra["future_net_worth"]["today"] == sheet["net_worth"]
