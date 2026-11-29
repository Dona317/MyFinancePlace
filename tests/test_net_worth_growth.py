"""F20g and round 3 of GRAFICI_IN_ARRIVO: where the net worth growth comes from — saving, income, markets, fees,
taxes, debts, assets — over any span (between) and month by month (months), from the one net worth of the Balance
Sheet (P8)."""
import json
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.securities import SecuritiesAccount
from app.models.wealth import Debt, Holding, HoldingPrice
from app.services import net_worth_growth, wealth
from tests.conftest import make_tx

TODAY = date(2026, 10, 13)


def test_months(app, db):
    current = Account(name="Corrente", kind="current", opening_balance=Decimal("10000"))
    etf = Holding(name="ETF", asset_class="ETF", quantity=10, avg_price=100, current_price=120,
                  purchase_date=date(2026, 1, 10), opening_quantity=0, opening_price=0)
    house = Holding(name="Casa", asset_class="Immobile", quantity=1, avg_price=200000, current_price=200000,
                    purchase_date=date(2026, 9, 15))
    loan = Debt(name="Prestito", type="Prestito Auto", principal=12000, annual_rate=0, term_months=12,
                start_date=date(2026, 1, 1))
    db.session.add_all([current, etf, house, loan])
    db.session.flush()
    db.session.add_all([
        HoldingPrice(holding_id=etf.id, on=date(2026, 8, 31), price=100),
        HoldingPrice(holding_id=etf.id, on=date(2026, 9, 30), price=110),
        make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("3000"),
                date=date(2026, 9, 27), account_id=current.id),
        make_tx(description="Spesa", amount=Decimal("1000"), category="Alimentari", date=date(2026, 9, 10),
                account_id=current.id),
        make_tx(description="Acquisto ETF", type="transfer", category="Investimenti", amount=Decimal("500"),
                date=date(2026, 9, 12), account_id=current.id, holding_id=etf.id, units=Decimal(5),
                unit_price=Decimal(100)),
    ])
    db.session.commit()
    with app.test_request_context():
        rows = net_worth_growth.months(2, TODAY)
        sheet = wealth.balance_sheet(date(2026, 9, 30))
    september = rows[0]
    assert september.first == date(2026, 9, 1) and september.end == date(2026, 9, 30)
    # the house appeared without money put in: an asset; the loan's plan repaid 1000 € of capital
    assert september.savings == 2000 and september.assets == 200000 and september.debts == 1000
    # the ETF went from 5 units × 100 to 10 × 110: +600, of which 500 € bought in the month — a gain of 100
    assert september.markets == 100 and september.income == september.fees == september.taxes == 0
    assert september.change == 203100 and september.other == 0
    assert september.net_worth == sheet["net_worth"]  # the one net worth (P8)
    assert rows[1].end == TODAY and not rows[1].partial  # the month under way, up to today
    v = net_worth_growth.velocity(rows)
    assert v["monthly"] == round(sum(r.change for r in rows) / 2, 2)
    assert net_worth_growth.velocity([]) == {"monthly": 0.0, "savings": 0.0, "markets": 0.0, "savings_share": None}


