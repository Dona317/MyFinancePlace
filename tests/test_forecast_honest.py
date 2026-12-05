"""«Previsione onesta» (UI-90, 4 Dec 2026): the forecast reads the movements of the analyses and starts from today's
liquid money, does not project the one-offs, draws an empirical band that stays bounded, says why when it cannot be
trusted (few, stale, irregular); the big expenses count each commitment once and no ordinary monthly installment; the
saving pace leaves the one-offs out too."""
import json
import re
from datetime import date
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.category import Category
from app.models.wealth import Debt, InsurancePolicy
from app.services import accounts, analytics, dashboard_charts, deadlines, forecast, one_offs, splits, wealth
from app.services.periods import add_months, first_of_month
from tests.conftest import make_tx

TODAY = date(2026, 9, 15)


def tx(d, description, amount, type="expense", category="Altro", **kw):
    return make_tx(date=d, description=description, amount=amount, type=type, category=category, **kw)


def steady(months=range(1, 9), income=2000, spending=1500):
    """A salary and the groceries of each month (Jan–Aug 2026), nothing flagged recurring."""
    rows = []
    for m in months:
        rows.append(tx(date(2026, m, 27), "Stipendio ACME", income, type="income", category="Stipendio"))
        rows.append(tx(date(2026, m, 10), "Esselunga", spending, category="Alimentari"))
    return rows


def _block(page: str, widget: str) -> str:
    found = re.search(rf'<section class="fc-widget" data-widget="{widget}".*?</section>', page, re.S)
    return found.group(0) if found else ""


# ── One-offs ───────────────────────────────────────────────────────────────────

def test_a_one_off_income_is_listed_not_projected():
    rows = steady() + [tx(date(2026, 8, 20), "Premio di produzione", 6000, type="income", category="Bonus")]
    fc = forecast.build(rows, "media", 6, 12, TODAY)
    assert fc.state == "ok"
    assert [(o.description, o.amount, o.signed) for o in fc.one_offs] == [("Premio di produzione", 6000, 6000)]
    assert fc.next_month["income"] == 2000 and fc.next_month["expenses"] == 1500
    # the run-rate stays 500 a month: twelve months later the balance has not grown by 12 × 1000 more
    assert fc.final_balance == pytest.approx(fc.months[0]["balance"] + 12 * 500)
    # every method, the trend and the seasonal one included, forecasts from the trimmed months
    trend = forecast.build(rows, "trend", 6, 12, TODAY)
    assert trend.next_month["income"] == 2000


def test_only_the_excess_of_an_unusual_month_is_taken_out():
    """A fee of 5,000 in a category that makes 1,000 a month: 4,000 are a one-off, 1,000 stay in."""
    rows = [tx(date(2026, m, 20), "Compensi", 5000 if m == 8 else 1000, type="income", category="Freelance")
            for m in range(1, 9)]
    found = one_offs.find(rows, range(2026 * 12 + 0, 2026 * 12 + 8))
    assert [(o.amount, o.value) for o in found] == [(4000, 5000)]
    assert found[0].as_dict() == {"day": date(2026, 8, 20), "description": "Compensi", "category": "Freelance",
                                  "amount": 5000}
    assert one_offs.by_month(found) == {(2026 * 12 + 7, "income"): 4000}


def test_what_is_not_a_one_off():
    months = range(2026 * 12, 2026 * 12 + 8)
    # a pattern (high one month in three) is not a one-off
    quarterly = [tx(date(2026, m, 5), "Condominio", 1500, category="Casa") for m in (1, 4, 7)]
    assert one_offs.find(quarterly, months) == []
    # a month made of small movements: none of them is a one-off by itself
    small = [tx(date(2026, 8, d), "Ristorante", 400, category="Svago") for d in range(1, 8)]
    assert one_offs.find(small, months) == []
    # under the floor of 1,000 €
    assert one_offs.find([tx(date(2026, 8, 5), "Dentista", 900, category="Salute")], months) == []
    # a recurring movement never is
    assert one_offs.find([tx(date(2026, 8, 5), "Assicurazione", 5000, is_recurring=True)], months) == []
    # with fewer than six months there is no «usual»
    assert one_offs.find([tx(date(2026, 8, 5), "Auto", 9000)], range(2026 * 12 + 3, 2026 * 12 + 8)) == []
    assert one_offs.mad([]) == 0 and one_offs.limit([0, 0, 0]) == one_offs.FLOOR


