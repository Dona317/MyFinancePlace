"""Round 1 of GRAFICI_IN_ARRIVO (29 Nov 2026): «Pensione e indipendenza finanziaria» and «Calo dal massimo» are real
blocks (UI-71…73) — the fan of the saved retirement plan, the monthly fall below the peak — with the real reason when
they cannot be drawn, and only for who may use their section (P2)."""
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.wealth import Holding, HoldingPrice
from app.services import dashboard_charts, dashboard_prefs, performance, planning, sections
from app.services.planning import Retirement
from tests.conftest import make_tx


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


@pytest.fixture()
def etf(db):
    """An ETF bought at the start of last year, its price month by month: up, a fall, and back up."""
    start = date(date.today().year - 1, 1, 1)
    h = Holding(name="ETF", asset_class="ETF", quantity=10, avg_price=100, current_price=120, purchase_date=start,
                opening_quantity=0, opening_price=0)
    db.session.add(h)
    db.session.flush()
    for month, price in enumerate((100, 110, 95, 90, 105, 115, 118), start=1):
        db.session.add(HoldingPrice(holding_id=h.id, on=date(start.year, month, 28), price=price))
    db.session.add(make_tx(description="Acquisto", type="transfer", category="Investimenti", amount=Decimal("1000"),
                           date=start, holding_id=h.id, units=Decimal(10), unit_price=Decimal(100)))
    db.session.commit()
    return h


def _save_plan(app, db):
    with app.test_request_context():
        planning.save(Retirement(age=42, retire_at=67, wealth=60000, yearly_saving=9000, expenses=30000, pension=16000))
        db.session.commit()


def test_fire_draws_the_saved_plan_and_asks_for_one_without(app, client, db):
    page = client.get("/dashboard?view=future").get_data(as_text=True)
    fire = _block(page, "fire")
    assert "Imposta il piano" in fire and "/forecast/retirement" in fire  # no invented plan (UI-19)
    assert "ghost-card" not in fire and 'id="fireChart"' not in fire
    _save_plan(app, db)
    page = client.get("/dashboard?view=future").get_data(as_text=True)
    fire = _block(page, "fire")
    assert 'id="fireChart"' in fire and "ghost-card" not in fire and "di successo" in fire
    assert "Imposta il piano" not in fire and "indipendenza" in fire
    assert 'makeLineChart("fireChart"' in page and '"Quanto serve"' in page  # drawn by the fan of the Pensione page


def test_drawdown_on_the_dashboard(client, db, etf):
    page = client.get("/dashboard?view=investments").get_data(as_text=True)
    block = _block(page, "drawdown")
    assert 'id="drawdownChart"' in block and "ghost-card" not in block and "ultimi 36 mesi" in block
    assert "Calo peggiore" in block and "/portfolio/performance" in block
    # UI-83: the last 36 months whatever the period (Portfolio looks at today), in «Panoramica» too
    page = client.get(f"/dashboard?year={date.today().year}&part=M01").get_data(as_text=True)
    assert "Calo dal massimo — ultimi 36 mesi" in _block(page, "drawdown")


def test_drawdown_without_investments_says_why(client, db):
    block = _block(client.get("/dashboard?view=investments").get_data(as_text=True), "drawdown")
    assert "Nessun investimento" in block and "ghost-card" not in block and "Apri il Portafoglio" in block


def test_the_blocks_follow_their_section(client, db, etf, monkeypatch):
    """P2: Previsioni blocked → no «Pensione» block; Portafoglio switched off → no «Calo dal massimo» (nor the
    other blocks of the portfolio), and none of them computed."""
    assert dashboard_prefs.BLOCK_SECTION["fire"] == "forecast" and dashboard_prefs.BLOCK_SECTION["drawdown"] == "portfolio"
    monkeypatch.setattr(sections, "blocked", lambda key, user=None: key in ("forecast", "portfolio"))
    monkeypatch.setattr(dashboard_charts, "retirement_fan", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(performance, "underwater", lambda *a, **k: pytest.fail("computed"))
    for url in ("/dashboard", "/dashboard?view=future", "/dashboard?view=time"):
        page = client.get(url).get_data(as_text=True)
        for widget in ("fire", "drawdown", "investments", "investments_trend", "future_income"):
            assert f'data-widget="{widget}"' not in page, (url, widget)
    assert 'data-widget="goals_eta"' in client.get("/dashboard?view=future").get_data(as_text=True)


def test_not_computed_when_not_on_the_page(client, db, monkeypatch):
    monkeypatch.setattr(dashboard_charts, "retirement_fan", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(performance, "underwater", lambda *a, **k: pytest.fail("computed"))
    assert client.get("/dashboard?view=month").status_code == 200


def test_an_invalid_plan_still_shows_the_page(app, client, db):
    from app.services import settings_store

    with app.test_request_context():
        settings_store.set_json(planning.RETIREMENT_KEY, {"age": 70, "retire_at": 65})
        db.session.commit()
    page = client.get("/dashboard?view=future")
    assert page.status_code == 200 and "non è valido" in _block(page.get_data(as_text=True), "fire")
