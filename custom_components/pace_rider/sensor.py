"""Sensors: the account, fitness, today, pace and rides."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfMass, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import ACCESS_BASIC, ACCESS_FULL
from .coordinator import XertConfigEntry, XertHub
from .entity import ACCOUNT, XertEntity
from .models import Day, Fitness, Pace, Ride, Today

PARALLEL_UPDATES = 0

XSS = "XSS"
MAX_STATE = 255
STATUSES = ["very_fresh", "fresh", "tired", "very_tired", "detraining"]
LEVELS = ["untrained", "recreational", "trained", "competitive", "elite", "pro_level"]
PACE_STATES = ["behind", "slightly_behind", "on_pace", "ahead", "no_data"]
OUTLOOKS = ["on_track", "at_risk"]


@dataclass(frozen=True, kw_only=True)
class XertSensorDescription(SensorEntityDescription):
    """A sensor and where its value comes from."""

    device: str
    group: str
    value: Callable[[Any], Any]
    basic: bool = False
    digits: int | None = None
    pace: str | None = None  # Only for this kind of pace.
    today: bool = False  # Only right on the day it was read for.


def _number(device: str, group: str, key: str, unit: str | None, digits: int, value: Callable[[Any], Any], **more: Any):
    return XertSensorDescription(
        device=device,
        group=group,
        key=key,
        native_unit_of_measurement=unit,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0 if unit == XSS else digits,
        digits=digits,
        value=value,
        **more,
    )


def _choice(device: str, group: str, key: str, options: list[str], value: Callable[[Any], Any], **more: Any):
    return XertSensorDescription(
        device=device,
        group=group,
        key=key,
        device_class=SensorDeviceClass.ENUM,
        options=options,
        value=value,
        **more,
    )


def _text(device: str, group: str, key: str, value: Callable[[Any], Any], **more: Any):
    return XertSensorDescription(device=device, group=group, key=key, value=value, **more)


def _time(device: str, group: str, key: str, value: Callable[[Any], Any], **more: Any):
    return _text(device, group, key, value, device_class=SensorDeviceClass.TIMESTAMP, **more)


def _fitness(key: str, unit: str | None, digits: int, value: Callable[[Fitness], Any], **more: Any):
    return _number("fitness", "fitness", key, unit, digits, value, **more)


def _today(key: str, value: Callable[[Today], Any]):
    return _number("today", "today", key, XSS, 1, value, basic=True, today=True)


def _this_week(days: tuple[Day, ...]) -> list[Day]:
    """Monday to Sunday."""
    today = dt_util.now().date()
    monday = today - timedelta(days=today.weekday())
    return [day for day in days if monday <= day.day < monday + timedelta(days=7)]


def _week_done(days: tuple[Day, ...]) -> float | None:
    return sum(day.done for day in week) if (week := _this_week(days)) else None


def _week_planned(days: tuple[Day, ...]) -> float | None:
    """Targets, and what is on the calendar where Xert gives no target yet."""
    if not (week := _this_week(days)):
        return None
    return sum((day.planned if day.target is None else day.target) or 0 for day in week)


def is_over(data: Today) -> bool:
    """Whether these figures are for a past day. Xert follows the rider's profile, so its day can be ahead of ours."""
    return data.day is None or data.day < dt_util.now().date()


def _last_ride(value: Callable[[Ride], Any]) -> Callable[[tuple[Ride, ...]], Any]:
    return lambda rides: value(rides[0]) if rides else None


def _percent(pace: Pace) -> float | None:
    return None if pace.completion is None else pace.completion * 100


HOURS: dict[str, Any] = {"device_class": SensorDeviceClass.DURATION}
POWER: dict[str, Any] = {"device_class": SensorDeviceClass.POWER, "basic": True}

SENSORS = (
    _choice("fitness", "fitness", "status", STATUSES, lambda f: f.status, basic=True),
    _choice("fitness", "fitness", "level", LEVELS, lambda f: f.level),
    _fitness("stars", None, 1, lambda f: f.stars),
    _fitness("threshold_power", UnitOfPower.WATT, 0, lambda f: f.threshold, **POWER),
    _fitness("lower_threshold_power", UnitOfPower.WATT, 0, lambda f: f.lower_threshold, **POWER),
    _fitness("peak_power", UnitOfPower.WATT, 0, lambda f: f.peak_power, **POWER),
    # HA's energy class is for meters, and doesn't allow a measurement.
    _fitness("high_intensity_energy", UnitOfEnergy.KILO_JOULE, 1, lambda f: f.high_intensity, basic=True),
    _fitness("weight", UnitOfMass.KILOGRAMS, 1, lambda f: f.weight, device_class=SensorDeviceClass.WEIGHT, basic=True),
    _fitness("training_load", XSS, 1, lambda f: f.training.total, basic=True),
    _fitness("recovery_load", XSS, 1, lambda f: f.recovery.total),
    _fitness("form", XSS, 1, lambda f: f.form, entity_registry_enabled_default=False),
    _fitness("recovery_time", UnitOfTime.HOURS, 0, lambda f: f.recovery_hours, **HOURS),
    _today("target", lambda t: t.target.total),
    _today("done", lambda t: t.done.total),
    _today("left", lambda t: t.left.total),
    _today("target_low", lambda t: t.target.low),
    _today("target_high", lambda t: t.target.high),
    _today("target_peak", lambda t: t.target.peak),
    _today("done_low", lambda t: t.done.low),
    _today("done_high", lambda t: t.done.high),
    _today("done_peak", lambda t: t.done.peak),
    _number("today", "week", "week_done", XSS, 1, _week_done),
    _number("today", "week", "week_planned", XSS, 1, _week_planned),
    _text(
        "today", "today", "workout_of_the_day", lambda t: t.workout.name if t.workout else None, basic=True, today=True
    ),
    _text("today", "today", "reason", lambda t: t.reason, today=True),
    _choice("pace", "pace", "state", PACE_STATES, lambda p: p.state),
    _number("pace", "pace", "difference", XSS, 1, lambda p: p.xss, pace="pacer"),
    _number("pace", "pace", "difference_hours", UnitOfTime.HOURS, 1, lambda p: p.hours, pace="pacer", **HOURS),
    _number("pace", "pace", "plan_day", None, 0, lambda p: p.day, pace="plan"),
    _number("pace", "pace", "plan_completion", PERCENTAGE, 0, _percent, pace="plan"),
    _choice("pace", "pace", "plan_outlook", OUTLOOKS, lambda p: p.outlook, pace="plan"),
    _text("rides", "rides", "last_ride", _last_ride(lambda r: r.name), basic=True),
    _number("rides", "rides", "last_ride_load", XSS, 1, _last_ride(lambda r: r.xss), basic=True),
    _time("rides", "rides", "last_ride_time", _last_ride(lambda r: r.start), basic=True),
    _time("rides", "fitness", "last_breakthrough", lambda f: f.last_breakthrough),
)

