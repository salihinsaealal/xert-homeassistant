"""Xert's replies as plain values. Anything Xert leaves out is None.

Has no Home Assistant imports, so it can be tested and read on its own.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any, Literal

STAT_KEYS = (
    "threshold_power",
    "lower_threshold_power",
    "high_intensity_energy",
    "peak_power",
    "training_load",
    "recovery_load",
    "form",
)
ZONES = ("behind", "on_pace", "ahead")
PLAN_STATES = {"BEHIND": "behind", "SLIGHTLY_BEHIND": "slightly_behind", "ON_PACE": "on_pace"}
# Xert has no "ahead" for plans. Above 110% of the plan is our own rule.
PLAN_AHEAD = 1.1


@dataclass(frozen=True)
class Load:
    """XSS by system."""

    low: float | None = None
    high: float | None = None
    peak: float | None = None
    total: float | None = None


@dataclass(frozen=True)
class Fitness:
    """The rider's fitness now."""

    status: str | None = None
    stars: float | None = None
    level: str | None = None
    threshold: float | None = None
    lower_threshold: float | None = None
    high_intensity: float | None = None
    peak_power: float | None = None
    weight: float | None = None
    training: Load = field(default_factory=Load)
    recovery: Load = field(default_factory=Load)
    form: float | None = None
    recovery_hours: int | None = None
    last_breakthrough: datetime | None = None


@dataclass(frozen=True)
class Workout:
    """A workout Xert planned or suggests."""

    name: str
    path: str | None = None
    description: str | None = None
    duration: float | None = None
    xss: float | None = None
    difficulty: float | None = None
    rating: str | None = None
    suitability: str | None = None
    fit: str | None = None


@dataclass(frozen=True)
class Today:
    """Today's training. `day` says which day Xert means by that."""

    day: date | None = None
    target: Load = field(default_factory=Load)
    done: Load = field(default_factory=Load)
    left: Load = field(default_factory=Load)
    source: str | None = None
    reason: str | None = None
    workout: Workout | None = None
    suggestions: tuple[Workout, ...] = ()
    forecast_ai: bool = False


@dataclass(frozen=True)
class Pace:
    """Behind or ahead. Minus is behind."""

    kind: Literal["pacer", "plan"]
    state: str = "no_data"
    position: float = 0.0
    xss: float | None = None
    hours: float | None = None
    tomorrow: float | None = None
    completion: float | None = None
    day: int | None = None
    total_days: int | None = None
    outlook: str | None = None
    starts_in: int | None = None
    summary: str | None = None


@dataclass(frozen=True)
class Day:
    """A calendar day."""

    day: date
    target: float | None
    planned: float | None
    done: float
    kind: Literal["target", "planned", "rest", "none"]


@dataclass(frozen=True)
class Ride:
    """A completed ride."""

    name: str
    start: datetime | None = None
    xss: float | None = None
    duration: float | None = None
    path: str | None = None


@dataclass(frozen=True)
class LastRide:
    """How the newest ride went. `deep` is the share of the high intensity energy used, 0 to 1."""

    name: str
    day: date | None = None
    xss: float | None = None
    rating: str | None = None
    deep: float | None = None
    limit: bool = False
    time: float | None = None
    power: float | None = None


# Best power: seconds and watts.
type Curve = tuple[tuple[int, float], ...]


@dataclass(frozen=True)
class Performance:
    """What the rides show. Any part can be missing."""

    last_ride: LastRide | None = None
    medal: str | None = None
    curve: Curve = ()
    ride_curve: Curve = ()
    new_best: tuple[int, float] | None = None


@dataclass(frozen=True)
class Point:
    """Fitness after a ride, or as a plan foresees it."""

    day: date
    path: str | None
    planned: bool
    breakthrough: bool
    values: dict[str, float]


# Reading single values


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _items(value: Any) -> list[Mapping[str, Any]]:
    return [item for item in value if isinstance(item, Mapping)] if isinstance(value, list) else []


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return value


def _text(value: Any) -> str | None:
    return (value.strip() or None) if isinstance(value, str) else None


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        return None


def _time(value: Any) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _load(value: Any) -> Load:
    parts = _map(value)
    return Load(*(_number(parts.get(key)) for key in ("low", "high", "peak", "total")))


def _add(values: Iterable[float | None]) -> float:
    """Add up what is known. A ride without power has no load."""
    return round(sum(value for value in values if value is not None), 2)