def test_the_saving_pace_leaves_the_one_offs_out(db):
    today = date(2026, 10, 13)
    db.session.add_all(steady(range(1, 10)) + [tx(date(2026, 9, 3), "Auto usata", 9000, category="Auto")])
    db.session.commit()
    pace = analytics.saving_pace(today)
    assert pace["months"] == 9 and pace["one_off_expenses"] == 9000 and pace["one_off_income"] == 0
    assert pace["monthly"] == 500 and pace["expenses"] == 9 * 1500


# ── The movements and the start ────────────────────────────────────────────────

@pytest.fixture()
def archive(db):
    """A current account with 5,000 at the start and eight complete months of salary and groceries before this one."""
    bank = Account(name="Corrente", kind="current", opening_balance=Decimal("5000"))
    db.session.add(bank)
    db.session.flush()
    first = first_of_month(date.today())
    for k in range(1, 9):
        month = add_months(first, -k)
        db.session.add_all([
            make_tx(description="Stipendio", type="income", category="Stipendio", amount=Decimal("2500"),
                    date=month.replace(day=27), account_id=bank.id),
            make_tx(description="Spesa", amount=Decimal("1700") + k, category="Alimentari", date=month.replace(day=10),
                    account_id=bank.id),
        ])
    db.session.commit()
    return bank


def test_a_reconciliation_is_ignored_and_the_start_is_the_liquid_money(app, db, archive):
    last = add_months(first_of_month(date.today()), -1).replace(day=28)
    with app.test_request_context():
        db.session.add(make_tx(description="Riconciliazione: saldo letto sul conto", type="income", amount=Decimal("15108.63"),
                               category=accounts.reconciliation_category(), date=last, account_id=archive.id))
        db.session.commit()
        fc = forecast.load("trend", 6, 12, "media")
        cash = round(float(wealth.cash_balance(date.today())), 2)
    assert fc.state == "ok" and fc.one_offs == []
    assert fc.balance_now == cash  # today's liquid money: the opening balance and the reconciliation are in it
    assert fc.next_month["income"] == 2500  # the reconciliation is not an income to repeat
    assert fc.final_balance < cash + 13 * 1000


# ── The band ───────────────────────────────────────────────────────────────────

def test_the_band_is_empirical_and_stays_bounded():
    spending = [1000, 3000, 1500, 2500, 1200, 2800, 1100, 2900]
    rows = [tx(date(2026, m, 27), "Stipendio", 3000, type="income", category="Stipendio") for m in range(1, 9)]
    rows += [tx(date(2026, m, 10), "Spese", s, category="Varie") for m, s in zip(range(1, 9), spending)]
    fc = forecast.build(rows, "media", 6, 24, TODAY)
    assert fc.state == "ok" and fc.sigma > 0
    halves = [row["balance_high"] - row["balance"] for row in fc.months]
    assert all(row["balance_low"] <= row["balance"] <= row["balance_high"] for row in fc.months)
    # nothing recorded in September yet: the whole month is still to come, then one more month at a time
    assert halves == sorted(halves) and halves[1] == pytest.approx(forecast.Z_80 * fc.sigma * 2 ** 0.5, abs=0.02)
    assert max(halves) <= fc.band_cap + 0.01 and fc.band_cap == pytest.approx(6 * sum(spending) / 8)
    # the trend and the seasonal method never widen it: the same band with any method
    for method in ("trend", "stagionale"):
        other = forecast.build(rows, method, 6, 24, TODAY)
        assert [r["balance_high"] - r["balance"] for r in other.months] == pytest.approx(halves, abs=0.02)
    # the scenarios read its edges
    prudent = forecast.apply_scenario(forecast.build(rows, "media", 6, 24, TODAY), "prudent")
    assert [r["balance"] for r in prudent.months] == [r["balance_low"] for r in fc.months]
    assert all(r["net"] == pytest.approx(r["income"] - r["expenses"], abs=0.02) for r in prudent.months)
    optimistic = forecast.apply_scenario(forecast.build(rows, "media", 6, 24, TODAY), "optimistic")
    assert optimistic.final_balance == fc.months[-1]["balance_high"]


