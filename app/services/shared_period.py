"""
The shared period (decided 15 Nov 2026, F101): one period for the analysis pages — Dashboard, Entrate, Uscite,
Transazioni, Report and Budget. Chosen on any of them it holds on all the others, and it is kept for the signed-in
user (the archive's settings, one key per user) while the session lasts: a new session — a sign-in, the app opened
again — starts on the year under way (UI-83, the user's decision of 4 Dec 2026). A link that carries a
period opens it and makes it the shared one: links stay exact and the period never changes behind the user's back.

A period is a year, or several years whole, or a part of a single year (a half, a quarter, a month), or the last
twelve months up to the current one. The yearly statements (Panoramica Finanziaria, Fisco), the portfolio (market
ranges) and the pages that look ahead (Previsioni, Ricorrenti) keep periods of their own.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from urllib.parse import urlencode, urlsplit

from flask import flash, has_request_context, request, session
from flask_babel import format_date
from flask_babel import gettext as _

from app.services import settings_store
from app.services.periods import month_labels, shift_month

HALVES = ("H1", "H2")
QUARTERS = ("Q1", "Q2", "Q3", "Q4")
MONTHS = tuple(f"M{m:02d}" for m in range(1, 13))
LAST_12 = "last12"
PARTS = ("year", *HALVES, *QUARTERS, *MONTHS, LAST_12)
SETTING = "period.shared.{user}"
# what an address says about the period (dropped when a page keeps its own parameters for the period box)
ADDRESS_KEYS = ("year", "year_to", "part", "period", "start", "end", "page")


@dataclass(frozen=True)
class Period:
    year: int
    year_to: int
    part: str = "year"

    def bounds(self, today: date | None = None) -> tuple[date, date]:
        """[first day, the day after the last)."""
        today = today or date.today()
        if self.part == LAST_12:  # the twelve months closed before this one (4 Dec 2026: Dec 2025 – Nov 2026), so
            # it is never the calendar year (the user's decision of 4 Dec 2026)
            return date(*shift_month(today.year, today.month, -12), 1), today.replace(day=1)
        if self.year != self.year_to or self.part == "year":
            return date(self.year, 1, 1), date(self.year_to + 1, 1, 1)
        if self.part in MONTHS:
            month = int(self.part[1:])
            return date(self.year, month, 1), date(*shift_month(self.year, month, 1), 1)
        first = 1 if self.part == "H1" else 7 if self.part == "H2" else (int(self.part[1]) - 1) * 3 + 1
        length = 6 if self.part in HALVES else 3
        return date(self.year, first, 1), date(*shift_month(self.year, first, length), 1)

    def label(self) -> str:
        """Short name: «2026», «2024–2026», «1H26», «2Q26 (Apr–Giu)», «Mar 2026», «Ultimi 12 mesi»."""
        if self.part == LAST_12:
            return _("Ultimi 12 mesi")
        if self.year != self.year_to:
            return f"{self.year}–{self.year_to}"
        if self.part == "year":
            return str(self.year)
        names = month_labels()
        if self.part in MONTHS:
            return f"{names[int(self.part[1:]) - 1]} {self.year}"
        number, kind = self.part[1], self.part[0]
        if kind == "H":
            return f"{number}H{self.year % 100:02d}"
        first = (int(number) - 1) * 3
        return f"{number}Q{self.year % 100:02d} ({names[first]}–{names[first + 2]})"

    @property
    def unit(self) -> str:
        """What one step of the period is: month, quarter, half, year, years (a range, shifted whole) or last12."""
        if self.part == LAST_12:
            return "last12"
        if self.year != self.year_to:
            return "years"
        if self.part == "year":
            return "year"
        return {"M": "month", "Q": "quarter", "H": "half"}[self.part[0]]

    def shift(self, steps: int) -> Period | None:
        """The period `steps` units later (earlier when negative): December › January of the next year, Q4 › Q1, a
        range of years whole (2024–2026 › 2025–2027). None for the last twelve months, which always end with the
        month before this one."""
        unit = self.unit
        if unit == "last12":
            return None
        if unit in ("year", "years"):
            return Period(self.year + steps, self.year_to + steps)
        if unit == "month":
            year, month = shift_month(self.year, int(self.part[1:]), steps)
            return Period(year, year, f"M{month:02d}")
        per_year = 4 if unit == "quarter" else 2
        index = self.year * per_year + int(self.part[1]) - 1 + steps
        year = index // per_year
        return Period(year, year, f"{self.part[0]}{index % per_year + 1}")

    def contains(self, today: date | None = None) -> bool:
        today = today or date.today()
        start, end = self.bounds(today)
        return start <= today < end

    def title(self, short: bool = False) -> str:
        """The name in the period chip (UI-67): the short names of label() — «4Q26», «2H26», «2026», «2024–2026» —
        and a month written out, «Novembre 2026» («Nov 2026» when `short`, on a phone)."""
        if self.part in MONTHS and self.year == self.year_to and not short and has_request_context():
            return format_date(date(self.year, int(self.part[1:]), 1), "LLLL y").capitalize()
        if self.part in QUARTERS and self.year == self.year_to:
            return f"{self.part[1]}Q{self.year % 100:02d}"
        if short and self.unit == "years":
            return f"{self.year}–{self.year_to % 100:02d}"
        return self.label()

    def range_text(self, today: date | None = None) -> str:
        """The days written out for the period row (UI-58): «1 gen – 31 dic 2026 · in corso», «1–30 nov 2026»."""
        today = today or date.today()
        start, end = self.bounds(today)
        return days_text(start, date.fromordinal(end.toordinal() - 1), today)

    def range_parts(self, today: date | None = None) -> tuple[str, bool]:
        """The days written out and whether today falls inside (shown apart, as a grey «in corso» tag: UI-67)."""
        return split_running(self.range_text(today))

    def args(self) -> dict:
        """The period as the address carries it."""
        return {"year": self.year, "year_to": self.year_to, "part": self.part}

    def as_dict(self) -> dict:
        return self.args()


def default(today: date | None = None) -> Period:
    year = (today or date.today()).year
    return Period(year, year)


def clean(year, year_to=None, part=None, today: date | None = None) -> Period | None:
    """A period from loose values (the address, the saved setting); None when the years are not years."""
    if part == LAST_12:
        today = today or date.today()
        return Period(today.year, today.year, LAST_12)
    try:
        year = int(year)
        year_to = int(year_to) if year_to not in (None, "") else year
    except (TypeError, ValueError):
        return None
    if not (1900 < year < 3000 and 1900 < year_to < 3000):
        return None
    year, year_to = min(year, year_to), max(year, year_to)
    part = part if part in PARTS and part != LAST_12 and year == year_to else "year"
    return Period(year, year_to, part)


def _from_legacy(args, today: date) -> Period | None:
    """The old addresses of Entrate, Uscite and Report (period=this_month, custom with start and end)."""
    key = args.get("period")
    if key == "this_month":
        return Period(today.year, today.year, f"M{today.month:02d}")
    if key == "last_month":
        year, month = shift_month(today.year, today.month, -1)
        return Period(year, year, f"M{month:02d}")
    if key in ("last_3", "last_6", "last_12"):
        return Period(today.year, today.year, LAST_12)
    if key == "this_year":
        return default(today)
    if key == "last_year":
        return Period(today.year - 1, today.year - 1)
    if key == "custom":
        try:
            start, end = date.fromisoformat(args.get("start", "")), date.fromisoformat(args.get("end", ""))
        except ValueError:
            return None
        return _closest(start, end)
    return None


def _closest(start: date, end: date) -> Period:
    """The period that matches the dates (end included): a part of a year, or the years they span."""
    if start.year == end.year:
        for part in PARTS[1:-1]:
            candidate = Period(start.year, start.year, part)
            first, after = candidate.bounds()
            if first == start and (after - end).days == 1:
                return candidate
    return Period(start.year, end.year)


def _key() -> str:
    return settings_store.user_key(SETTING)


def saved(today: date | None = None) -> Period:
    stored = settings_store.get_json(_key(), None, expect=dict)
    found = clean(stored.get("year"), stored.get("year_to"), stored.get("part"), today) if stored else None
    return found or default(today)


def save(period: Period) -> Period:
    settings_store.set_json(_key(), period.as_dict())
    return period


FRESH_KEY = "mfp.period_started"  # in the session: the shared period was already set for this session


def fresh_start(today: date | None = None) -> None:
    """UI-83: the first page of a session (a sign-in, the app opened again) puts the shared period back on the year
    under way, read from today's date; inside the session the period chosen holds from page to page."""
    if not has_request_context() or session.get(FRESH_KEY):
        return
    session[FRESH_KEY] = True
    today = today or date.today()
    if saved(today) != default(today):
        save(default(today))