def _limit(position: float) -> float:
    return max(-1.0, min(1.0, position))


# Fitness


def _signature(value: Any) -> dict[str, float | None]:
    parts = _map(value)
    return {
        "threshold": _number(parts.get("ftp")),
        "lower_threshold": _number(parts.get("ltp")),
        "high_intensity": _number(parts.get("hie")),
        "peak_power": _number(parts.get("pp")),
    }


def parse_fitness(user: Mapping[str, Any], status: Mapping[str, Any]) -> Fitness:
    """Read user and training/status."""
    training, recovery = _load(status.get("training_load")), _load(status.get("recovery_load"))
    form = None
    if training.total is not None and recovery.total is not None:
        form = training.total - recovery.total
    days = [n for n in map(_number, _map(status.get("recovery_days")).values()) if n is not None]
    return Fitness(
        status=_text(status.get("freshness")) or _text(user.get("freshness")),
        stars=_number(status.get("stars")),
        level=_text(status.get("level")),
        **_signature(user.get("signature")),
        weight=_number(user.get("weight")),
        training=training,
        recovery=recovery,
        form=form,
        recovery_hours=round(max(days) * 24) if days else None,
        last_breakthrough=_time(_map(user.get("last_breakthrough")).get("start_date")),
    )


# Today


def _workout_of_the_day(value: Any) -> Workout | None:
    parts = _map(value)
    if not (name := _text(parts.get("name"))):
        return None
    return Workout(
        name,
        path=_text(parts.get("workout_id")),
        description=_text(parts.get("description")),
        difficulty=_number(parts.get("difficulty")),
    )


def _suggestion(parts: Mapping[str, Any]) -> Workout:
    return Workout(
        name=_text(parts.get("name")) or "Workout",
        path=_text(parts.get("path")),
        duration=_number(parts.get("duration")),
        xss=_load(parts.get("xss")).total,
        difficulty=_number(parts.get("difficulty")),
        rating=_text(parts.get("rating")),
        suitability=_text(parts.get("suitability")),
        fit=_text(parts.get("fit")),
    )


def parse_today(targets: Mapping[str, Any], today_reply: Mapping[str, Any]) -> Today:
    """Read training/targets and training/today."""
    day = next((item for item in _items(targets.get("days")) if item.get("today")), {})
    reason = _map(_map(today_reply.get("targets")).get("reason"))
    return Today(
        day=_day(day.get("date")),
        target=_load(day.get("daily")),
        done=_load(day.get("completed")),
        left=_load(day.get("remaining")),
        source=_text(day.get("source")),
        reason=_text(reason.get("summary")),
        workout=_workout_of_the_day(today_reply.get("workout_of_the_day")),
        suggestions=tuple(_suggestion(item) for item in _items(today_reply.get("suggestions"))),
        forecast_ai=_map(today_reply.get("program")).get("forecast_ai") is True,
    )


def parse_load_done(targets: Mapping[str, Any]) -> dict[date, float]:
    """Read what was done each day from training/targets."""
    loads = ((_day(item.get("date")), _load(item.get("completed")).total) for item in _items(targets.get("days")))
    return {day: load for day, load in loads if day and load is not None}


# Behind or ahead


def parse_pacer(reply: Mapping[str, Any], program: Mapping[str, Any] | None, today: date) -> Pace:
    """Read training/pacer. Xert's deficit is positive when behind; ours is negative."""
    starts_on = _day(_map(_map(program).get("upcoming_plan")).get("starts_on"))
    needle, zone = _number(reply.get("needle")), reply.get("zone")
    deficit = _map(reply.get("deficit"))
    total, hours = _number(deficit.get("total")), _number(deficit.get("hours"))
    return Pace(
        kind="pacer",
        state=zone if zone in ZONES and needle is not None else "no_data",
        position=_limit(needle or 0.0),
        xss=None if total is None else 0 - total,
        hours=None if hours is None or total is None else math.copysign(abs(hours), 0 - total),
        tomorrow=_number(_map(reply.get("tomorrow")).get("needle")),
        starts_in=(starts_on - today).days if starts_on and starts_on > today else None,
        summary=_text(reply.get("summary")),
    )


