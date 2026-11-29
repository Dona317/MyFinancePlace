"""F20i: goals projected with a monthly saving and a return; the retirement / FIRE Monte Carlo."""
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.wealth import Goal
from app.services import planning, settings_store
from app.services.planning import Retirement
from tests.conftest import make_tx

TODAY = date(2026, 10, 13)


def test_money_maths():
    assert planning.future_value(1000, 100, 0, 12) == 2200
    assert round(planning.future_value(1000, 0, 12.6825, 12), 2) == 1126.83
    assert planning.months_to(1000, 1000, 0, 0) == 0
    assert planning.months_to(2200, 1000, 100, 0) == 12
    assert planning.months_to(10**9, 0, 0, 0) is None
    assert planning.required_monthly(2200, 1000, 0, 12) == 100
    assert planning.required_monthly(500, 1000, 3, 12) == 0.0
    assert planning.required_monthly(1500, 1000, 0, 0) == 500
    need = planning.required_monthly(10000, 0, 5, 60)
    assert round(planning.future_value(0, need, 5, 60), 2) == 10000


def test_goal_plan_and_sync(app, db):
    saving = Account(name="Deposito", kind="savings", opening_balance=Decimal("3000"))
    db.session.add(saving)
    db.session.flush()
    goal = Goal(name="Auto", target_amount=Decimal("6000"), saved_amount=0, target_date=date(2027, 10, 1),
                account_id=saving.id, monthly_contribution=Decimal("250"), expected_return=Decimal("0"))
    db.session.add_all([goal, make_tx(description="Prelievo", amount=Decimal("500"), account_id=saving.id)])
    db.session.commit()
    with app.test_request_context():
        planning.sync([goal])
        plan = planning.goal_plan(goal, TODAY)
    assert goal.saved_amount == Decimal("2500.00")
    assert plan.months_left == 12 and plan.needed == round(3500 / 12, 2)
    assert plan.reached_on == date(2027, 12, 13)  # 14 months of 250 €
    assert [r for r, _d in plan.scenarios] == [-2.0, 0.0, 2.0]
    assert plan.scenarios[2][1] <= plan.scenarios[1][1] <= plan.scenarios[0][1]
    open_ended = Goal(name="Casa", target_amount=Decimal("50000"), saved_amount=Decimal("1000"))
    assert planning.goal_plan(open_ended, TODAY).needed is None
    assert planning.goal_plan(open_ended, TODAY).reached_on is None  # nothing put aside: never


def test_retirement_simulation():
    plan = Retirement(age=40, retire_at=60, horizon=90, wealth=200000, yearly_saving=20000, expenses=30000,
                      pension=12000, expected_return=6, volatility=12, inflation=2, withdrawal_rate=4)
    result = planning.simulate(plan, runs=300)
    assert result["ages"][0] == 40 and result["ages"][-1] == 90 and len(result["p50"]) == 51
    assert 0 <= result["success"] <= 100 and result["p10"][20] <= result["p50"][20] <= result["p90"][20]
    assert result["gap"] == 18000 and result["needed"] == 450000
    assert result["sustainable"] == round(result["median_at_retirement"] * 0.04, 0)
    assert result["fire_age"] is not None and result["fire_age"] <= 60
    assert planning.simulate(plan, runs=300) == result  # same seed, same answer
    broke = Retirement(age=60, retire_at=61, horizon=95, wealth=50000, expenses=40000, volatility=0)
    poor = planning.simulate(broke, runs=50)
    assert poor["success"] == 0 and poor["first_broke"] is not None and poor["fire_age"] is None
    with pytest.raises(ValueError, match="in ordine"):
        planning.simulate(Retirement(age=70, retire_at=65))
    with pytest.raises(ValueError, match="negativi"):
        Retirement(wealth=-1).check()


def test_suggested_and_saved(app, db):
    db.session.add_all([Account(name="Corrente", kind="current", opening_balance=Decimal("20000")),
                        make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("30000"),
                                date=date(2026, 6, 1)),
                        make_tx(description="Spese", amount=Decimal("18000"), category="Altro", date=date(2026, 6, 2))])
    db.session.commit()
    with app.test_request_context():
        suggested = planning.suggested(TODAY)
        # P9: the saving pace of the app — the archive covers four complete months (June to September), so a year
        # of it is three times their figures
        assert (suggested.wealth, suggested.expenses, suggested.yearly_saving) == (32000, 54000, 36000)
        assert planning.load() == suggested_without_today(app)
        planning.save(Retirement(age=45, wealth=1))
        db.session.commit()
        assert planning.load().age == 45


