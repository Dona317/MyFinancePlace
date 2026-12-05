"""Round 2 of GRAFICI_IN_ARRIVO (29 Nov 2026): «Obiettivi: quando ci arrivo» is a real block (UI-75), from the
service its page uses — the same expected date as Obiettivi — read without writing, and only for who may use its
section (P2). «Debiti: quando finisco» and «Rendite dei prossimi 12 mesi» left the dashboard with UI-87; the payoff
stays on the Debiti page."""
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.wealth import Debt, Goal
from app.services import dashboard_charts, planning, sections, wealth
from app.services.periods import add_months


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


def _future(client) -> str:
    return client.get("/dashboard?view=future").get_data(as_text=True)


def test_the_debts_page_says_when_the_debts_end(app, client, db):
    db.session.add(Debt(name="Auto", type="Prestito Auto", principal=Decimal("12000"), annual_rate=0, term_months=12,
                        start_date=add_months(date.today(), -3), balance=Decimal("6000")))
    db.session.commit()
    with app.test_request_context():
        end = wealth.payoff(date.today())["end_label"]
    assert f"Finisci a {end}" in client.get("/debt/").get_data(as_text=True)
    assert 'data-widget="debt_payoff"' not in _future(client)


def test_goals_block_is_the_list_of_the_goals_page_and_writes_nothing(client, db):
    saving = Account(name="Deposito", kind="savings", opening_balance=Decimal("1600"))
    db.session.add(saving)
    db.session.flush()
    goal = Goal(name="Casa", target_amount=Decimal("5000"), saved_amount=0, account_id=saving.id,
                monthly_contribution=Decimal("400"), expected_return=0, target_date=add_months(date.today(), 24))
    db.session.add(goal)
    db.session.commit()
    eta = add_months(date.today(), 9).strftime("%m/%Y")  # 1.600 → 5.000 at 400 € a month: nine months
    block = _block(_future(client), "goals_eta")
    assert f"arrivo {eta}" in block and "in tempo" in block and "1 su 1 in tempo" in block and "ghost-card" not in block
    db.session.expire_all()
    assert db.session.get(Goal, goal.id).saved_amount == 0  # the dashboard's GET wrote nothing
    page = client.get("/lifestyle/goals").get_data(as_text=True)
    assert "Quando ci arrivo" in page and f"arrivo {eta}" in page


def test_goals_block_without_goals(client, db):
    block = _block(_future(client), "goals_eta")
    assert "Crea un obiettivo" in block and "ghost-card" not in block






def test_the_blocks_follow_their_section(client, db, monkeypatch):
    """P2: Obiettivi switched off → its block is neither shown nor computed."""
    monkeypatch.setattr(sections, "blocked", lambda key, user=None: key == "goals")
    monkeypatch.setattr(dashboard_charts, "goals_eta", lambda today: pytest.fail("computed"))
    for url in ("/dashboard", "/dashboard?view=future", "/dashboard?view=wealth"):
        assert 'data-widget="goals_eta"' not in client.get(url).get_data(as_text=True), url


def test_not_computed_when_not_on_the_page(client, db, monkeypatch):
    monkeypatch.setattr(dashboard_charts, "goals_eta", lambda today: pytest.fail("computed"))
    monkeypatch.setattr(planning, "goals_eta", lambda today=None: pytest.fail("computed"))
    assert client.get("/dashboard?view=month").status_code == 200
