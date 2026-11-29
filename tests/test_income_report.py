"""F20c: passive income — dividends, coupons and interest by month, year and holding, with yields."""
from datetime import date
from decimal import Decimal

from app.models.wealth import Holding
from app.services import income_report
from tests.conftest import make_tx

TODAY = date(2026, 10, 13)


def _book(db):
    etf = Holding(name="All-World", asset_class="ETF", quantity=100, avg_price=100, current_price=125)
    btp = Holding(name="BTP 2030", asset_class="Obbligazione", quantity=10000, avg_price=1, current_price=1)
    db.session.add_all([etf, btp])
    db.session.flush()
    db.session.add_all([
        make_tx(description="Dividendo VWCE", type="income", category="Dividendi e cedole", amount=Decimal("80"),
                date=date(2026, 3, 25), holding_id=etf.id),
        make_tx(description="Dividendo VWCE", type="income", category="Dividendi e cedole", amount=Decimal("90"),
                date=date(2025, 9, 25), holding_id=etf.id),
        make_tx(description="Cedola BTP", type="income", category="Dividendi e cedole", amount=Decimal("150"),
                date=date(2026, 6, 1), holding_id=btp.id),
        make_tx(description="Interessi conto deposito", type="income", category="Interessi", amount=Decimal("30"),
                date=date(2026, 6, 30)),
        make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("2000"), date=date(2026, 6, 27)),
        make_tx(description="Dividendo vecchio", type="income", category="Dividendi e cedole", amount=Decimal("10"),
                date=date(2024, 5, 1)),
    ])
    db.session.commit()
    return etf, btp


def test_report(app, db):
    etf, btp = _book(db)
    with app.test_request_context():
        r = income_report.report(2026, TODAY)
        kinds = [p.kind for p in income_report.payments()]
    assert kinds == ["dividend", "dividend", "dividend", "coupon", "interest"]  # by date; the salary is not income
    assert r["months"]["dividend"][2] == Decimal(80) and r["months"]["coupon"][5] == Decimal(150)
    assert r["months"]["interest"][5] == Decimal(30) and r["total"] == Decimal(260)
    assert r["by_year"] == [(2024, Decimal(10)), (2025, Decimal(90)), (2026, Decimal(260))]
    assert r["last_12"] == Decimal(260) and r["monthly_average"] == Decimal("21.67")  # since 13/10/2025
    assert r["years"] == [2026, 2025, 2024]
    rows = {row.holding.name: row for row in r["holdings"]}
    assert (rows["BTP 2030"].year, rows["All-World"].last_12) == (Decimal(150), Decimal(80))
    assert round(rows["All-World"].yield_on_cost, 2) == 0.8 and round(rows["All-World"].yield_on_value, 2) == 0.64
    with app.test_request_context():
        assert len(income_report.payments(date(2026, 1, 1), date(2026, 3, 31))) == 1


def test_yields_without_cost(app, db):
    gift = Holding(name="Regalo", asset_class="Azione", quantity=0, avg_price=0)
    assert income_report.HoldingIncome(gift, Decimal(1), Decimal(1)).yield_on_cost is None
    assert income_report.HoldingIncome(gift, Decimal(1), Decimal(1)).yield_on_value is None


def test_page(client, db):
    assert "Ancora nessuna rendita" in client.get("/portfolio/income").get_data(as_text=True)
    _book(db)
    page = client.get("/portfolio/income?year=2026").get_data(as_text=True)
    assert "BTP 2030" in page and "incomeChart" in page and "€ 260,00" in page


# ── The next 12 months (GRAFICI_IN_ARRIVO, round 2) ───────────────────────────

def _btp(**overrides) -> Holding:
    """A BTP 4,40 % semiannual (1 March, 1 September) on 10.000 € of nominal."""
    values = dict(name="BTP 2030", asset_class="Obbligazione", bond_type="btp", coupon_rate=Decimal("4.4"),
                  coupon_frequency=2, maturity_date=date(2030, 3, 1), quantity=10000, avg_price=1, current_price=1)
    values.update(overrides)
    return Holding(**values)


def _trade(holding, units, day):
    return make_tx(description="Operazione", type="transfer", category="Investimenti", amount=abs(units) * 10,
                   date=day, holding_id=holding.id, units=Decimal(units), unit_price=Decimal(10))


def _dividend(holding, amount, day):
    return make_tx(description="Dividendo", type="income", category="Dividendi e cedole", amount=Decimal(amount),
                   date=day, holding_id=holding.id)


def test_next_12_coupons_are_certain_and_counted_once(app, db):
    import json

    btp = _btp()
    db.session.add(btp)
    db.session.flush()
    db.session.add(make_tx(description="Cedola BTP", type="income", category="Dividendi e cedole", amount=Decimal("192.50"),
                           date=date(2026, 9, 1), holding_id=btp.id))  # recorded: not repeated, the calendar has it
    db.session.commit()
    with app.test_request_context():
        n = income_report.next_12(TODAY)
    # 10.000 × 4,40 % / 2 = 220 € gross, 192,50 € net of 12,5 %; 1/3/2027 is in the 5th month from 13/10, 1/9 in the 11th
    assert n["coupons"][4] == n["coupons"][10] == 192.5 and n["coupons_gross"][4] == 220.0
    assert (n["certain"], n["estimated"], n["total"], n["gross"]) == (385.0, 0.0, 385.0, 440.0)
    assert sum(n["dividends"]) == 0 and n["redemptions"] == [] and n["state"] == "ok"
    # the first month is 14/10–13/11, mostly October
    assert n["labels"][0] == "10/26" and n["ranges"][0] == "14/10 – 13/11/26" and len(n["labels"]) == 12
    assert [x["day"] for x in n["next"]] == ["01/03/2027", "01/09/2027"]
    assert json.loads(json.dumps(n)) == n  # P3: only numbers and strings