def suggested_without_today(app):
    return planning.suggested()


def test_pages(client, db):
    page = client.get("/forecast/retirement").get_data(as_text=True)
    assert "Probabilità di successo" in page and "retirementChart" in page
    page = client.post("/forecast/retirement", data={"age": "50", "retire_at": "67", "horizon": "95", "wealth": "300000",
                                                    "expenses": "25000", "pension": "15000"}, follow_redirects=True)
    assert "Simulazione aggiornata." in page.get_data(as_text=True)
    assert planning.load().age == 50
    page = client.post("/forecast/retirement", data={"age": "80"}, follow_redirects=True).get_data(as_text=True)
    assert "in ordine" in page and planning.load().age == 50
    client.post("/forecast/retirement", data={"reset": "1"})
    assert planning.load().age == 40
    assert "Pensione e FIRE" in client.get("/forecast/").get_data(as_text=True)


def test_goal_pages(client, db):
    saving = Account(name="Deposito", kind="savings", opening_balance=Decimal("1200"))
    db.session.add(saving)
    db.session.commit()
    form = {"name": "Viaggio", "target_amount": "3000", "saved_amount": "0", "target_date": "2027-06-01",
            "account_id": str(saving.id), "monthly_contribution": "150", "expected_return": "2"}
    client.post("/lifestyle/goals/new", data=form)
    goal = Goal.query.one()
    assert (goal.account_id, goal.monthly_contribution, goal.expected_return) == (saving.id, Decimal(150), Decimal(2))
    page = client.get("/lifestyle/goals").get_data(as_text=True)
    assert "Segue il saldo del conto" in page and "Con € 150,00 al mese lo raggiungi" in page
    db.session.refresh(goal)
    assert goal.saved_amount == Decimal("1200.00")
    page = client.post("/lifestyle/goals/new", data={**form, "expected_return": "50"}).get_data(as_text=True)
    assert "Rendimento atteso" in page


GLIDE = Retirement(age=40, retire_at=60, horizon=90, wealth=200000, yearly_saving=20000, expenses=30000, pension=12000,
                   expected_return=6, volatility=12, inflation=2, withdrawal_rate=4, bonds_at_retirement=20,
                   bonds_at_horizon=50)


def test_compare_false_skips_the_run_without_the_glide_path():
    """Round 1 (GRAFICI_IN_ARRIVO): the dashboard needs only the plan — the glide path stays, the comparison goes."""
    full = planning.simulate(GLIDE, runs=200)
    plain = planning.simulate(GLIDE, runs=200, compare=False)
    assert "without" in full and "bonds" in full
    assert "without" not in plain and "bonds" not in plain
    assert plain["success"] == full["success"] and plain["p50"] == full["p50"] and plain["p25"] == full["p25"]
    assert planning.simulate(GLIDE, runs=200, glide=False)["p50"] != plain["p50"]  # glide=False drops the glide path


def test_the_fan_percentiles_are_in_order():
    result = planning.simulate(GLIDE, runs=200, compare=False)
    for i in range(len(result["ages"])):
        assert result["p10"][i] <= result["p25"][i] <= result["p50"][i] <= result["p75"][i] <= result["p90"][i]
    assert result["ages"][result["retire_index"]] == result["retire_at"] == 60
    assert result["median_at_retirement"] == result["p50"][result["retire_index"]]


def test_a_pension_covering_the_spending_needs_nothing():
    covered = Retirement(age=50, retire_at=67, horizon=90, wealth=10000, expenses=20000, pension=24000)
    result = planning.simulate(covered, runs=50)
    assert result["gap"] == 0 and result["needed"] == 0 and result["fire_age"] is None and result["success"] == 100


def test_the_saved_plan_and_its_day(app, db):
    with app.test_request_context():
        assert planning.saved() is None  # nothing saved: no plan, only the suggested figures
        planning.save(Retirement(age=45, retire_at=67, wealth=1000), date(2026, 9, 30))
        db.session.commit()
        plan, on = planning.saved()
        assert (plan.age, plan.retire_at, on) == (45, 67, date(2026, 9, 30)) and planning.load() == plan
        settings_store.set_json(planning.RETIREMENT_KEY, {"age": 50, "retire_at": 60})  # saved before the day was kept
        assert planning.saved() == (Retirement(age=50, retire_at=60), None)
        settings_store.set_json(planning.RETIREMENT_KEY, {"age": 50, "saved_on": "not a day"})
        assert planning.saved()[1] is None


