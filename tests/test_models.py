"""Xert's replies become plain values, whatever is missing from them."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from custom_components.pace_rider import models as m

from .common import fixture

TODAY = date(2026, 12, 23)
PROGRAM = {"forecast_ai": False, "upcoming_plan": None}


def test_fitness():
    fitness = m.parse_fitness(fixture("user"), fixture("status"))
    assert (fitness.status, fitness.stars, fitness.level) == ("Fresh", 3.4, "Competitive")
    assert (fitness.threshold, fitness.lower_threshold, fitness.high_intensity, fitness.peak_power) == (
        268.4,
        214.2,
        22.4,
        1090.6,
    )
    assert (fitness.weight, fitness.training.total, fitness.recovery.total) == (70.5, 92.0, 71.5)
    assert fitness.form == pytest.approx(20.5)  # Xert's own example: training load minus recovery load
    assert fitness.last_breakthrough == datetime(2026, 12, 1, 6, 30, tzinfo=UTC)


def test_blocked_breakthrough_is_none():
    user = fixture("user") | {"last_breakthrough": {"blocked": True, "note": "n"}}
    assert m.parse_fitness(user, fixture("status")).last_breakthrough is None


def test_recovery_hours_is_longest():
    assert m.parse_fitness(fixture("user"), fixture("status")).recovery_hours == 14


def test_today():
    today = m.parse_today(fixture("targets"), fixture("today"))
    assert today.target == m.Load(80, 9, 3, 92)
    assert today.done == m.Load(50, 4, 0, 54)
    assert today.left == m.Load(30, 5, 3, 38)
    assert today.reason.startswith("You are behind pace")
    assert today.forecast_ai is False
    assert (today.workout.name, today.workout.path) == ("Steady tempo", "wo1")
    assert [w.name for w in today.suggestions] == ["Steady tempo", "Short climbs", "Long easy"]
    first = today.suggestions[0]
    assert (first.duration, first.xss, first.difficulty, first.rating, first.fit) == (
        3600,
        51.5,
        52,
        "Moderate",
        "Good",
    )


def test_today_uses_the_reply_date():
    targets = fixture("targets")
    targets["days"].insert(0, targets["days"][0] | {"date": "2026-12-22", "today": False, "daily": None})
    today = m.parse_today(targets, fixture("today"))
    assert today.day == TODAY
    assert today.target.total == 92


def test_no_workout_of_the_day():
    for none in (None, {"type": "None"}, {"name": "", "type": "None"}):
        assert m.parse_today(fixture("targets"), fixture("today") | {"workout_of_the_day": none}).workout is None


def test_pacer():
    pace = m.parse_pacer(fixture("pacer"), PROGRAM, TODAY)
    assert (pace.kind, pace.state, pace.position) == ("pacer", "behind", -0.52)
    assert (pace.xss, pace.hours, pace.tomorrow) == (-218, -3.9, -0.66)
    assert pace.starts_in is None
    assert pace.summary == "218 XSS behind pace."


@pytest.mark.parametrize("hours", [5.2, -5.2])
def test_pacer_ahead(hours):
    reply = fixture("pacer") | {
        "needle": 0.7,
        "zone": "ahead",
        "deficit": {"total": -294, "hours": hours, "mode": "surplus"},
    }
    pace = m.parse_pacer(reply, PROGRAM, TODAY)
    assert (pace.state, pace.xss, pace.hours) == ("ahead", 294, 5.2)


def test_pacer_not_available():
    pace = m.parse_pacer({"available": False, "message": "On a plan"}, None, TODAY)
    assert (pace.state, pace.position, pace.xss) == ("no_data", 0.0, None)


def test_needle_stays_on_the_road():
    assert m.parse_pacer(fixture("pacer") | {"needle": -1.8}, PROGRAM, TODAY).position == -1.0


@pytest.mark.parametrize(
    ("label", "completion", "state", "position"),
    [
        ("BEHIND", 0.4, "behind", -1.0),
        ("SLIGHTLY_BEHIND", 0.7, "slightly_behind", -0.5),
        ("ON_PACE", 1.0, "on_pace", 0.0),
        ("ON_PACE", 1.1, "on_pace", 0.1667),
        ("ON_PACE", 1.2, "ahead", 0.3333),
        ("NO_DATA", None, "no_data", 0.0),
    ],
)
def test_plan(label, completion, state, position):
    reply = fixture("plan") | {"adherence": {"completion": completion, "label": label}}
    pace = m.parse_plan(reply)
    assert (pace.kind, pace.state, pace.completion) == ("plan", state, completion)
    assert pace.position == pytest.approx(position, abs=0.001)
    assert (pace.day, pace.total_days, pace.outlook) == (21, 240, "on_track")


def test_plan_without_adherence():
    pace = m.parse_plan(fixture("plan") | {"adherence": None, "projection": None})
    assert (pace.state, pace.outlook) == ("no_data", None)


def test_upcoming_plan_keeps_pacer():
    program = PROGRAM | {"upcoming_plan": {"type": "goal", "starts_on": "2026-12-28"}}
    pace = m.parse_pacer(fixture("pacer"), program, TODAY)
    assert (pace.kind, pace.starts_in, pace.state) == ("pacer", 5, "behind")


def week():
    return {d.day.isoformat(): d for d in m.parse_week(fixture("calendar"))}


def test_week_kinds():
    days = week()
    assert len(days) == 15
    assert (days["2026-12-21"].kind, days["2026-12-21"].target) == ("target", 68)
    assert (days["2026-12-22"].kind, days["2026-12-22"].target) == ("rest", 0)
    assert (days["2026-12-25"].kind, days["2026-12-25"].planned) == ("planned", 120)
    assert (days["2026-12-26"].kind, days["2026-12-26"].planned) == ("none", None)


def test_week_done_skips_other_sports():
    assert week()["2026-12-21"].done == 80


def test_null_total_xss_is_none():
    rides = {r.path: r for r in m.parse_rides(fixture("activity"))}
    assert rides["ride2"].xss is None
    assert week()["2026-12-22"].done == 0


def test_rides_newest_first():
    reply = fixture("activity")
    reply["activities"].reverse()
    first = m.parse_rides(reply)[0]
    assert (first.name, first.xss, first.duration) == ("Lunch ride", 54, 3600)
    assert first.start == datetime(2026, 12, 23, 11, 30, tzinfo=UTC)


def test_last_ride_is_not_a_run():
    reply = fixture("activity")
    reply["activities"][0]["summary"]["activity_type"] = "Running"
    assert m.parse_rides(reply, "Cycling")[0].name == "No power meter"
    assert m.parse_rides(reply, "Running")[0].name == "Lunch ride"
    assert m.parse_basic(fixture("training_info"), reply, TODAY)[2].name == "No power meter"


def test_load_by_day_stops_where_the_reply_does():
    reply = fixture("activity")
    first, last = date(2026, 12, 20), TODAY
    info = fixture("training_info")
    done = m.parse_basic_loads(info, reply, first, last)
    assert done == {
        date(2026, 12, 20): 0,
        date(2026, 12, 21): 80,
        date(2026, 12, 22): 0,
        date(2026, 12, 23): 54,
    }
    # With more pages, the oldest day may be incomplete and earlier ones are unknown.
    assert min(m.parse_basic_loads(info, reply | {"next_cursor": "x"}, first, last)) == date(2026, 12, 22)


def test_basic_done_sums_todays_rides():
    activities = fixture("activity")
    activities["activities"].append(
        activities["activities"][0] | {"path": "ride4", "start_date": "2026-12-23T16:00:00+00:00"}
    )
    fitness, today, ride = m.parse_basic(fixture("training_info"), activities, TODAY)
    assert (fitness.status, fitness.threshold, fitness.training.total) == ("Fresh", 268.4, 92.0)
    assert (fitness.stars, fitness.recovery.total, fitness.form) == (None, None, None)
    assert today.day == TODAY
    assert today.done == m.Load(100, 8, 0, 108)
    assert today.left == m.Load(0, 1, 3, 4)
    assert today.workout.name == "Steady tempo"
    assert ride.path == "ride4"


def test_basic_day_follows_the_riders_time_zone():
    """11:30 UTC on the 23rd is already the 24th in a zone 13 hours ahead."""
    ahead = timezone(timedelta(hours=13))
    _, today, _ = m.parse_basic(fixture("training_info"), fixture("activity"), date(2026, 12, 24), ahead)
    assert today.done.total == 54


@pytest.mark.parametrize(
    ("sport", "kind", "done"),
    [
        ("Cycling", "Running", 0),
        ("Cycling", "Trail Run", 0),
        ("Cycling", "Mountain Biking", 54),
        ("Cycling", None, 54),
        ("Running", "Cycling", 0),
        ("Running", "Virtual Ride", 0),
        ("Running", "Running", 54),
    ],
)
def test_basic_leaves_out_the_other_sport(sport, kind, done):
    """Today's target is for one sport. A run doesn't fill a cycling target."""
    activities = fixture("activity")
    activities["activities"][0]["activity_type"] = kind
    activities["activities"][0]["summary"]["activity_type"] = kind
    _, today, _ = m.parse_basic(fixture("training_info") | {"sport": sport}, activities, TODAY)
    assert today.done.total == done


def test_basic_without_rides():
    _, today, ride = m.parse_basic(fixture("training_info"), {"activities": []}, TODAY)
    assert today.done == m.Load(0, 0, 0, 0)
    assert today.left.total == 92
    assert ride is None


def test_history_last_point_of_day():
    points = m.parse_history(fixture("history"))
    assert [p.path for p in points if p.day == date(2026, 12, 21)] == ["ride1", "ride1b"]
    assert points[0].breakthrough
    assert [p.planned for p in points] == [False, False, False, False, True]
    assert points[2].values == {
        "threshold_power": 267.5,
        "lower_threshold_power": 213.5,
        "high_intensity_energy": 22.0,
        "peak_power": 1080.0,
        "training_load": 86,
        "recovery_load": 65,
        "form": 21.0,
    }
    assert set(points[2].values) == set(m.STAT_KEYS)


def test_unknown_fields_ignored():
    assert m.parse_fitness(fixture("user") | {"new": 1}, fixture("status") | {"new": {}}).stars == 3.4


@pytest.mark.parametrize("reply", [{}, {"days": None, "activities": None, "points": None, "signature": None}])
def test_missing_optional_fields_are_none(reply):
    assert m.parse_fitness(reply, reply) == m.Fitness()
    assert m.parse_today(reply, reply) == m.Today()
    assert m.parse_plan(reply).state == "no_data"
    assert m.parse_pacer(reply, None, TODAY).state == "no_data"
    assert m.parse_week(reply) == m.parse_rides(reply) == m.parse_history(reply) == ()


def test_text_where_a_number_should_be_is_none():
    assert m.parse_fitness({"weight": "n/a"}, {"stars": True}).weight is None
    assert m.parse_fitness({}, {"stars": True}).stars is None


# Performance


def performance(**changes):
    parts = {
        "breakthroughs": fixture("breakthroughs"),
        "curve": fixture("power_curve"),
        "ride_curve": fixture("power_curve"),
        "analysis": fixture("analysis"),
    } | changes
    ride = parts.pop("ride", m.parse_rides(fixture("activity"))[0])
    return m.parse_performance(ride, **parts)


def test_performance():
    found = performance()
    ride = found.last_ride
    assert (ride.name, ride.day, ride.xss, ride.rating) == ("Lunch ride", date(2026, 12, 23), 54, "Moderate")
    assert (ride.deep, ride.limit, ride.time, ride.power) == (0.58, False, 1440, 412)
    assert found.medal == "silver"
    assert found.curve[0] == (5, 902)
    assert len(found.curve) == len(found.ride_curve) == 8
    assert found.new_best == (300, 326)  # Three minutes was a new best too. Five says more.


def test_performance_when_all_is_missing():
    assert performance(ride=None, breakthroughs={}, curve={}, ride_curve={}, analysis={}) == m.Performance()
    ride = performance(breakthroughs={}, curve={}, ride_curve={}, analysis={}).last_ride
    assert (ride.name, ride.rating, ride.deep, ride.limit) == ("Lunch ride", None, None, False)


def test_performance_with_odd_values():
    odd = [
        {"duration": None, "power": 5},
        {"duration": 60, "power": "x"},
        {"duration": 0, "power": 9},
        "no",
        {"duration": 60, "power": 400},
    ]
    found = performance(curve={"best": odd}, analysis={"breakthrough": {"happened": True, "at": {"energy_used": 1.3}}})
    assert found.curve == ((60, 400),)
    assert found.new_best is None
    assert (found.last_ride.deep, found.last_ride.limit) == (1.0, True)
    assert performance(analysis={"breakthrough": {"at": None}, "dose": None}).last_ride.deep is None