def current(today: date | None = None, args=None) -> Period:
    """The shared period: the one the address carries (it becomes the shared one), else the saved one."""
    today = today or date.today()
    fresh_start(today)
    args = request.args if args is None else args
    found = None
    if args.get("part") == LAST_12 or args.get("year"):
        found = clean(args.get("year"), args.get("year_to"), args.get("part"), today)
    elif args.get("part"):  # back from «Ultimi 12 mesi»: the years were switched off, the saved ones hold
        before = saved(today)
        year = before.year if before.part != LAST_12 else today.year
        found = clean(year, year if before.part == LAST_12 else before.year_to, args.get("part"), today)
    elif args.get("period"):
        found = _from_legacy(args, today)
    if found is not None:
        return _share(found, today)
    return saved(today)


def _share(found: Period, today: date) -> Period:
    """The period the address carries becomes the shared one. When it changes arriving from another page (a month
    clicked on a chart, a link kept among the bookmarks) a short notice says so: the change is no longer silent. The
    box on top of the page itself needs none — the page is asked again from itself.
    A page fetched ahead by the browser (the chip's ‹ › prefetched on hover, UI-67) shares nothing: it is marked
    instead, and once it is really shown main.js asks for it again, which shares the period."""
    if found != saved(today):
        if prefetched():
            request.environ[UNSHARED_KEY] = True  # on the request: a test client may keep one app context (and g)
            return found
        save(found)
        if has_request_context() and urlsplit(request.referrer or "").path != request.path:
            # UI-61: shown in the period row as its «changed» state (in the messages when the page has no row)
            flash(_("Periodo: %(label)s", label=found.label()), "period")
    return found