def test_the_dashboard_fan_is_the_saved_plan(app, db, monkeypatch):
    """dashboard_charts.retirement_fan: the same figures as the Pensione page (same seed); «unset» without a saved
    plan, «invalid» / «empty» for a plan that cannot be drawn, None with Previsioni not allowed; safe for |tojson."""
    import json

    from app.services import dashboard_charts, sections

    plan = Retirement(age=42, retire_at=67, horizon=95, wealth=60000, yearly_saving=9000, expenses=30000, pension=16000)
    with app.test_request_context():
        assert dashboard_charts.retirement_fan(TODAY) == {"state": "unset"}
        planning.save(plan, date(2026, 9, 30))
        db.session.commit()
        fan = dashboard_charts.retirement_fan(TODAY)
        page = planning.simulate(plan)
        assert fan["state"] == "ok" and fan["saved_on"] == "30/09/2026" and fan["horizon"] == 95
        assert all(fan[key] == page[key] for key in dashboard_charts.FAN_KEYS)
        json.dumps(fan)  # only numbers and strings: no dates (P3)
        settings_store.set_json(planning.RETIREMENT_KEY, {"age": 70, "retire_at": 65})
        assert dashboard_charts.retirement_fan(TODAY) == {"state": "invalid"}
        settings_store.set_json(planning.RETIREMENT_KEY, {"age": 40, "retire_at": 65})
        assert dashboard_charts.retirement_fan(TODAY) == {"state": "empty"}
        monkeypatch.setattr(sections, "blocked", lambda key, user=None: key == "forecast")
        assert dashboard_charts.retirement_fan(TODAY) is None


def test_the_pension_page_draws_the_fan(client, db):
    with client.application.test_request_context():
        planning.save(Retirement(age=42, retire_at=67, wealth=60000, yearly_saving=9000, expenses=30000, pension=16000))
        db.session.commit()
    page = client.get("/forecast/retirement").get_data(as_text=True)
    assert 'id="retirementChart"' in page and '"25% migliore"' in page and '"Quanto serve"' in page
    assert "retire_index" in page and "dal 25% al 75%" in page


# ── Goals: when each gets there (GRAFICI_IN_ARRIVO, round 2) ───────────────────

def _goal(name="Bici", target="5000", saved="1000", monthly="400", due=date(2027, 12, 1), **extra) -> Goal:
    return Goal(name=name, target_amount=Decimal(target), saved_amount=Decimal(saved), target_date=due,
                monthly_contribution=Decimal(monthly) if monthly else None, expected_return=Decimal("0"),
                created_at=date(2026, 1, 1), **extra)


def _rows(app):
    with app.test_request_context():
        return {r["name"]: r for r in planning.goals_eta(TODAY)["rows"]}


def test_goals_eta_on_time_and_late(app, db):
    db.session.add_all([_goal(), _goal(name="Moto", due=date(2027, 5, 1))])
    db.session.commit()
    rows = _rows(app)
    on_time, late = rows["Bici"], rows["Moto"]
    # 1.000 of 5.000 with 400 € a month at 0 %: ten months, by 08/2027 — before 12/2027
    assert (on_time["state"], on_time["months"], on_time["eta"], on_time["due"]) == ("on_time", 10, "08/2027", "12/2027")
    assert on_time["needed"] == round(4000 / 14, 2) and on_time["pct"] == 20.0 and on_time["pace_source"] == "set"
    assert on_time["mark"] == round(285 / 699 * 100, 1)  # 13/10 is 285 days into the 699 from 1/1/2026 to 1/12/2027
    # by 05/2027 it would take 4.000 € in 7 months; at 400 € it gets there three months late
    assert (late["state"], late["late_months"], late["needed"]) == ("late", 3, round(4000 / 7, 2))
    with app.test_request_context():
        eta = planning.goals_eta(TODAY)
    assert (eta["on_time_count"], eta["dated_count"], eta["late_count"], eta["late_names"]) == (1, 2, 1, ["Moto"])
    assert (eta["saved_total"], eta["target_total"]) == (2000, 10000)