def test_next_12_bot_only_redemption(app, db):
    db.session.add(_btp(name="BOT", bond_type="bot", coupon_rate=None, coupon_frequency=None, quantity=5000,
                        maturity_date=date(2027, 4, 14)))
    db.session.commit()
    with app.test_request_context():
        n = income_report.next_12(TODAY)
    assert n["total"] == 0 and n["state"] == "ok"
    assert n["redemptions"] == [{"day": "14/04/2027", "label": "BOT", "amount": 5000.0}] and n["redemption_total"] == 5000


def test_next_12_dividends_on_todays_units(app, db):
    etf = Holding(name="ETF dist", asset_class="ETF", distribution="dist", quantity=150, opening_quantity=0, avg_price=10,
                  current_price=10)
    share = Holding(name="Enel", asset_class="Azione", quantity=50, opening_quantity=0, avg_price=10, current_price=10)
    gone = Holding(name="Venduta", asset_class="Azione", quantity=0, opening_quantity=0, avg_price=10, current_price=10)
    db.session.add_all([etf, share, gone])
    db.session.flush()
    db.session.add_all([
        _trade(etf, 100, date(2025, 1, 10)), _trade(etf, 50, date(2026, 5, 1)),  # 100 units, then 150
        _trade(share, 100, date(2025, 1, 10)), _trade(share, -50, date(2026, 6, 1)),  # 100, then half sold
        _trade(gone, 10, date(2025, 1, 10)), _trade(gone, -10, date(2026, 6, 1)),  # all sold
        _dividend(etf, "100", date(2026, 3, 25)),  # 1 € a unit on 100 units
        _dividend(share, "80", date(2026, 4, 20)),  # 0,80 € a unit on 100 units
        _dividend(gone, "5", date(2026, 4, 20)),
        _dividend(share, "10", TODAY.replace(day=12)),  # yesterday: in the last of the 12 months
        make_tx(description="Interessi deposito", type="income", category="Interessi", amount=Decimal("30"),
                date=date(2026, 6, 30)),
    ])
    db.session.commit()
    with app.test_request_context():
        n = income_report.next_12(TODAY)
    assert n["dividends"][5] == 150.0  # ×1,5: 150 units today (25/3/2027)
    assert n["dividends"][6] == 40.0  # half: 50 units today (20/4/2027); the one sold entirely has none
    assert n["dividends"][11] == 10.0  # 12/10/2027, on the same 50 units
    assert n["interest"][8] == 30.0 and n["certain"] == 0  # 30/6/2027: the accounts' interest again
    assert (n["estimated"], n["total"], n["monthly"]) == (230.0, 230.0, round(230 / 12, 2))
    assert [x["label"] for x in n["next"]] == ["ETF dist", "Enel", "Interessi"] and n["next"][0]["kind"] == "dividend"
    assert n["missing"] == []


def test_next_12_accumulating_and_what_cannot_be_foreseen(app, db):
    with app.test_request_context():
        assert income_report.next_12(TODAY)["state"] == "none"  # nothing owned
    acc = Holding(name="ETF acc", asset_class="ETF", distribution="acc", quantity=10, avg_price=10, current_price=10)
    db.session.add(acc)
    db.session.flush()
    db.session.add(_dividend(acc, "5", date(2026, 3, 1)))  # by mistake: an accumulating fund pays nothing
    db.session.commit()
    with app.test_request_context():
        assert income_report.next_12(TODAY)["state"] == "acc_only"
        db.session.add_all([_btp(name="BTP senza scadenza", maturity_date=None),
                            Holding(name="ETF nuovo", asset_class="ETF", distribution="dist", quantity=5, avg_price=10)])
        db.session.commit()
    with app.test_request_context():
        n = income_report.next_12(TODAY)
    assert n["state"] == "ok" and n["total"] == 0 and n["missing"] == ["BTP senza scadenza", "ETF nuovo"]


def test_next_12_is_the_estimate_of_the_income_page(client, app, db):
    """The same number on Portafoglio → Rendite, In evidenza and the dashboard (UI-76)."""
    from app.services import portfolio_highlights

    db.session.add(_btp())
    db.session.commit()
    page = client.get("/portfolio/income").get_data(as_text=True)
    estimate = page.split("Prossimi 12 mesi (stima)", 1)[1][:400]
    assert "€ 385,00" in estimate and "certe € 385,00" in estimate  # two coupons in any 12 months
    assert "€ 385,00 nette" in page  # the coupons table: the same window
    with app.test_request_context():
        assert portfolio_highlights.highlights()["income"]["next_12"] == 385.0
    dashboard = client.get("/dashboard?view=investments").get_data(as_text=True)
    block = dashboard.split('<section class="fc-widget" data-widget="future_income"', 1)[1].split("</section>", 1)[0]
    assert 'id="futureIncomeChart"' in block and "€ 385,00" in block and "ghost-card" not in block
    assert "makeBarChart('futureIncomeChart'" in dashboard