UNSHARED_KEY = "mfp.period_unshared"


def unshared() -> bool:
    """This request drew a page fetched ahead, whose period was not shared (see _share)."""
    return has_request_context() and bool(request.environ.get(UNSHARED_KEY))


def prefetched() -> bool:
    """The request is the browser fetching a page ahead (<link rel=prefetch>), not a visit."""
    if not has_request_context():
        return False
    headers = request.headers
    return ("prefetch" in headers.get("Sec-Purpose", "").lower() or headers.get("Purpose", "").lower() == "prefetch"
            or headers.get("X-Moz", "").lower() == "prefetch")


def from_register(args, today: date | None = None) -> Period:
    """The register's period: a link with a month (month=2025-03) or with dates (start, end) opens that period and
    makes it the shared one — a link from a chart stays exact; otherwise the shared period."""
    today = today or date.today()
    month = args.get("month", "")
    found = None
    if len(month) == 7 and month[4] == "-" and month[:4].isdigit() and month[5:].isdigit() and 1 <= int(month[5:]) <= 12:
        found = Period(int(month[:4]), int(month[:4]), f"M{int(month[5:]):02d}")
    elif args.get("start") and args.get("end") and not (args.get("year") or args.get("part")):
        try:
            found = _closest(date.fromisoformat(args["start"]), date.fromisoformat(args["end"]))
        except ValueError:
            found = None
    if found is not None and 1900 < found.year < 3000:
        return _share(found, today)
    return current(today, args)


def month_of(period: Period, today: date | None = None) -> date:
    """The month a monthly page (Budget) shows for the shared period: the month itself, else the current month when
    the period holds it, else the period's last month."""
    today = today or date.today()
    if period.part in MONTHS:
        return date(period.year, int(period.part[1:]), 1)
    start, end = period.bounds(today)
    if start <= today < end:
        return today.replace(day=1)
    year, month = shift_month(end.year, end.month, -1)
    return date(year, month, 1)


def time_window(period: Period, today: date | None = None) -> tuple[date, date]:
    """UI-83: the dates of the blocks that look at the year (Trend, Net worth): a month, a quarter or a half are read
    as their year from 1 January up to their end (November 2026 → January–November 2026), so a chart over time never
    shrinks to a single point; a year, the last twelve months and a range of years are their own dates. [start, end)."""
    today = today or date.today()
    start, end = period.bounds(today)
    if period.unit in ("month", "quarter", "half"):
        return date(start.year, 1, 1), end
    return start, end


def window_label(period: Period, today: date | None = None) -> str:
    """The name of time_window(): «Gen–Nov 2026» for the year up to a part of it, else the period's own name."""
    today = today or date.today()
    if period.unit not in ("month", "quarter", "half"):
        return period.label()
    start, end = time_window(period, today)
    names = month_labels()
    last = shift_month(end.year, end.month, -1)[1]
    if last == 12:
        return str(start.year)
    return f"{names[0]}–{names[last - 1]} {start.year}" if last > 1 else f"{names[0]} {start.year}"


def years(with_data: list[int], today: date | None = None) -> list[int]:
    """The years offered: from the next one down to three before the first with data (as on the dashboard)."""
    year = (today or date.today()).year
    return list(range(max(with_data + [year]) + 1, min(with_data + [year]) - 4, -1))