def test_goals_eta_pace_from_the_account_and_without_pace(app, db):
    grows, shrinks = Account(name="Deposito", kind="savings", opening_balance=1000), Account(name="Conto", kind="current")
    db.session.add_all([grows, shrinks])
    db.session.flush()
    db.session.add_all([
        make_tx(description="Risparmio", type="income", amount=Decimal("600"), date=date(2026, 7, 1), account_id=grows.id),
        make_tx(description="Spesa", amount=Decimal("300"), date=date(2026, 7, 1), account_id=shrinks.id),
        _goal(name="Casa", target="2600", saved="0", monthly=None, due=None, account_id=grows.id),
        _goal(name="Viaggio", target="2000", saved="0", monthly=None, due=None, account_id=shrinks.id),
        _goal(name="Sogno", target="2000", saved="100", monthly=None, due=None),
    ])
    db.session.commit()
    rows = _rows(app)
    # the account went from 1.000 to 1.600 € in the last six months: 100 € a month, 10 months to 2.600
    assert (rows["Casa"]["pace"], rows["Casa"]["pace_source"], rows["Casa"]["present"]) == (100.0, "account", 1600.0)
    assert (rows["Casa"]["state"], rows["Casa"]["eta"]) == ("no_date", "08/2027")
    assert rows["Viaggio"]["state"] == rows["Sogno"]["state"] == "no_pace"  # an account that shrank, nothing set
    assert rows["Viaggio"]["eta"] is None and rows["Viaggio"]["present"] == 0


def test_goals_eta_reads_without_writing(app, db):
    saving = Account(name="Deposito", kind="savings", opening_balance=Decimal("1600"))
    db.session.add(saving)
    db.session.flush()
    goal = _goal(name="Casa", target="5000", saved="0", account_id=saving.id)
    db.session.add(goal)
    db.session.commit()
    with app.test_request_context():
        eta = planning.goals_eta(TODAY)
        assert not db.session.dirty and not db.session.new
    assert eta["rows"][0]["present"] == 1600 and db.session.get(Goal, goal.id).saved_amount == 0
    with app.test_request_context():  # sync (the Obiettivi page) still writes what the account holds
        planning.sync([goal])
    assert goal.saved_amount == Decimal("1600")


def test_goals_eta_order_and_limit(app, db):
    db.session.add_all([
        _goal(name="Auto", due=date(2028, 6, 1)),
        _goal(name="Vecchio", due=date(2026, 1, 31)),  # its date is gone
        _goal(name="Fondo d'emergenza", monthly="100", due=None),
        _goal(name="Moto", due=date(2027, 5, 1)),  # late
        _goal(name="Tablet", due=date(2027, 11, 1)),
        _goal(name="Bici", due=date(2027, 12, 1)),
        _goal(name="Libri", due=None),
        _goal(name="Divano", target="1000", saved="1000"),  # reached
    ])
    db.session.commit()
    with app.test_request_context():
        eta = planning.goals_eta(TODAY)
    assert [r["name"] for r in eta["rows"]] == ["Fondo d'emergenza", "Vecchio", "Moto", "Tablet", "Bici"]
    assert eta["rows"][0]["emergency"] and eta["rows"][1]["state"] == "expired" and eta["rows"][1]["needed"] is None
    assert (eta["more"], eta["active_count"], eta["completed_count"], eta["count"]) == (2, 7, 1, 8)


def test_goals_eta_two_goals_on_one_account(app, db):
    import json

    saving = Account(name="Deposito", kind="savings", opening_balance=Decimal("500"))
    db.session.add(saving)
    db.session.flush()
    db.session.add_all([_goal(name="A", due=None, account_id=saving.id), _goal(name="B", due=None, account_id=saving.id)])
    db.session.commit()
    with app.test_request_context():
        eta = planning.goals_eta(TODAY)
        nothing = Goal.query.delete()
        empty = planning.goals_eta(TODAY)
    assert eta["shared"] == [["A", "B"]] and nothing == 2
    assert json.loads(json.dumps(eta)) == eta  # P3: only numbers and strings
    assert (empty["rows"], empty["count"], empty["dated_count"]) == ([], 0, 0)


# ── P10: the net worth in 10 years ─────────────────────────────────────────────

def test_the_projection_of_the_saving_alone():
    """Nothing today, 1.000 € a month all invested at a real return of 0 %: 120.000 € in 10 years."""
    path = planning.project(planning.Start(), 1000, 1.0, 2, 2)
    assert len(path) == 121 and path[0] == 0 and path[-1] == pytest.approx(120000)
    # in cash, without inflation, the same
    assert planning.project(planning.Start(), 1000, 0.0, 0, 0)[-1] == pytest.approx(120000)


def test_the_projection_of_the_investments_is_future_value():
    path = planning.project(planning.Start(invested=10000), 500, 1.0, 5, 2)
    real = ((1.05 / 1.02) - 1) * 100
    assert path[-1] == pytest.approx(planning.future_value(10000, 500, real, 120))
    low, high = (planning.project(planning.Start(invested=10000), 500, 1.0, r, 2)[-1] for r in (3, 7))
    assert low < path[-1] < high


