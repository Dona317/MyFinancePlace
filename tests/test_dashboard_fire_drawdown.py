"""Round 1 of GRAFICI_IN_ARRIVO (29 Nov 2026): «Calo dal massimo» is a real block (UI-73) — the monthly fall below the
peak — with the real reason when it cannot be drawn, and only for who may use its section (P2). «Pensione e
indipendenza finanziaria» (UI-72) left the dashboard with UI-87."""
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




def test_drawdown_on_the_dashboard(client, db, etf):
    page = client.get("/dashboard?view=investments").get_data(as_text=True)
    block = _block(page, "drawdown")
    assert 'id="drawdownChart"' in block and "ghost-card" not in block and "ultimi 36 mesi" in block
    assert "Calo peggiore" in block and "/portfolio/performance" in block
    # UI-83: the last 36 months whatever the period (Portfolio looks at today)
    page = client.get(f"/dashboard?view=investments&year={date.today().year}&part=M01").get_data(as_text=True)
    assert "Calo dal massimo — ultimi 36 mesi" in _block(page, "drawdown")


def test_drawdown_without_investments_says_why(client, db):
    block = _block(client.get("/dashboard?view=investments").get_data(as_text=True), "drawdown")
    assert "Nessun investimento" in block and "ghost-card" not in block and "Apri il Portafoglio" in block


def test_the_blocks_follow_their_section(client, db, etf, monkeypatch):
    """P2: Previsioni blocked → no «Patrimonio tra 10 anni»; Portafoglio switched off → no «Calo dal massimo» (nor
    the other blocks of the portfolio), and none of them computed."""
    assert dashboard_prefs.BLOCK_SECTION["drawdown"] == "portfolio"
    monkeypatch.setattr(sections, "blocked", lambda key, user=None: key in ("forecast", "portfolio"))
    monkeypatch.setattr(dashboard_charts, "future_net_worth", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(performance, "underwater", lambda *a, **k: pytest.fail("computed"))
    for url in ("/dashboard", "/dashboard?view=future", "/dashboard?view=investments"):
        page = client.get(url).get_data(as_text=True)
        for widget in ("future_net_worth", "drawdown", "investments", "investments_trend"):
            assert f'data-widget="{widget}"' not in page, (url, widget)
    assert 'data-widget="goals_eta"' in client.get("/dashboard?view=future").get_data(as_text=True)


def test_not_computed_when_not_on_the_page(client, db, monkeypatch):
    monkeypatch.setattr(dashboard_charts, "future_net_worth", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(performance, "underwater", lambda *a, **k: pytest.fail("computed"))
    assert client.get("/dashboard?view=month").status_code == 200