def quick_choices(today: date | None = None) -> list[tuple[str, Period]]:
    """The five fixed choices on top of the period panel (UI-67): computed on today, not saved presets."""
    today = today or date.today()
    year, month = shift_month(today.year, today.month, -1)
    return [
        (_("Questo mese"), Period(today.year, today.year, f"M{today.month:02d}")),
        (_("Mese scorso"), Period(year, year, f"M{month:02d}")),
        (_("Quest'anno"), default(today)),
        (_("Anno scorso"), Period(today.year - 1, today.year - 1)),
        (_("Ultimi 12 mesi"), Period(today.year, today.year, LAST_12)),
    ]


def neighbors(period: Period, offered: list[int]) -> tuple[Period | None, Period | None]:
    """The periods one step before and after (the chip's ‹ and ›), None past the years offered or for the last
    twelve months."""
    if not offered:
        return None, None
    low, high = min(offered), max(offered)
    before, after = period.shift(-1), period.shift(1)
    return (before if before and before.year >= low else None), (after if after and after.year_to <= high else None)


def home(period: Period, today: date | None = None) -> Period | None:
    """The period of the same unit that holds today («Torna a novembre»); None when the period already holds it."""
    today = today or date.today()
    unit = period.unit
    if period.contains(today) or unit == "last12":  # the twelve closed months are always the latest ones
        return None
    if unit == "years":
        return Period(today.year - (period.year_to - period.year), today.year)
    if unit == "year":
        return default(today)
    if unit == "month":
        return Period(today.year, today.year, f"M{today.month:02d}")
    if unit == "quarter":
        return Period(today.year, today.year, f"Q{(today.month - 1) // 3 + 1}")
    return Period(today.year, today.year, "H1" if today.month <= 6 else "H2")


# ── The period chip (UI-67): every choice is a link to the same page with the page's own parameters kept ─────────

def page_url(keep=None, **params) -> str:
    """The page itself with `keep` (its own parameters) and `params` over them; empty values dropped."""
    merged = {key: value for key, value in dict(keep or {}).items() if key not in params}
    merged.update(params)
    query = urlencode({key: value for key, value in merged.items() if value not in (None, "")})
    path = request.path if has_request_context() else "/"
    return f"{path}?{query}" if query else path


def period_url(period: Period, keep=None) -> str:
    return page_url(keep, **period.args())


def _cell(period: Period, chosen: Period, today: date, label: str, keep) -> dict:
    """A cell of the panel's grid: the period, its link and its marks (chosen, holding the choice, today, future)."""
    start, end = period.bounds(today)
    first, after = chosen.bounds(today)
    single = chosen.year == chosen.year_to and chosen.part != LAST_12
    return {"part": period.part, "label": label, "url": period_url(period, keep), "title": period.label(),
            "current": period == chosen,
            "holds": single and period != chosen and start <= first and after <= end,
            "today": period.part in MONTHS and start <= today < end,
            "future": period.part in MONTHS and start > today}


def nav(period: Period, offered: list[int], keep=None, today: date | None = None) -> dict:
    """What the period chip draws: the steps ‹ ›, the quick choices, the panel's year and grid, «Torna a…» and the
    years of «Più anni»."""
    today = today or date.today()
    offered = sorted(set(offered or [today.year]))
    before, after = neighbors(period, offered)
    shown = period.year_to if period.unit == "years" else period.year
    if period.part == LAST_12 or not offered[0] <= shown <= offered[-1]:
        shown = min(max(today.year, offered[0]), offered[-1])
    names = [name.lower() for name in month_labels()]
    rows = []
    for quarter in range(4):
        head = Period(shown, shown, QUARTERS[quarter])
        months = [_cell(Period(shown, shown, MONTHS[quarter * 3 + i]), period, today, names[quarter * 3 + i], keep)
                  for i in range(3)]
        rows.append({"head": _cell(head, period, today, QUARTERS[quarter], keep), "months": months})
    halves = [_cell(Period(shown, shown, "H1"), period, today, _("1° sem"), keep),
              _cell(Period(shown, shown, "H2"), period, today, _("2° sem"), keep),
              _cell(Period(shown, shown), period, today, _("Tutto il %(year)s", year=shown), keep)]
    # PageUp / PageDown on the chip: the same part a year before or after (Q2 2026 › Q2 2025), within the years offered
    jumps = [None if period.part == LAST_12 else Period(period.year + steps, period.year_to + steps, period.part)
             for steps in (-1, 1)]
    back = home(period, today)
    if back and back.unit == "month" and has_request_context():
        # mid-sentence the month keeps the locale's own case: «Torna a novembre 2026», «Back to November 2026»
        back_name = format_date(date(back.year, int(back.part[1:]), 1), "LLLL y")
    else:
        back_name = back.title() if back else ""
    return {
        "before": before and {"url": period_url(before, keep), "label": before.label()},
        "after": after and {"url": period_url(after, keep), "label": after.label()},
        "year_before": period_url(jumps[0], keep) if jumps[0] and jumps[0].year >= offered[0] else "",
        "year_after": period_url(jumps[1], keep) if jumps[1] and jumps[1].year_to <= offered[-1] else "",
        "quick": [(label, period_url(choice, keep), choice == period) for label, choice in quick_choices(today)],
        "year": shown, "low": offered[0], "high": offered[-1], "rows": rows, "halves": halves,
        "base": page_url({key: value for key, value in dict(keep or {}).items() if key not in ("year", "year_to", "part")}),
        "home": back and {"url": period_url(back, keep),
                          "text": (_("Torna al %(label)s", label=back_name) if back.unit in ("year", "years")
                                   else _("Torna a %(label)s", label=back_name))},
        "today": f"{today.year}-{today.month:02d}",
        "chosen_year": period.year if period.year == period.year_to and period.part != LAST_12 else "",
        "from": period.year if period.part != LAST_12 else today.year - 1,
        "to": period.year_to if period.part != LAST_12 else today.year,
    }