def test_a_debt_repaid_gives_its_installment_back():
    """Decision H: the installment of a debt repaid is saved from the month after."""
    debt = {"path": [2000, 1000, 0], "installment": 1050, "account": False}
    path = planning.project(planning.Start(debts=[debt]), 500, 0.0, 0, 0, months=5)
    steps = [round(b - a, 2) for a, b in zip(path, path[1:])]
    assert path[0] == -2000 and steps[:2] == [1500, 1500]  # the saving and the capital repaid
    assert steps[2:] == [1550, 1550, 1550]  # then the saving and the whole installment: the slope grows


def test_a_loan_account_takes_its_capital_out_of_the_cash():
    """F34: the capital of the installment is a giroconto, not in the saving: the net worth grows by the saving."""
    debt = {"path": [2000, 1000, 0], "installment": 1000, "account": True}
    path = planning.project(planning.Start(liquid=3000, debts=[debt]), 500, 0.0, 0, 0, months=4)
    assert path == [1000, 1500, 2000, 2500, 3000]


def test_the_retirement_within_the_ten_years():
    path = planning.project(planning.Start(invested=100000), 1000, 1.0, 2, 2, months=24, retire_month=12,
                            retire_saving=-2000)
    assert path[12] == pytest.approx(112000) and path[24] == pytest.approx(88000)


def test_a_saving_below_zero_sells_the_investments_when_the_cash_is_gone():
    path = planning.project(planning.Start(liquid=1000, invested=10000), -500, 0.5, 0, 0, months=24)
    assert path[10] == pytest.approx(6000) and path[22] == pytest.approx(0)
    assert path[24] == pytest.approx(-1000)  # nothing left to sell: the cash goes below zero
    # with a return, selling the investments only when the cash is gone keeps them growing longer
    growing = planning.project(planning.Start(liquid=1000, invested=10000), -500, 0.5, 12, 0, months=2)
    assert growing[2] == pytest.approx(1000 - 1000 + 10000 * (1.12 ** (2 / 12)))


def test_net_worth_path_needs_three_complete_months(app, db):
    with app.test_request_context():
        assert planning.net_worth_path(TODAY) == {"empty": "few"}


@pytest.fixture()
def six_months(db):
    bank = Account(name="Corrente", kind="current", opening_balance=Decimal("10000"))
    db.session.add(bank)
    db.session.flush()
    for month in range(4, 10):  # April to September 2026
        db.session.add_all([
            make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("3000"),
                    date=date(2026, month, 5), account_id=bank.id),
            make_tx(description="Spese", amount=Decimal("2000"), category="Altro", date=date(2026, month, 9),
                    account_id=bank.id),
        ])
    db.session.commit()


def test_net_worth_path_from_the_balance_sheet(app, db, six_months):
    import json

    from app.services import wealth

    with app.test_request_context():
        p = planning.net_worth_path(TODAY)
        sheet = wealth.balance_sheet(TODAY)
    assert json.loads(json.dumps(p)) == p  # P3: only numbers and strings
    assert p["today"] == sheet["net_worth"] == 16000  # the point «Oggi» is the card's figure
    assert p["labels"][0] == "Oggi" and len(p["labels"]) == 11 and p["labels"][-1] == "2036"  # no year before 2026
    assert p["past"][0] == p["central"][0] == 16000 and p["past"][1] is None and p["central"][1] is not None
    assert p["monthly_saving"] == 1000 and p["invested_share"] == 0 and (p["rate"], p["inflation"]) == (5.0, 2.0)
    assert not p["plan_saved"] and p["retire_year"] is None and p["debt_free_year"] is None
    # nothing invested: the band of the return is closed; the cash at 0 % loses the inflation (decision H)
    assert p["end_low"] == p["end"] == p["end_high"]
    assert p["end"] == pytest.approx(planning.future_value(16000, 1000, (1 / 1.02 - 1) * 100, 120), abs=1)


def test_net_worth_path_with_the_saved_plan(app, db, six_months):
    with app.test_request_context():
        planning.save(Retirement(age=60, retire_at=65, horizon=90, wealth=16000, expenses=30000, pension=18000,
                                 expected_return=4, inflation=1), TODAY)
        db.session.commit()
        p = planning.net_worth_path(TODAY)
    assert p["plan_saved"] and (p["rate"], p["inflation"]) == (4.0, 1.0)
    assert p["retire_year"] == 2031  # 60 months from October 2026
    after = [b - a for a, b in zip(p["central"][6:], p["central"][7:])]
    assert all(step < 0 for step in after)  # from the retirement it spends 1.000 € a month more than the pension