@pytest.fixture()
def september(db):
    """A month with a salary, a spending, a loan's installment, an ETF bought with its commission, its dividend and
    a tax on it, the stamp duty and a car losing value."""
    current = Account(name="Corrente", kind="current", opening_balance=Decimal("10000"))
    etf = Holding(name="ETF", asset_class="ETF", quantity=5, avg_price=100, current_price=120,
                  purchase_date=date(2026, 9, 12), opening_quantity=0, opening_price=0)
    car = Holding(name="Auto", asset_class="Veicolo", quantity=1, avg_price=12000, current_price=9500,
                  purchase_date=date(2025, 1, 1))
    loan = Debt(name="Prestito", type="Prestito Auto", principal=12000, annual_rate=0, term_months=12,
                start_date=date(2026, 1, 1))
    db.session.add_all([current, etf, car, loan])
    db.session.flush()
    buy = make_tx(description="Acquisto ETF", type="transfer", category="Investimenti", amount=Decimal("500"),
                  date=date(2026, 9, 12), account_id=current.id, holding_id=etf.id, units=Decimal(5),
                  unit_price=Decimal(100))
    db.session.add(buy)
    db.session.flush()
    db.session.add_all([
        HoldingPrice(holding_id=etf.id, on=date(2026, 9, 30), price=104),
        HoldingPrice(holding_id=car.id, on=date(2026, 8, 31), price=10000),
        HoldingPrice(holding_id=car.id, on=date(2026, 9, 30), price=9800),
        make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("3000"),
                date=date(2026, 9, 27), account_id=current.id),
        make_tx(description="Spesa", amount=Decimal("1000"), category="Alimentari", date=date(2026, 9, 10),
                account_id=current.id),
        make_tx(description="Rata prestito", amount=Decimal("1000"), category="Prestito", date=date(2026, 9, 1),
                account_id=current.id),
        make_tx(description="Commissione", amount=Decimal("2"), category="Commissioni", date=date(2026, 9, 12),
                account_id=current.id, fee_for_id=buy.id),
        make_tx(description="Dividendo ETF", type="income", category="Dividendi e cedole", amount=Decimal("20"),
                date=date(2026, 9, 25), account_id=current.id, holding_id=etf.id),
        make_tx(description="Ritenuta", amount=Decimal("5"), category="Tasse e imposte", date=date(2026, 9, 25),
                account_id=current.id, holding_id=etf.id),
        make_tx(description="Imposta di bollo", amount=Decimal("3"), category="Bollo", date=date(2026, 9, 30),
                account_id=current.id),
    ])
    db.session.commit()
    return etf


def test_between_splits_the_change_into_its_steps(app, db, september):
    with app.test_request_context():
        change = net_worth_growth.between(date(2026, 9, 1), date(2026, 9, 30), TODAY)
        opening, closing = wealth.balance_sheet(date(2026, 8, 31)), wealth.balance_sheet(date(2026, 9, 30))
    # start and end are the Balance Sheet's net worth (P8)
    assert (change.opening, change.net_worth) == (opening["net_worth"], closing["net_worth"]) == (15000, 16830)
    # cash +510 (3000 + 20 − 1000 − 1000 − 2 − 5 − 3 − 500), the ETF +520, the car −200, the loan −1000
    assert change.change == 1830
    # the salary less the spending and the whole installment; the dividend, the commission (saved with its trade),
    # the tax of the ETF and the stamp duty in their own steps
    assert change.savings == 1000 and change.income == 20 and change.fees == -2 and change.taxes == -8
    # bought at 100, worth 104: the purchase itself changes nothing, the gain is the market's
    assert change.markets == 20
    assert change.assets == -200 and change.debts == 1000  # the car in «Beni», not in «Mercati»
    assert change.other == 0 and not change.partial
    totals = change.totals()
    assert sum(totals[step] for step in net_worth_growth.STEPS) + totals["other"] == totals["change"] == 1830


def test_the_costs_of_investing_and_those_of_the_bank(app, db):
    """The fee of a current account stays a spending; the stamp duty and a fee of a dossier, which a broker's
    statement saves without a holding, are the taxes and the fees of investing."""
    current = Account(name="Corrente", kind="current", opening_balance=Decimal("1000"))
    db.session.add(current)
    db.session.flush()
    dossier = SecuritiesAccount(name="Titoli", settlement_account_id=current.id, active=True)
    db.session.add(dossier)
    db.session.flush()
    db.session.add_all([
        make_tx(description="Canone conto", amount=Decimal("4"), category="Commissioni", date=date(2026, 9, 30),
                account_id=current.id),
        make_tx(description="Imposta di bollo titoli", amount=Decimal("6"), category="Tasse e imposte",
                date=date(2026, 9, 30), account_id=current.id, securities_account_id=dossier.id),
        make_tx(description="Canone dossier", amount=Decimal("1.5"), category="Commissioni", date=date(2026, 9, 30),
                account_id=current.id, securities_account_id=dossier.id),
    ])
    db.session.commit()
    with app.test_request_context():
        change = net_worth_growth.between(date(2026, 9, 1), date(2026, 9, 30), TODAY)
    assert (change.savings, change.fees, change.taxes) == (-4, -1.5, -6)
    assert change.change == -11.5 and change.other == 0