def test_the_band_is_capped_at_six_months_of_expenses():
    rows = [tx(date(2026, m, 27), "Compensi", 5000 if m % 2 else 0, type="income", category="Freelance")
            for m in range(1, 9) if m % 2]
    rows += [tx(date(2026, m, 10), "Spese", 100, category="Varie") for m in range(1, 9)]
    rows += [tx(date(2026, 9, 2), "Spese", 100, category="Varie")]
    fc = forecast.build(rows, "media", 6, 12, TODAY)
    assert fc.band_cap == 600
    assert fc.months[-1]["balance_high"] - fc.months[-1]["balance"] == pytest.approx(600)


def test_the_trend_and_the_seasonal_factor_do_not_explode():
    assert forecast.predict("trend", [100, 200, 300, 400], 13, 4)[-1] == 700  # the window's range once more, no further
    year = [100] * 12
    assert forecast.predict("stagionale", year + [1000] * 3, 1, 3) == [200]   # factor 10 kept at 2
    assert forecast.predict("stagionale", year + [10] * 3, 1, 3) == [50]      # factor 0.1 kept at 0.5


# ── Guards ─────────────────────────────────────────────────────────────────────

def test_few_months_say_so(app):
    fc = forecast.build(steady(range(4, 9)), "media", 6, 12, TODAY)
    assert fc.history_months == 5 and fc.state == "few" and not fc.ok
    with app.test_request_context():
        assert "Servono almeno 6 mesi completi" in forecast.state_message(fc)


def test_movements_that_stop_say_so(app):
    fc = forecast.build(steady(range(1, 7)), "media", 6, 12, TODAY)  # the last one on 27 June, 80 days ago
    assert fc.state == "stale" and fc.last_movement == date(2026, 6, 27)
    with app.test_request_context():
        assert forecast.state_message(fc) == ("I movimenti si fermano al 27/06/2026: importa gli estratti per vedere "
                                              "la previsione.")
        assert forecast.state_message(forecast.build(steady(), "media", 6, 12, TODAY)) is None


def test_irregular_months_project_only_the_scheduled_part(app):
    """Nets of +1000, +1000, −1000, −1000, 0, 0: the spread is more than twice the average |net|."""
    income = [2500, 2500, 500, 500, 1500, 1500]
    rows = [tx(date(2026, m, 27), "Compensi", a, type="income", category="Freelance") for m, a in zip(range(3, 9), income)]
    rows += [tx(date(2026, m, 10), "Spesa", 1000, category="Alimentari") for m in range(3, 9)]
    rows += [tx(date(2026, m, 1), "Affitto", 500, category="Casa") for m in range(3, 9)]
    rows[-1].is_recurring, rows[-1].recurrence = True, "monthly"
    fc = forecast.build(rows, "media", 6, 6, TODAY)
    assert fc.state == "irregular"
    assert (fc.next_month["income"], fc.next_month["expenses"]) == (0, 500)  # the rent only
    assert all(r["balance_low"] == r["balance"] == r["balance_high"] for r in fc.months)
    assert {m["key"] for m in fc.methods} == set(forecast.METHODS)  # the comparison is still there
    with app.test_request_context():
        assert "solo le ricorrenti programmate" in forecast.state_message(fc)


def test_the_dashboard_block_and_the_line_under_the_cards_follow_the_state(client, db, archive):
    page = client.get("/dashboard?view=future").get_data(as_text=True)
    block = _block(page, "future_balance")
    assert 'id="futureBalanceChart"' in block and "8 mesi su 10" in block and "ghost-card" not in block
    extra = json.loads(re.search(r"const extra = (\{.*?\});\n", page).group(1))
    fb = extra["future_balance"]
    assert fb["state"] == "ok" and fb["band"] and fb["low"][-1] <= fb["end"] <= fb["high"][-1]
    assert fb["start"] == pytest.approx(5000 + 8 * 2500 - sum(1700 + k for k in range(1, 9)))
    assert "kpi-forecast" in client.get("/dashboard").get_data(as_text=True)


