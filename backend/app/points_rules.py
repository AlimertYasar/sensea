"""The rules of points, as plain functions: no database, no network, no clock. points.py keeps the books, main.py asks.

One point is one realistic image, or STUDIO studio photos. Days and weeks are Turkish ones and come in as "YYYY-MM-DD"; a week
goes by its Monday.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

GIFT_CAP = 10       # gift points held at once; a reward above that waits, bought points have no limit
STUDIO = 3          # studio photos for a point
STUDIO_GIFT = 2     # ... and as a present, once per person
WELCOME_DAYS = 7
STEPS = ("profile", "outfit", "piece")
INVITE = 1          # for each side

PACKS = {"sensea_points_10": 10, "sensea_points_50": 50, "sensea_points_100": 100, "sensea_points_500": 500, "sensea_points_1000": 1000}
OPEN = ("sensea_points_10", "sensea_points_50", "sensea_points_100")  # until the admin changes it

BUDGET, COST = 500.0, 2.0  # TL a month for gifts, and what one gift point is taken to cost


# ---------------------------------------------------------------- days
def day_of(ts: float) -> str:
    return (datetime.fromtimestamp(ts, timezone.utc) + timedelta(hours=3)).strftime("%Y-%m-%d")


def monday(day: str) -> str:
    d = date.fromisoformat(day)
    return (d - timedelta(days=d.weekday())).isoformat()


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def between(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def starts(day: str) -> int:
    """When this Turkish day begins, in seconds."""
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) - 3 * 3600


# ---------------------------------------------------------------- spending
def order(gifts: bool = True) -> tuple[str, ...]:
    """What a point is taken from, after the month's own rights. `gifts` False: the day's budget for free images is used up, and
    that never stops a point somebody paid for."""
    return ("gift", "bought") if gifts else ("bought",)


def source(month_left: int, extra_left: int, agreed: bool) -> str | None:
    """Where the next image comes from. None: ask the person first, a point is never spent without their yes."""
    return "month" if month_left > 0 else "extra" if extra_left > 0 else "points" if agreed else None


def credits_to_points(credits: int) -> int:
    return -(-max(0, credits) // STUDIO)


# ---------------------------------------------------------------- the brake on gifts
def brake(spent: float, budget: float) -> int:
    """0 = none, 1 = from 70% of the month's budget (weekly rewards are halved), 2 = from 90% (only a badge)."""
    if budget <= 0:
        return 2
    return 2 if spent >= 0.9 * budget else 1 if spent >= 0.7 * budget else 0


def welcome(level: int) -> int:
    """How many of the three steps bring a point to somebody who comes now."""
    return 1 if level >= 2 else len(STEPS)


# ---------------------------------------------------------------- the weekly task
WHOLE = 4  # quarters in a point


class Tasks(NamedTuple):
    """What the admin may change: different days a week, and how many completed normal weeks bring a point (1 or 2)."""
    normal: int = 3
    hard: int = 5
    weeks: int = 2

    def need(self, tempo: str) -> int:
        return {"return": 1, "normal": self.normal, "hard": self.hard}[tempo]

    def worth(self, tempo: str) -> int:
        """Quarters a completed week brings."""
        return WHOLE // self.weeks if tempo == "normal" else WHOLE


AWAY_DAYS, RETURN_EVERY = 14, 60
STREAK = 4


class Week(NamedTuple):
    week: str
    tempo: str
    done: bool
    worth: int = 0
    weeks: int = 0


class Task(NamedTuple):
    tempo: str  # never shown
    need: int   # different days with an outfit
    worth: int  # quarters of a point; 0 = a badge only
    weeks: int  # completed weeks until the next point, this one included; 0 = no point
    bonus: int  # a point more, for weeks completed in a row


def points_in(worths: int) -> int:
    return worths // WHOLE


def streak(past: list[Week], week: str) -> int:
    """Weeks completed right before this one, without a gap."""
    done, n = {w.week for w in past if w.done}, 0
    while shift(week, -7 * (n + 1)) in done:
        n += 1
    return n


def _tempo(past: list[Week], week: str, today: str, last: str, calm: bool) -> str:
    if between(last, today) >= AWAY_DAYS and not any(w.tempo == "return" and between(w.week, week) < RETURN_EVERY for w in past):
        return "return"
    by = {w.week: w for w in past if w.done}
    one, two = by.get(shift(week, -7)), by.get(shift(week, -14))
    # three weeks in a row, or the first normal week after coming back; a missed week is one step down
    climbed = one and (one.tempo == "hard" or streak(past, week) >= 3 or (one.tempo == "normal" and two and two.tempo == "return"))
    return "hard" if climbed and not calm else "normal"


def task(past: list[Week], today: str, last: str | None, joined: str, made: int = 0, today_counted: bool = False,
         calm: bool = False, level: int = 0, tasks: Tasks = Tasks()) -> Task | None:
    """This week's task for somebody who sees it first `today`. It is written down then and doesn't change until Monday.

    `past`: their earlier weeks. `last`: the last day before today with an outfit. `made`: days with an outfit this week, today
    included when `today_counted`. None: the first days of an account have their own steps, or the week is too far gone."""
    if between(joined, today) < WELCOME_DAYS:
        return None
    week = monday(today)
    tempo = _tempo(past, week, today, last or joined, calm)
    need = tasks.need(tempo)
    if made + 7 - between(week, today) - (1 if today_counted else 0) < need:
        return None
    worth = 0 if level >= 2 else tasks.worth(tempo) >> level
    rest = WHOLE - sum(w.worth for w in past if w.done) % WHOLE
    before = next((w for w in past if w.week == shift(week, -7) and w.done), None)
    if before and before.weeks > 1:  # "this week and the next" was said: the brake can't take that back
        worth = max(worth, -(-rest // (before.weeks - 1)))
    every = STREAK << min(level, 1)
    return Task(tempo, need, worth, -(-rest // worth) if worth else 0,
                1 if level < 2 and (streak(past, week) + 1) % every == 0 else 0)