def parse_plan(reply: Mapping[str, Any]) -> Pace:
    """Read plan/progress."""
    adherence, plan = _map(reply.get("adherence")), _map(reply.get("plan"))
    completion = _number(adherence.get("completion"))
    state = PLAN_STATES.get(adherence.get("label") or "", "no_data")
    if completion is None:
        state = "no_data"
    elif state == "on_pace" and completion > PLAN_AHEAD:
        state = "ahead"
    outlook = _text(_map(reply.get("projection")).get("label"))
    day, total_days = _number(plan.get("day")), _number(plan.get("total_days"))
    return Pace(
        kind="plan",
        state=state,
        position=0.0 if state == "no_data" or completion is None else _limit((completion - 1) / 0.6),
        completion=completion,
        day=None if day is None else int(day),
        total_days=None if total_days is None else int(total_days),
        outlook=outlook.lower() if outlook else None,
        summary=_text(_map(reply.get("headline")).get("text")),
    )


# The week, rides and history


def _calendar_loads(value: Any) -> list[float]:
    """Loads of the rider's main sport. Others have targets of their own."""
    loads = (_load(item.get("xss")).total for item in _items(value) if item.get("other_profile") is not True)
    return [load for load in loads if load is not None]


def parse_week(calendar: Mapping[str, Any]) -> tuple[Day, ...]:
    """Read calendar."""
    days = []
    for item in _items(calendar.get("days")):
        if not (day := _day(item.get("date"))):
            continue
        target = _load(item.get("target")).total
        planned = _calendar_loads(item.get("planned"))
        kind: Literal["target", "planned", "rest", "none"]
        if target is not None:
            kind = "target" if target > 0 else "rest"
        else:
            kind = "planned" if planned else "none"
        done = _add(_calendar_loads(item.get("completed")))
        days.append(Day(day, target, _add(planned) if planned else None, done, kind))
    return tuple(days)


RUNNING = ("run", "walk", "hik")
CYCLING = ("cycl", "bik", "ride")


def _is_other_sport(kind: str | None, sport: str | None) -> bool:
    """Whether an activity is clearly not for this sport's target. Xert has cycling and running profiles."""
    others = CYCLING if "run" in (sport or "").lower() else RUNNING
    return any(word in (kind or "").lower() for word in others)


def _visible_rides(reply: Mapping[str, Any], sport: str | None) -> list[tuple[Ride, Mapping[str, Any]]]:
    """Rides, newest first, with Xert's summary of each. A run isn't a ride, unless running is the sport."""
    rides = []
    for item in _items(reply.get("activities")):
        summary = _map(item.get("summary"))
        if summary.get("is_hidden") is True or _is_other_sport(_text(summary.get("activity_type")), sport):
            continue
        ride = Ride(
            name=_text(item.get("name")) or "Ride",
            start=_time(item.get("start_date")),
            xss=_load(summary.get("xss")).total,
            duration=_number(summary.get("duration")),
            path=_text(item.get("path")),
        )
        rides.append((ride, summary))
    oldest = datetime.min.replace(tzinfo=UTC)
    return sorted(rides, key=lambda pair: pair[0].start or oldest, reverse=True)


def parse_rides(reply: Mapping[str, Any], sport: str | None = None) -> tuple[Ride, ...]:
    """Read activity, asked for with details."""
    return tuple(ride for ride, _ in _visible_rides(reply, sport))


def parse_history(reply: Mapping[str, Any], tz: tzinfo = UTC) -> tuple[Point, ...]:
    """Read fitness/history, oldest first."""
    points = []
    for item in _items(reply.get("points")):
        if not (moment := _time(item.get("date"))):
            continue
        signature = _signature(item.get("signature"))
        values = {
            "threshold_power": signature["threshold"],
            "lower_threshold_power": signature["lower_threshold"],
            "high_intensity_energy": signature["high_intensity"],
            "peak_power": signature["peak_power"],
            "training_load": _load(item.get("training_load")).total,
            "recovery_load": _load(item.get("recovery_load")).total,
            "form": _number(item.get("form")),
        }
        point = Point(
            day=moment.astimezone(tz).date(),
            path=_text(item.get("path")),
            planned=item.get("planned") is True,
            breakthrough=item.get("breakthrough") is True,
            values={key: value for key, value in values.items() if value is not None},
        )
        points.append((moment, point))
    return tuple(point for _, point in sorted(points, key=lambda pair: pair[0]))


# Performance

BEST_NEAR = 300  # With several new bests, the one nearest to five minutes is shown.