# ── The days written out next to a period box (UI-58), for the periods of the pages that keep their own ──────────

def days_text(start: date, last: date, today: date | None = None) -> str:
    """From one day to another, both included: «1–30 nov 2026», «1 gen – 31 dic 2026», «1 dic 2025 – 30 nov 2026»,
    with «· in corso» when today falls inside."""
    today = today or date.today()
    names = [name.lower() for name in month_labels()]
    if start.year == last.year and start.month == last.month:
        text = f"{start.day}–{last.day} {names[last.month - 1]} {last.year}"
    elif start.year == last.year:
        text = f"{start.day} {names[start.month - 1]} – {last.day} {names[last.month - 1]} {last.year}"
    else:
        text = f"{start.day} {names[start.month - 1]} {start.year} – {last.day} {names[last.month - 1]} {last.year}"
    return f"{text} · {_('in corso')}" if start <= today <= last else text


def split_running(text: str) -> tuple[str, bool]:
    """«1 gen – 31 dic 2026 · in corso» → («1 gen – 31 dic 2026», True): the period row shows «in corso» as a grey
    tag of its own (UI-67)."""
    suffix = f" · {_('in corso')}"
    text = text or ""
    return (text[: -len(suffix)], True) if text.endswith(suffix) else (text, False)


def year_text(year, today: date | None = None) -> str:
    """A whole year (Fisco, Report, Panoramica finanziaria, Rendite, Lavoretti)."""
    try:
        year = int(year)
    except (TypeError, ValueError):
        return ""
    return days_text(date(year, 1, 1), date(year, 12, 31), today)


def month_text(month, today: date | None = None) -> str:
    """A month, as a day of it or «2026-11» (Budget)."""
    if isinstance(month, str):
        try:
            month = date(int(month[:4]), int(month[5:7]), 1)
        except (ValueError, IndexError):
            return ""
    first = month.replace(day=1)
    return days_text(first, _last_day(first.year, first.month), today)


def month_day_text(month, today: date | None = None) -> str:
    """How far the current month has gone, after its days in the Budget's period row: «giorno 28 di 30» (UI-67);
    empty for any other month."""
    today = today or date.today()
    if isinstance(month, str):
        try:
            month = date(int(month[:4]), int(month[5:7]), 1)
        except (ValueError, IndexError):
            return ""
    if (month.year, month.month) != (today.year, today.month):
        return ""
    # «day N of M»: the numbers stand alone, so no plural form is needed in any language
    return _("giorno %(day)s di %(days)s", day=today.day, days=_last_day(today.year, today.month).day)


def _last_day(year: int, month: int) -> date:
    return date.fromordinal(date(*shift_month(year, month, 1), 1).toordinal() - 1)


def ahead_text(days=None, months=None, today: date | None = None) -> str:
    """A horizon from today (Promemoria, Ricorrenti, Previsioni): «da oggi al 27 gen 2027»."""
    today = today or date.today()
    try:
        if months is not None:
            last = _last_day(*shift_month(today.year, today.month, int(months)))
        else:
            last = date.fromordinal(today.toordinal() + int(days))
    except (TypeError, ValueError):
        return ""
    names = [name.lower() for name in month_labels()]
    return _("da oggi al %(day)s", day=f"{last.day} {names[last.month - 1]} {last.year}")