def test_the_dashboard_block_says_why_without_numbers(app, client, db):
    block = _block(client.get("/dashboard?view=future").get_data(as_text=True), "future_balance")
    assert "ghost-card" in block and "Servono almeno 6 mesi completi" in block
    old = first_of_month(date.today())
    db.session.add_all([make_tx(description="Spesa", amount=100, date=add_months(old, -k).replace(day=5))
                        for k in range(4, 12)])
    db.session.commit()
    block = _block(client.get("/dashboard?view=future").get_data(as_text=True), "future_balance")
    assert "I movimenti si fermano al" in block and "importa gli estratti" in block and "futureBalanceChart" not in block
    assert "kpi-forecast" not in client.get("/dashboard").get_data(as_text=True)
    with app.test_request_context():
        assert dashboard_charts.future_balance(date.today())["state"] == "stale"


def test_the_forecast_page_warns_and_lists_the_one_offs(client, db, archive):
    last = add_months(first_of_month(date.today()), -1).replace(day=20)
    db.session.add(make_tx(description="Premio", type="income", category="Bonus", amount=Decimal("6000"), date=last,
                           account_id=archive.id))
    db.session.commit()
    html = client.get("/forecast/").get_data(as_text=True)
    assert "Una tantum non proiettate:" in html and "Premio" in html
    assert "Servono almeno 6 mesi" not in html and "I movimenti si fermano" not in html


def test_the_forecast_page_says_when_the_movements_stop(client, db):
    old = first_of_month(date.today())
    db.session.add_all([make_tx(description="Spesa", amount=100, date=add_months(old, -k).replace(day=5))
                        for k in range(4, 12)])
    db.session.commit()
    html = client.get("/forecast/").get_data(as_text=True)
    assert "alert-warning" in html and "I movimenti si fermano al" in html


# ── Big expenses ───────────────────────────────────────────────────────────────

def _due(day, kind, title, amount, **kw):
    return deadlines.Deadline(day, kind, title, amount=Decimal(str(amount)), **kw)


def test_big_expenses_count_each_commitment_once_and_no_monthly_installment():
    items = []
    for m in range(1, 13):
        day = date(2027, m, 1)
        items += [_due(day, "installment", "Rata Mutuo casa — Intesa", 862.97, key=f"debt1-{m}", debt_id=1),
                  _due(day, "recurring", "Mutuo casa Intesa", 858.40, series="tx9", debt_id=1),
                  _due(day.replace(day=15), "installment", "Rata Prestito auto", 276.56, key=f"debt2-{m}", debt_id=2),
                  _due(day.replace(day=15), "recurring", "Prestito auto Findomestic", 276.60, series="tx10")]
    items += [_due(date(2027, 12, 1), "installment", "Rata Prestito finale", 3000, key="debt3-12", debt_id=3)]
    items += [_due(date(2027, m, 1), "installment", "Rata Prestito finale", 300, key=f"debt3-{m}", debt_id=3)
              for m in range(1, 12)]
    items += [_due(date(2027, 3, 5), "policy", "Polizza Auto · Allianz", 540.00, key="policy1"),
              _due(date(2027, 3, 5), "recurring", "Assicurazione auto Allianz", 527.97, series="tx11"),
              _due(date(2027, 5, 31), "reminder", "Bollo auto", 310, key="reminder1")]
    big = dashboard_charts._big_ones(items)
    assert sorted((d.title, float(d.amount)) for d in big) == [
        ("Bollo auto", 310), ("Polizza Auto · Allianz", 540.0), ("Rata Prestito finale", 3000.0)]
    # without the debt link, the same month, an amount within 3% and a word in common make the same commitment
    assert dashboard_charts._repeats(items[3], items[2]) and not dashboard_charts._repeats(items[3], items[0])