ACCOUNT_SENSORS = (
    SensorEntityDescription(key="access", device_class=SensorDeviceClass.ENUM, options=[ACCESS_FULL, ACCESS_BASIC]),
    SensorEntityDescription(key="last_update", device_class=SensorDeviceClass.TIMESTAMP),
    SensorEntityDescription(
        key="sign_in_expires", device_class=SensorDeviceClass.TIMESTAMP, entity_registry_enabled_default=False
    ),
)

# Which device a key belongs to. No two devices share a key.
DEVICE_OF = {d.key: d.device for d in SENSORS} | {d.key: ACCOUNT for d in ACCOUNT_SENSORS}


async def async_setup_entry(
    hass: HomeAssistant, entry: XertConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add what the account can fill."""
    hub = entry.runtime_data
    can_fill = [d for d in SENSORS if d.basic or hub.access != ACCESS_BASIC]
    async_add_entities(
        XertAccountSensor(hub, description)
        for description in ACCOUNT_SENSORS
        # Full access renews itself every hour, so its expiry says nothing.
        if description.key != "sign_in_expires" or hub.access == ACCESS_BASIC
    )
    async_add_entities(XertSensor(hub, description) for description in can_fill if not description.pace)

    if not (pace := hub.groups.get("pace")):
        return
    added: set[str] = set()

    @callback
    def add_for_this_kind() -> None:
        """A plan can start or end at any time."""
        kind = pace.data.kind if pace.data else None
        if kind and kind not in added:
            added.add(kind)
            async_add_entities(XertSensor(hub, description) for description in can_fill if description.pace == kind)

    add_for_this_kind()
    entry.async_on_unload(pace.async_add_listener(add_for_this_kind))


class XertSensor(XertEntity, SensorEntity):
    """A value from Xert."""

    entity_description: XertSensorDescription
    _unrecorded_attributes = frozenset({"full_text"})

    def __init__(self, hub: XertHub, description: XertSensorDescription) -> None:
        super().__init__(hub, description.group, "sensor", description.device, description.key)
        self.entity_description = description

    async def async_added_to_hass(self) -> None:
        """At midnight, yesterday's figures stop being today's."""
        await super().async_added_to_hass()
        if self.entity_description.device == "today":
            self.async_on_remove(async_track_time_change(self.hass, self._midnight, 0, 0, 0))

    @callback
    def _midnight(self, now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Whether the value applies to what the rider follows now."""
        kind = self.entity_description.pace
        return super().available and (kind is None or self.coordinator.data.kind == kind)

    @property
    def native_value(self) -> str | float | date | datetime | None:
        """Return the value."""
        value = self._value()
        if isinstance(value, str) and len(value) > MAX_STATE:
            return value[: MAX_STATE - 1] + "…"
        return value

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Keep the whole text when the state can't hold it."""
        value = self._value()
        return {"full_text": value} if isinstance(value, str) and len(value) > MAX_STATE else None

    def _value(self) -> Any:
        description, data = self.entity_description, self.coordinator.data
        if data is None or (description.today and is_over(data)):
            return None
        value = description.value(data)
        if value is None:
            return None
        if description.options is not None:
            option = str(value).lower().replace(" ", "_").replace("-", "_")
            return option if option in description.options else None
        if description.digits is not None:
            # Rounding to 0 digits gives a whole number, others keep their decimal.
            return round(value) if description.digits == 0 else round(float(value), description.digits)
        return value


class XertAccountSensor(XertEntity, SensorEntity):
    """How the account itself is doing. Always available, as it matters most when nothing else is."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: XertHub, description: SensorEntityDescription) -> None:
        super().__init__(hub, "fitness", "sensor", ACCOUNT, description.key)
        self.entity_description = description

    async def async_added_to_hass(self) -> None:
        """Follow every group."""
        await super().async_added_to_hass()
        for group in self._hub.groups.values():
            if group is not self.coordinator:
                self.async_on_remove(group.async_add_listener(self._handle_coordinator_update))

    @property
    def available(self) -> bool:
        """Always."""
        return True

    @property
    def native_value(self) -> str | datetime | None:
        """Return the value."""
        match self.entity_description.key:
            case "access":
                return self._hub.access
            case "last_update":
                return self._hub.oldest_success
            case _:
                return datetime.fromtimestamp(self._hub.entry.data["token"]["expires_at"], UTC)
