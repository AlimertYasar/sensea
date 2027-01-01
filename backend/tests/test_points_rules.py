"""The rules of points on their own: what is spent first, what a week asks for and brings, and when gifts slow down."""
from datetime import datetime, timedelta, timezone

import pytest

from app import points_rules as r

MON = "2027-02-01"  # a Monday
OLD = "2026-01-01"


def wk(n):
    return r.shift(MON, 7 * n)


def play(weeks, done=lambda n: True, calm=False, level=0):
    """`weeks` weeks seen on Monday, with an outfit in each; returns the tasks."""
    past, out = [], []
    for n in range(weeks):
        t = r.task(past, wk(n), r.shift(wk(n), -1), OLD, calm=calm, level=level(n) if callable(level) else level)
        out.append(t)
        past.append(r.Week(wk(n), t.tempo, done(n), t.worth, t.weeks))
    return out


def test_the_month_s_right_first_then_gifts_then_what_was_bought():
    assert r.source(1, 1, True) == "month" and r.source(0, 1, True) == "extra" and r.source(0, 0, True) == "points"
    assert r.source(0, 0, False) is None  # never without a yes
    assert r.order() == ("gift", "bought") and r.order(False) == ("bought",)


@pytest.mark.parametrize("credits,points", [(0, 0), (1, 1), (3, 1), (4, 2), (100, 34)])
def test_old_credits_round_up(credits, points):
    assert r.credits_to_points(credits) == points


def test_days_and_weeks_are_turkish():
    sunday_night = datetime(2027, 1, 31, 20, 59, tzinfo=timezone.utc).timestamp()  # 23:59 in Türkiye
    assert r.day_of(sunday_night) == "2027-01-31" and r.monday(r.day_of(sunday_night)) == "2027-01-25"
    assert r.day_of(sunday_night + 60) == MON and r.monday(MON) == MON
    assert r.starts(MON) == sunday_night + 60


def test_the_first_week_has_steps_instead_of_a_task():
    assert r.task([], MON, MON, r.shift(MON, -6)) is None
    assert r.task([], MON, MON, r.shift(MON, -7)).tempo == "normal"


def test_normal_brings_a_point_every_second_week():
    a, b = play(2)
    assert (a.need, a.weeks) == (3, 2) and (b.need, b.weeks) == (3, 1)
    assert r.points_in(a.worth) == 0 and r.points_in(a.worth + b.worth) == 1


def test_three_in_a_row_make_it_hard_and_a_missed_week_normal_again():
    t = play(6, done=lambda n: n != 4)
    assert [x.tempo for x in t] == ["normal"] * 3 + ["hard", "hard", "normal"]
    assert (t[3].need, t[3].worth) == (5, 4)
    assert all(x.tempo == "normal" for x in play(6, calm=True))


def test_every_fourth_week_in_a_row_brings_one_more():
    assert [x.bonus for x in play(8)] == [0, 0, 0, 1, 0, 0, 0, 1]
    assert [x.bonus for x in play(5, done=lambda n: n != 2)] == [0] * 5


def test_coming_back_then_normal_then_hard_and_not_twice_in_sixty_days():
    back = r.task([], MON, r.shift(MON, -14), OLD)
    assert (back.tempo, back.need, back.weeks) == ("return", 1, 1)
    assert r.task([], MON, r.shift(MON, -13), OLD).tempo == "normal"
    past = [r.Week(MON, "return", True, 4, 1)]
    assert r.task(past, wk(1), MON, OLD).tempo == "normal"
    past.append(r.Week(wk(1), "normal", True, 2, 2))
    assert r.task(past, wk(2), wk(1), OLD).tempo == "hard"
    assert r.task(past[:1], wk(8), MON, OLD).tempo == "normal"   # 56 days
    assert r.task(past[:1], wk(9), MON, OLD).tempo == "return"  # 63 days


def test_no_task_that_can_t_be_finished():
    fri, sat = r.shift(MON, 4), r.shift(MON, 5)
    assert r.task([], fri, r.shift(MON, -1), OLD).need == 3
    assert r.task([], sat, r.shift(MON, -1), OLD) is None
    assert r.task([], sat, MON, OLD, made=1).need == 3
    assert r.task([], sat, MON, OLD, made=1, today_counted=True) is None


@pytest.mark.parametrize("spent,level", [(0, 0), (349.9, 0), (350, 1), (449.9, 1), (450, 2), (900, 2)])
def test_the_brake(spent, level):
    assert r.brake(spent, 500) == level
    assert r.brake(0, 0) == 2


def test_the_brake_halves_then_leaves_a_badge():
    assert [x.weeks for x in play(4, level=1)] == [4, 3, 2, 1]
    t = play(4, level=2)
    assert all((x.worth, x.weeks, x.bonus) == (0, 0, 0) for x in t) and t[0].need == 3
    assert r.welcome(0) == r.welcome(1) == 3 and r.welcome(2) == 1


@pytest.mark.parametrize("later", [1, 2])
def test_what_was_shown_isn_t_taken_back(later):
    a, b = play(2, level=lambda n: later if n else 0)
    assert a.weeks == 2 and b.weeks == 1  # "this week and the next" still brings the point


def test_joined_in_the_middle_of_a_week():
    joined = r.shift(MON, 2)
    day = datetime.fromisoformat(joined) + timedelta(days=7)
    assert r.task([], r.shift(joined, 6), joined, joined) is None
    assert r.task([], day.strftime("%Y-%m-%d"), joined, joined).need == 3