def test_big_expenses_on_the_archive(app, db):
    first = first_of_month(date.today())
    debt = Debt(name="Mutuo casa", type="Mutuo", principal=Decimal(120000), annual_rate=0, term_months=120,
                start_date=add_months(first, -2).replace(day=1))
    db.session.add(debt)
    db.session.flush()
    db.session.add(make_tx(description="Rata mutuo", amount=Decimal(1000), date=add_months(first, -1).replace(day=1),
                           is_recurring=True, recurrence="monthly", debt_id=debt.id))
    db.session.add(make_tx(description="Assicurazione casa", amount=Decimal(800),
                           date=add_months(first, -11).replace(day=20), is_recurring=True, recurrence="yearly"))
    db.session.commit()
    with app.test_request_context():
        due = deadlines.between(date.today(), add_months(first, 12))
        assert {d.debt_id for d in due if d.kind in ("installment", "recurring") and "utuo" in d.title} == {debt.id}
        big = dashboard_charts.big_expenses(date.today())
    assert big["total"] == 800 and [t["title"] for t in big["top"]] == ["Assicurazione casa"]


# ── Review of UI-90 ────────────────────────────────────────────────────────────

def test_a_loan_near_its_end_or_a_series_that_starts_late_is_not_a_big_expense():
    """Monthly is told by the gaps between the dates (or the calendar rule), not by how many months of the 12 they
    fill: the last five installments of a loan are ordinary spending, a final balloon is still big."""
    items = [_due(date(2027, m, 1), "installment", "Rata Prestito auto", 450, key=f"debt4-{m}", debt_id=4)
             for m in range(1, 6)]
    items += [_due(date(2027, m, 15), "installment", "Rata Prestito moto", 400, key=f"debt5-{m}", debt_id=5)
              for m in range(1, 4)]
    items += [_due(date(2027, 4, 15), "installment", "Rata Prestito moto", 3000, key="debt5-4", debt_id=5)]
    # a monthly rent that starts in eight months, and one whose only date in the 12 months is the last one
    items += [_due(date(2027, m, 20), "recurring", "Affitto box", 350, series="tx12") for m in range(8, 13)]
    items += [_due(date(2027, 12, 3), "recurring", "Palestra", 320, series="tx13", rrule="FREQ=MONTHLY;BYMONTHDAY=3")]
    # a yearly premium, and a quarterly one, are still big
    items += [_due(date(2027, 6, 1), "recurring", "Assicurazione casa", 800, series="tx14",
                   rrule="FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=1"),
              _due(date(2027, 2, 10), "recurring", "Condominio", 600, series="tx15",
                   rrule="FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=10"),
              _due(date(2027, 5, 10), "recurring", "Condominio", 600, series="tx15",
                   rrule="FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=10")]
    big = dashboard_charts._big_ones(items)
    assert sorted((d.title, d.day, float(d.amount)) for d in big) == [
        ("Assicurazione casa", date(2027, 6, 1), 800.0), ("Condominio", date(2027, 2, 10), 600.0),
        ("Condominio", date(2027, 5, 10), 600.0), ("Rata Prestito moto", date(2027, 4, 15), 3000.0)]


def test_one_word_in_common_is_not_the_same_commitment():
    policy = _due(date(2027, 3, 5), "policy", "Polizza Auto · Allianz", 540.00, key="policy1")
    insurance = _due(date(2027, 3, 5), "recurring", "Assicurazione auto Allianz", 527.97, series="tx11")
    service = _due(date(2027, 3, 20), "recurring", "Tagliando auto", 530, series="tx20")
    assert dashboard_charts._repeats(insurance, policy)  # 2.2% apart, «auto» and «Allianz» in common
    assert not dashboard_charts._repeats(service, policy)  # 1.9% apart, only «auto» in common
    big = dashboard_charts._big_ones([policy, insurance, service])
    assert sorted(d.title for d in big) == ["Polizza Auto · Allianz", "Tagliando auto"]