def _best(reply: Mapping[str, Any]) -> list[tuple[int, float, str | None]]:
    """Read fitness/power-curve: seconds, watts, and the ride it came from. Shortest first."""
    best = []
    for item in _items(reply.get("best")):
        seconds, power = _number(item.get("duration")), _number(item.get("power"))
        if seconds and power and seconds > 0 and power > 0:
            best.append((int(seconds), power, _text(_map(item.get("activity")).get("path"))))
    return sorted(best, key=lambda point: point[0])


def parse_performance(
    ride: Ride | None,
    breakthroughs: Mapping[str, Any],
    curve: Mapping[str, Any],
    ride_curve: Mapping[str, Any],
    analysis: Mapping[str, Any],
    tz: tzinfo = UTC,
) -> Performance:
    """Read what the newest ride and the last 90 days show. A call without an answer is an empty mapping."""
    last = None
    if ride:
        found = _map(analysis.get("breakthrough"))
        at = _map(found.get("at"))
        deep = _number(at.get("energy_used"))
        last = LastRide(
            name=ride.name,
            day=ride.start.astimezone(tz).date() if ride.start else None,
            xss=ride.xss,
            rating=_text(_map(analysis.get("dose")).get("rating")),
            deep=None if deep is None else max(0.0, min(1.0, deep)),
            limit=found.get("happened") is True,
            time=_number(at.get("time")),
            power=_number(at.get("power")),
        )
    best = _best(curve)
    new = [(seconds, power) for seconds, power, path in best if ride and ride.path and path == ride.path]
    medals = [
        (moment, _text(item.get("medal")))
        for item in _items(breakthroughs.get("breakthroughs"))
        if (moment := _time(item.get("start_date")))
    ]
    return Performance(
        last_ride=last,
        medal=max(medals, key=lambda pair: pair[0])[1] if medals else None,
        curve=tuple((seconds, power) for seconds, power, _ in best),
        ride_curve=tuple((seconds, power) for seconds, power, _ in _best(ride_curve)),
        new_best=min(new, key=lambda point: abs(math.log(point[0] / BEST_NEAR))) if new else None,
    )


# Basic access


def parse_basic(
    info: Mapping[str, Any], activities: Mapping[str, Any], today: date, tz: tzinfo = UTC
) -> tuple[Fitness, Today, Ride | None]:
    """Read training_info and recent activities, all a client key can reach."""
    rides = _visible_rides(activities, _text(info.get("sport")))
    todays = [
        _load(summary.get("xss"))
        for ride, summary in rides
        # A flagged ride is left out of Xert's own figures.
        if summary.get("flag") is not True and ride.start and ride.start.astimezone(tz).date() == today
    ]
    done = Load(*(_add(getattr(load, key) for load in todays) for key in ("low", "high", "peak", "total")))
    target = _load(info.get("target_xss"))
    parts = [
        None if (wanted := getattr(target, key)) is None else round(max(wanted - getattr(done, key), 0), 2)
        for key in ("low", "high", "peak")
    ]
    known = [part for part in parts if part is not None]
    fitness = Fitness(
        status=_text(info.get("status")),
        **_signature(info.get("signature")),
        weight=_number(info.get("weight")),
        training=_load(info.get("tl")),
    )
    return (
        fitness,
        Today(
            day=today,
            target=target,
            done=done,
            left=Load(*parts, _add(known) if known else None),
            source=_text(info.get("source")),
            workout=_workout_of_the_day(info.get("wotd")),
        ),
        rides[0][0] if rides else None,
    )


def parse_basic_loads(
    info: Mapping[str, Any], activities: Mapping[str, Any], first: date, last: date, tz: tzinfo = UTC
) -> dict[date, float]:
    """Read what was done on each day from recent activities, for as far back as the reply is complete."""
    loads: dict[date, float] = {}
    for ride, summary in _visible_rides(activities, _text(info.get("sport"))):
        if ride.start and summary.get("flag") is not True:
            day = ride.start.astimezone(tz).date()
            loads[day] = loads.get(day, 0) + (ride.xss or 0)
    if activities.get("next_cursor"):
        first = max(first, min(loads, default=last) + timedelta(days=1))
    days = (first + timedelta(days=n) for n in range((last - first).days + 1))
    return {day: round(loads.get(day, 0), 2) for day in days}
