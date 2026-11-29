"""Round 2 of GRAFICI_IN_ARRIVO (29 Nov 2026): «Debiti: quando finisco», «Obiettivi: quando ci arrivo» and «Rendite
dei prossimi 12 mesi» are real blocks (UI-74…76), each from the service its page uses — the same end date as Debiti,
the same expected date as Obiettivi, the same estimate as Rendite — read without writing, and only for who may use
their section (P2)."""
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.wealth import Debt, Goal, Holding
from app.services import dashboard_charts, planning, sections, wealth
from app.services.periods import add_months


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


def _future(client) -> str:
    return client.get("/dashboard?view=future").get_data(as_text=True)


def test_debt_payoff_block_and_the_debts_page_end_together(app, client, db):
    block = _block(_future(client), "debt_payoff")
    assert "Nessun debito in corso" in block and "ghost-card" not in block  # a good news, said
    db.session.add(Debt(name="Auto", type="Prestito Auto", principal=Decimal("12000"), annual_rate=0, term_months=12,
                        start_date=add_months(date.today(), -3), balance=Decimal("6000")))
    db.session.commit()
    with app.test_request_context():
        end = wealth.payoff(date.today())["end_label"]
    page = _future(client)
    block = _block(page, "debt_payoff")
    assert 'id="debtPayoffChart"' in block and "ghost-card" not in block and "/debt/" in block
    assert f"Finisci a <strong>{end}</strong>" in block and "Auto" in block and "fine " + end in block
    assert 'makeLineChart("debtPayoffChart"' in page and '"Da contratto"' in page  # the typed balance is below the plan
    assert f"Finisci a {end}" in client.get("/debt/").get_data(as_text=True)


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


def test_future_income_without_investments_says_why(client, db):
    block = _block(client.get("/dashboard?view=investments").get_data(as_text=True), "future_income")
    assert "Nessun investimento" in block and "Apri il Portafoglio" in block and "ghost-card" not in block



def test_future_income_with_a_bot_only_says_its_redemption(client, db):
    """Review of round 2: a BOT pays no income, but the empty block still says what comes back at maturity."""
    db.session.add(Holding(name="BOT", asset_class="Obbligazione", bond_type="bot", quantity=5000, avg_price=1,
                           current_price=1, maturity_date=add_months(date.today(), 4)))
    db.session.commit()
    block = _block(client.get("/dashboard?view=investments").get_data(as_text=True), "future_income")
    assert "Nessuna cedola o dividendo" in block and "futureIncomeChart" not in block
    assert "Rimborsi a scadenza, fuori dalle barre: € 5.000,00 (BOT)" in block


def test_the_blocks_follow_their_section(client, db, monkeypatch):
    """P2: Debiti, Obiettivi and Portafoglio switched off → their blocks are neither shown nor computed."""
    monkeypatch.setattr(sections, "blocked", lambda key, user=None: key in ("debt", "goals", "portfolio"))
    for name in ("debt_payoff", "goals_eta", "future_income"):
        monkeypatch.setattr(dashboard_charts, name, lambda today: pytest.fail("computed"))
    for url in ("/dashboard", "/dashboard?view=future", "/dashboard?view=wealth"):
        page = client.get(url).get_data(as_text=True)
        for widget in ("debt_payoff", "goals_eta", "future_income"):
            assert f'data-widget="{widget}"' not in page, (url, widget)


def test_not_computed_when_not_on_the_page(client, db, monkeypatch):
    for name in ("debt_payoff", "goals_eta", "future_income"):
        monkeypatch.setattr(dashboard_charts, name, lambda today: pytest.fail("computed"))
    monkeypatch.setattr(planning, "goals_eta", lambda today=None: pytest.fail("computed"))
    assert client.get("/dashboard?view=month").status_code == 200