def test_the_english_titles_are_compared_by_the_records_own_names(app, db):
    """In English the Scadenzario says «Car policy · Allianz» and «Installment Prestito auto»: the policy's company
    and the debt's name, as saved, still recognise the recurring movement that pays them."""
    debt = Debt(name="Prestito auto", type="Prestito", principal=Decimal(10000), annual_rate=0, term_months=36,
                start_date=date(2026, 1, 1))
    policy = InsurancePolicy(type="Auto", company="Allianz", premium=Decimal("540"), expiry_date=date(2027, 3, 5))
    db.session.add_all([debt, policy])
    db.session.commit()
    english_policy = _due(date(2027, 3, 5), "policy", "Car policy · Allianz", 540.00, key=f"policy{policy.id}")
    english_installment = _due(date(2027, 3, 15), "installment", "Installment Prestito auto", 276.56,
                               key=f"debt{debt.id}-15", debt_id=debt.id)
    insurance = _due(date(2027, 3, 5), "recurring", "Assicurazione Allianz", 527.97, series="tx11")
    loan = _due(date(2027, 3, 15), "recurring", "Findomestic prestito auto", 276.60, series="tx10")
    service = _due(date(2027, 3, 20), "recurring", "Tagliando auto", 530, series="tx20")
    items = [english_policy, english_installment, insurance, loan, service]
    names = dashboard_charts._names(items)
    assert names == {f"debt{debt.id}": ({"prestito", "auto"}, set()),
                     f"policy{policy.id}": ({"auto", "allianz"}, {"allianz"})}
    assert dashboard_charts._repeats(insurance, english_policy, names)  # the company is in the description
    assert dashboard_charts._repeats(loan, english_installment, names)  # the debt's whole name is
    assert not dashboard_charts._repeats(service, english_policy, names)
    # the English words of the titles are not a sign of the same thing either
    assert not dashboard_charts._repeats(_due(date(2027, 3, 1), "recurring", "Policy Car wash", 540, series="tx30"),
                                         english_policy)
    assert sorted(d.title for d in dashboard_charts._big_ones(items, names)) == [
        "Car policy · Allianz", "Tagliando auto"]


def _split(d, description, amount, parts, type="expense"):
    row = tx(d, description, amount, type=type)
    splits.apply(row, [(category, Decimal(str(value))) for category, value in parts])
    return row


def test_a_split_part_in_an_excluded_category_is_not_counted():
    """9,000 paid for a friend (8,000, a category left out of the analyses) and for the groceries (1,000): only the
    1,000 enter the series, the totals and the one-offs."""
    others = "Spese per altri"
    rows = steady() + [_split(date(2026, 8, 12), "Viaggio di gruppo", 9000, [(others, 8000), ("Alimentari", 1000)])]
    months = range(2026 * 12, 2026 * 12 + 8)
    assert one_offs.find(rows, months, {others}) == []
    assert [(o.category, o.amount) for o in one_offs.find(rows, months)] == [(others, 8000)]
    fc = forecast.build(rows, "media", 6, 12, TODAY, excluded={others})
    assert fc.one_offs == [] and fc.history["expenses"][-1] == 2500
    assert {r["category"] for r in fc.categories} == {"Alimentari", "Stipendio"}
    assert fc.next_month["expenses"] == pytest.approx((5 * 1500 + 2500) / 6, abs=0.01)  # March–August, 1,000 in August


def test_the_saving_pace_and_the_forecast_read_the_split_parts(app, db):
    today = date(2026, 10, 13)
    with app.test_request_context():
        db.session.add(Category(name="Spese per altri", kind="both", excluded=True))
        # the largest part (and so the transaction's own category) is the excluded one: the other part still counts
        db.session.add_all(steady(range(1, 10)) + [
            _split(date(2026, 9, 12), "Viaggio di gruppo", 9000, [("Spese per altri", 8000), ("Alimentari", 1000)])])
        db.session.commit()
        pace = analytics.saving_pace(today)
        fc = forecast.load("media", 6, 12, "media", today=today)
    assert pace["months"] == 9 and pace["one_off_expenses"] == 0
    assert pace["expenses"] == 9 * 1500 + 1000 and pace["income"] == 9 * 2000
    assert fc.one_offs == [] and fc.history["expenses"][-1] == 2500