def test_a_new_mortgage_for_a_house_is_a_negative_debt(app, db):
    db.session.add_all([
        Holding(name="Casa", asset_class="Immobile", quantity=1, avg_price=200000, current_price=200000,
                purchase_date=date(2026, 9, 15)),
        Debt(name="Mutuo", type="Mutuo", principal=150000, annual_rate=0, term_months=300, start_date=date(2026, 9, 15)),
    ])
    db.session.commit()
    with app.test_request_context():
        change = net_worth_growth.between(date(2026, 9, 1), date(2026, 9, 30), TODAY)
        bars = net_worth_growth.bridge(date(2026, 9, 1), date(2026, 9, 30), TODAY)
    assert change.debts == -150000 and change.assets == 200000 and change.change == 50000 and change.other == 0
    # by sign (choice B) the debt is a bar going down from zero, the house one going up from there
    debt, house = (next(s for s in bars["steps"] if s["key"] == key) for key in ("debts", "assets"))
    assert (debt["value"], debt["low"], debt["high"]) == (-150000, -150000, 0)
    assert (house["value"], house["low"], house["high"]) == (200000, -150000, 50000)


def test_between_over_a_year_is_the_sum_of_its_months(app, db, september):
    with app.test_request_context():
        rows = net_worth_growth.months(12, TODAY)
        whole = net_worth_growth.between(rows[0].first, TODAY, TODAY)
    assert rows[0].first == date(2025, 11, 1) == whole.first and whole.end == TODAY == rows[-1].end
    for step in (*net_worth_growth.STEPS, "change"):
        assert getattr(whole, step) == pytest.approx(sum(getattr(r, step) for r in rows), abs=0.05), step


def test_between_for_a_span_to_come_or_under_way(app, db, september):
    with app.test_request_context():
        assert net_worth_growth.between(date(2026, 11, 1), date(2026, 11, 30), TODAY) is None
        running = net_worth_growth.between(date(2026, 10, 1), date(2026, 10, 31), TODAY)
        assert net_worth_growth.bridge(date(2026, 11, 1), date(2026, 11, 30), TODAY) == {"empty": "future"}
    assert running.partial and running.end == TODAY


def test_the_bridge_goes_from_zero_and_says_the_change_last(app, db, september):
    with app.test_request_context():
        bars = net_worth_growth.bridge(date(2026, 9, 1), date(2026, 9, 30), TODAY)
    assert json.loads(json.dumps(bars)) == bars  # P3: numbers and strings only
    keys = [s["key"] for s in bars["steps"]]
    assert keys == ["savings", "income", "markets", "fees", "taxes", "debts", "assets", "change"]  # no «Altro» at 0
    assert (bars["steps"][0]["low"], bars["steps"][0]["high"]) == (0, 1000)  # from zero
    level = 0.0
    for step in bars["steps"][:-1]:  # each step starts where the one before ended
        assert (step["low"], step["high"]) == (round(min(level, level + step["value"]), 2),
                                               round(max(level, level + step["value"]), 2))
        level += step["value"]
    last = bars["steps"][-1]
    assert (last["low"], last["high"], last["value"], last["share"]) == (0, 1830, 1830, 100.0)
    assert bars["opening"] + bars["change"] == bars["closing"] and bars["pct"] == 12.2
    assert (bars["first"], bars["last"], bars["partial"]) == ("01/09/2026", "30/09/2026", False)


def test_the_bridge_of_an_empty_archive(app, db):
    with app.test_request_context():
        assert net_worth_growth.bridge(date(2026, 9, 1), date(2026, 9, 30), TODAY) == {"empty": "none"}


def test_page(client, db):
    page = client.get("/accounting/growth?months=24").get_data(as_text=True)
    # UI-67: the months are a scale of segments, the one chosen lit
    on = r'class="period-seg is-active"[^>]*\s+href="/accounting/growth\?months={}"'
    assert "Crescita del patrimonio" in page and "growthChart" in page and re.search(on.format(24), page)
    assert re.search(on.format(12), client.get("/accounting/growth?months=5").get_data(as_text=True))
    assert "Tasse e bollo" in page and "Beni" in page  # the steps of the bridge, as columns


def test_page_with_the_bridge(client, db, september):
    page = client.get("/accounting/growth?months=36").get_data(as_text=True)
    assert 'id="growthBridgeChart"' in page and 'makeBarChart("growthBridgeChart"' in page
    assert "Da dove viene la variazione" in page
