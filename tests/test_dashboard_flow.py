"""Dashboard: monthly net, yearly three-bar total and the Sankey of where the money goes."""
from datetime import date

from app.services import analytics, sankey
from tests.conftest import make_tx

YEAR = (date(2026, 1, 1), date(2027, 1, 1))


def _year(db, spend_more=False):
    db.session.add_all([
        make_tx(date=date(2026, 1, 27), category="Stipendio", type="income", amount=2000),
        make_tx(date=date(2026, 2, 15), category="Freelance", type="income", amount=500),
        make_tx(date=date(2026, 1, 5), category="Casa", amount=800),
        make_tx(date=date(2026, 2, 5), category="Alimentari", amount=3000 if spend_more else 300),
        make_tx(date=date(2026, 2, 6), category="Giroconto", type="transfer", amount=1000),  # not in the flow
    ])
    db.session.commit()


def test_sankey_flows_from_income_to_expenses_and_savings(app, db):
    _year(db)
    with app.test_request_context():
        flow = sankey.flow(*YEAR)
    assert [(n["label"], n["amount"]) for n in flow["incomes"]] == [("Stipendio", 2000.0), ("Freelance", 500.0)]
    assert [(n["label"], n["amount"]) for n in flow["expenses"]] == [("Casa", 800.0), ("Alimentari", 300.0),
                                                                     ("Risparmio", 1400.0)]
    assert flow["middle"] == {"label": "Entrate", "amount": 2500.0, "kind": "income"} and flow["other"] == "Altre"
    # UI-70: what each node is, for its colour; its share of the middle
    assert [n["kind"] for n in flow["incomes"]] == ["income", "income"]
    assert [n["kind"] for n in flow["expenses"]] == ["expense", "expense", "saving"]
    assert flow["expenses"][-1]["category"] is None and flow["expenses"][0]["share"] == 32.0
    assert flow["expenses"][0]["category"] == "Casa"  # a click opens its transactions
    # the totals row of the card's header
    assert (flow["income"], flow["spent"], flow["invested"], flow["saved"], flow["rate"]) == (2500.0, 1100.0, 0.0, 1400.0, 56.0)


def test_sankey_when_spending_more_than_earning(app, db):
    _year(db, spend_more=True)
    with app.test_request_context():
        flow = sankey.flow(*YEAR)
    assert ("Dai risparmi", 1300.0) in [(n["label"], n["amount"]) for n in flow["incomes"]]
    assert "Risparmio" not in [n["label"] for n in flow["expenses"]]
    assert flow["middle"] == {"label": "Uscite", "amount": 3800.0, "kind": "expense"}  # what passes through: the expenses
    assert flow["incomes"][-1]["kind"] == "from_savings" and flow["saved"] == -1300.0


def test_sankey_groups_the_smallest_categories(app, db, monkeypatch):
    monkeypatch.setattr(sankey, "SIDE", 7)  # the page groups further, on its width
    db.session.add(make_tx(date=date(2026, 3, 1), category="Stipendio", type="income", amount=10000))
    db.session.add_all([make_tx(date=date(2026, 3, 2), category=f"Cat {i}", amount=100 + i) for i in range(10)])
    db.session.commit()
    with app.test_request_context():
        flow = sankey.flow(*YEAR)
    right = [n["label"] for n in flow["expenses"]]
    assert len(right) == 7 + 2 and right[-2:] == ["Altre", "Risparmio"]
    other = flow["expenses"][-2]
    assert other["category"] is None and other["kind"] == "other" and other["count"] == 3
    # its tooltip lists what it adds up, biggest first
    assert [(i["label"], i["amount"]) for i in other["items"]] == [("Cat 2", 102.0), ("Cat 1", 101.0), ("Cat 0", 100.0)]


def test_nothing_to_draw(app, db):
    with app.test_request_context():
        assert sankey.flow(*YEAR) is None


def test_dashboard_shows_the_new_charts_and_they_can_be_hidden(client, db):
    _year(db)
    from tests.conftest import make_tx
    # the flow of the money is the month under way's (22 Nov 2026)
    db.session.add_all([make_tx(date=date.today(), category="Stipendio", type="income", amount=2000),
                        make_tx(date=date.today(), category="Casa", amount=700)])
    db.session.commit()
    html = client.get("/dashboard?year=2026&view=month").get_data(as_text=True)
    assert 'class="sankey-box"' in html and "Dove va il denaro" in html and "Risparmio" in html
    # «Netto mese per mese» and «Totale del periodo» (UI-84) were dropped: they repeated figures of the page
    assert 'id="yearChart"' not in html and 'id="netChart"' not in html
    client.post("/settings/save", data={})  # every checkbox unticked
    html = client.get("/dashboard?year=2026&view=month").get_data(as_text=True)
    assert 'class="sankey-box"' not in html