def test_an_irregular_forecast_shows_no_variable_estimate_by_category():
    income = [2500, 2500, 500, 500, 1500, 1500]
    rows = [tx(date(2026, m, 27), "Compensi", a, type="income", category="Freelance") for m, a in zip(range(3, 9), income)]
    rows += [tx(date(2026, m, 10), "Spesa", 1000, category="Alimentari") for m in range(3, 9)]
    rows += [tx(date(2026, m, 1), "Affitto", 500, category="Casa") for m in range(3, 9)]
    rows[-1].is_recurring, rows[-1].recurrence = True, "monthly"
    fc = forecast.build(rows, "media", 6, 6, TODAY)
    assert fc.state == "irregular"
    by_category = {r["category"]: r for r in fc.categories}
    assert all(r["variable"] == 0 for r in fc.categories)
    assert by_category["Casa"]["total"] == 500 and by_category["Alimentari"]["total"] == 0
    assert by_category["Alimentari"]["average"] == 1000  # the window's average is still shown
    # the method comparison still has its own estimates
    assert any(m["next_expenses"] > 500 for m in fc.methods)


# ── Second review of UI-90 ─────────────────────────────────────────────────────

def test_the_last_installment_or_a_small_remainder_is_not_a_big_expense():
    """A debt's plan is monthly by construction: one installment left, a late first installment and a regular
    installment followed by a smaller remainder ([450, 50]) are ordinary spending, whatever the dates in the 12
    months; a balloon after regular installments is still big."""
    last = [_due(date(2027, 1, 1), "installment", "Rata Prestito auto", 450, key="debt6-36", debt_id=6)]
    late = [_due(date(2027, 11, 1), "installment", "Rata Prestito casa", 450, key="debt7-1", debt_id=7)]
    tail = [_due(date(2027, 1, 1), "installment", "Rata Prestito moto", 450, key="debt8-11", debt_id=8),
            _due(date(2027, 2, 1), "installment", "Rata Prestito moto", 50, key="debt8-12", debt_id=8)]
    assert dashboard_charts._big_ones(last + late + tail) == []
    balloon = [_due(date(2027, m, 1), "installment", "Rata Leasing", 400, key=f"debt9-{m}", debt_id=9)
               for m in range(1, 4)]
    balloon += [_due(date(2027, 4, 1), "installment", "Rata Leasing", 3000, key="debt9-4", debt_id=9)]
    assert [(d.title, float(d.amount)) for d in dashboard_charts._big_ones(last + balloon)] == [("Rata Leasing", 3000)]
    # the usual of a series: the most frequent amount, the largest on a tie
    assert dashboard_charts._usual(tail) == 450 and dashboard_charts._usual(balloon) == 400


def test_a_scheduled_split_template_is_booked_under_the_categories_it_pays():
    """A rent shared with others: 1,200 a month, 800 for the others (left out of the analyses, the transaction's own
    category) and 400 for the house. Next month's 400 is booked under Casa, the excluded category has no row."""
    others = "Spese per altri"
    rent = [_split(date(2026, m, 1), "Affitto condiviso", 1200, [(others, 800), ("Casa", 400)]) for m in range(1, 9)]
    rent[-1].is_recurring, rent[-1].recurrence = True, "monthly"
    assert rent[-1].category == others
    fc = forecast.build(steady() + rent, "media", 6, 12, TODAY, excluded={others})
    by_category = {r["category"]: r for r in fc.categories}
    assert others not in by_category
    assert (by_category["Casa"]["scheduled"], by_category["Casa"]["total"], by_category["Casa"]["average"]) == (
        400, 400, 400)
    assert fc.next_month["expenses"] == pytest.approx(1500 + 400)


def test_the_saving_pace_never_trims_a_flagged_series(app, db):
    """A yearly car policy paid on 15 Dec 2025 (not flagged) and on 1 Dec 2026 (the flagged template, after the
    pace's window): as in the forecast, the older payment is not a one-off and stays in the pace."""
    today = date(2026, 12, 4)
    with app.test_request_context():
        db.session.add_all(steady(range(1, 12)) + [
            tx(date(2025, 12, 15), "Assicurazione auto", 1200, category="Assicurazioni"),
            tx(date(2026, 12, 1), "Assicurazione auto", 1200, category="Assicurazioni", is_recurring=True,
               recurrence="yearly")])
        db.session.commit()
        pace = analytics.saving_pace(today)
        fc = forecast.load("media", 6, 12, "media", today=today)
    assert pace["months"] == 12 and pace["one_off_expenses"] == 0
    assert pace["expenses"] == 11 * 1500 + 1200 and pace["monthly"] == round((11 * 500 - 1200) / 12, 2)
    assert fc.one_offs == []
