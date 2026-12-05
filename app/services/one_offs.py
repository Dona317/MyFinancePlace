"""
One-off movements («previsione onesta», 4 Dec 2026, UI-90): a non-recurring income or expense that lifts its month far
above what its category usually does — a bonus, a car paid cash, a big reconciliation — is real, but repeating it
every month in a forecast, or for ten years in a saving pace, is not.

The rule, per (type, category), on the monthly totals of the non-recurring movements over the months looked at
(zeros included): the usual is their median, the spread their MAD (median absolute deviation). A month above

    limit = max(median + 3·MAD, 1,000 €, 3 × median)

is unusual. When the unusual months are few (at most a quarter of the months, at least one: a category that is high
one month in three is a pattern, not a one-off), the month is brought back to the usual: what it has above the median
is taken from its movements of at least 500 €, the biggest first. Those movements are the one-offs: what was taken
from them is not projected (a fee of 5,000 € in a category that usually makes 1,000 a month leaves 1,000 in).
With fewer than 6 months there is no usual to compare with, and nothing is a one-off.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from statistics import median

from app.services.categories import UNCATEGORIZED
from app.services.periods import month_index

MAD_TIMES = 3.0       # how many MADs above the median a month must be
FLOOR = 1000.0        # … and at least this much (€)
MEDIAN_TIMES = 3.0    # … and at least this many times the category's usual month
ITEM_MIN = 500.0      # a movement smaller than this is never a one-off by itself
UNUSUAL_SHARE = 4     # at most one month in four may be unusual (at least one)
MIN_MONTHS = 6        # with fewer months there is no «usual» to compare with: nothing is a one-off


@dataclass
class OneOff:
    tx: object            # the transaction (one of its parts, for a split one)
    type: str             # "income" | "expense"
    category: str
    amount: float         # what is taken out of the month (€, positive): not projected
    value: float          # the movement (its part in `category`), as shown (€, positive)

    @property
    def date(self) -> date:
        return self.tx.date

    @property
    def description(self) -> str:
        return self.tx.description

    @property
    def signed(self) -> float:
        """The movement with its sign, as listed."""
        return self.value if self.type == "income" else -self.value

    def as_dict(self) -> dict:
        return {"day": self.date, "description": self.description, "category": self.category,
                "amount": round(self.signed, 2)}


def mad(values: list[float]) -> float:
    """Median absolute deviation from the median."""
    if not values:
        return 0.0
    center = median(values)
    return median(abs(v - center) for v in values)


def limit(values: list[float]) -> float:
    """The highest month a category reaches without being unusual."""
    usual = median(values) if values else 0.0
    return max(usual + MAD_TIMES * mad(values), FLOOR, MEDIAN_TIMES * usual)


def analysed_parts(tx, excluded=()) -> list[tuple[str | None, float]]:
    """(category, value in euro) of the parts of `tx` the analyses count: a part in a category left out of them
    (`excluded`: categories.excluded_names(), such as a reconciliation or the money spent for others) is not. A split
    transaction is judged part by part, as the reports do (totals.with_lines)."""
    return [(category, amount) for category, amount in tx.parts() if category is None or category not in excluded]


def analysed_value(tx, excluded=()) -> float:
    """What `tx` adds to the totals of the analyses (€, positive): its parts outside `excluded`."""
    return sum(amount for _category, amount in analysed_parts(tx, excluded))


def find(transactions, months, excluded=()) -> list[OneOff]:
    """The one-offs among `transactions` (income and expenses not flagged recurring; the caller leaves out those of
    a recurring series) in the month indexes `months`, oldest first; none with fewer than MIN_MONTHS months. The
    parts in a category of `excluded` are not counted (analysed_parts)."""
    months = list(months)
    if len(months) < MIN_MONTHS:
        return []
    position = {m: k for k, m in enumerate(months)}
    totals: dict[tuple, list[float]] = defaultdict(lambda: [0.0] * len(months))
    items: dict[tuple, list] = defaultdict(list)
    for tx in transactions:
        if tx.type not in ("income", "expense") or tx.is_recurring:
            continue
        k = position.get(month_index(tx.date))
        if k is None:
            continue
        for category, amount in analysed_parts(tx, excluded):  # a split one counts in each of its categories
            key = (tx.type, category or UNCATEGORIZED)
            totals[key][k] += amount
            items[(key, k)].append((amount, tx))

    allowed = max(1, len(months) // UNUSUAL_SHARE)
    found = []
    for key, values in totals.items():
        top = limit(values)
        unusual = [k for k, value in enumerate(values) if value > top]
        if not unusual or len(unusual) > allowed:
            continue
        usual = median(values)
        for k in unusual:
            excess = values[k] - usual
            for amount, tx in sorted(items[(key, k)], key=lambda item: (-item[0], item[1].date)):
                if excess <= 0 or amount < ITEM_MIN:
                    break
                taken = min(amount, excess)
                excess -= taken
                found.append(OneOff(tx, key[0], key[1], round(taken, 2), round(amount, 2)))
    return sorted(found, key=lambda o: (o.date, -o.value))


def by_month(found: list[OneOff]) -> dict[tuple, float]:
    """{(month index, type): amount} of the one-offs, to take out of monthly totals."""
    out: dict[tuple, float] = defaultdict(float)
    for item in found:
        out[(month_index(item.date), item.type)] += item.amount
    return out