def test_savings_rate_of_every_year(app, db):
    _year(db)
    db.session.add_all([make_tx(date=date(2025, 1, 10), category="Stipendio", type="income", amount=1000),
                        make_tx(date=date(2025, 1, 12), category="Casa", amount=900),
                        make_tx(date=date(2024, 5, 1), category="Casa", amount=50)])  # a year without income
    db.session.commit()
    with app.test_request_context():
        rates = analytics.savings_rates_by_year(date(2026, 3, 15))
    assert rates["labels"][0] == "Gen" and len(rates["labels"]) == 12
    assert [y["year"] for y in rates["years"]] == [2026, 2025]  # newest first, 2024 left out
    current, before = rates["years"]
    assert current["rates"] == [60.0, 40.0, None] + [None] * 9  # March so far no income, then months to come
    assert current["rate"] == 56.0
    assert before["rates"][0] == 10.0 and before["rates"][1:] == [None] * 11 and before["rate"] == 10.0


def test_savings_rate_card_lets_you_choose_the_years(client, db):
    _year(db)
    db.session.add(make_tx(date=date(2025, 1, 10), category="Stipendio", type="income", amount=1000))
    db.session.commit()
    html = client.get("/dashboard?view=time&year=2026").get_data(as_text=True)
    assert 'id="savingsChart"' in html and 'data-year="2026"' in html and 'data-year="2025"' in html
    assert "56%" in html and "mfp-savings-years" in html
    client.post("/settings/save", data={"dashboard_net": "on"})
    html = client.get("/dashboard?view=time&year=2026").get_data(as_text=True)
    assert 'id="savingsChart"' not in html


def test_sankey_shows_the_money_put_into_securities(app, db):
    from app.models.wealth import Holding
    _year(db)  # 2.500 in, 1.100 out
    etf = Holding(name="ETF", asset_class="ETF", quantity=10, avg_price=100, opening_quantity=0, opening_price=0)
    db.session.add(etf)
    db.session.flush()
    buy = make_tx(date=date(2026, 3, 1), type="transfer", category="Investimenti", amount=1000, holding_id=etf.id,
                  units=10, unit_price=100)
    db.session.add(buy)
    db.session.flush()
    db.session.add(make_tx(date=date(2026, 3, 1), category="Commissioni", amount=5, fee_for_id=buy.id))
    db.session.commit()
    with app.test_request_context():
        flow = sankey.flow(*YEAR)
    right = [(n["label"], n["amount"]) for n in flow["expenses"]]
    assert right == [("Casa", 800.0), ("Alimentari", 300.0), ("Investimenti", 1005.0), ("Risparmio", 395.0)]
    assert flow["expenses"][2]["kind"] == "invest" and flow["invested"] == 1005.0
    assert sankey.invested(*YEAR) == 1005.0


def test_sankey_compares_with_the_month_before(app, db):
    db.session.add_all([
        make_tx(date=date(2026, 2, 3), category="Stipendio", type="income", amount=2000),
        make_tx(date=date(2026, 2, 4), category="Casa", amount=500),
        make_tx(date=date(2026, 3, 3), category="Stipendio", type="income", amount=2100),
        make_tx(date=date(2026, 3, 4), category="Casa", amount=900),
    ])
    db.session.commit()
    with app.test_request_context():
        flow = sankey.flow(date(2026, 3, 1), date(2026, 4, 1))
        assert flow["previous"] == {"income": 2000.0, "spent": 500.0, "invested": 0.0, "saved": 1500.0, "rate": 75.0}
        assert sankey.figures(date(2026, 1, 1), date(2026, 2, 1))["rate"] is None  # nothing came in


def test_the_sankey_card_has_the_totals_row_and_an_empty_month_is_a_sketch(client, db):
    # an empty month (always today's, UI-83) is a sketch
    empty = client.get("/dashboard?view=month").get_data(as_text=True)
    assert 'class="sankey-box"' not in empty and "Il flusso si disegna appena il mese ha entrate o uscite." in empty
    first = date.today().replace(day=1)
    db.session.add_all([make_tx(date=first, category="Stipendio", type="income", amount=1000),
                        make_tx(date=first, category="Casa", amount=400)])
    db.session.commit()
    html = client.get("/dashboard?view=month&year=2024&part=M03").get_data(as_text=True)  # the period does not count
    summary = html.split('class="card-header-sub sankey-summary">', 1)[1].split("</div>", 1)[0]
    assert "Entrate" in summary and "Uscite" in summary and "Risparmio" in summary and "60 %" in summary
    assert "data-texts=" in html and 'class="sankey-legend sr-only"' in html
