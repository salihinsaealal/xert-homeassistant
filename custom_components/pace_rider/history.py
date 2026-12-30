"""Past fitness and load: our own copy, and Home Assistant's statistics made from it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.recorder import DATA_INSTANCE
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import STAT_KEYS, Fitness, Point
from .repairs import async_sync_removal_notice

if TYPE_CHECKING:
    from .coordinator import XertHub

LOAD_DONE = "load_done"
ALL_KEYS = (*STAT_KEYS, LOAD_DONE)
XSS = "XSS"
# Key -> name, unit, and the kind of unit when HA can convert it.
STATISTICS: dict[str, tuple[str, str, str | None]] = {
    "threshold_power": ("Threshold power", UnitOfPower.WATT, "power"),
    "lower_threshold_power": ("Lower threshold power", UnitOfPower.WATT, "power"),
    "high_intensity_energy": ("High intensity energy", UnitOfEnergy.KILO_JOULE, "energy"),
    "peak_power": ("Peak power", UnitOfPower.WATT, "power"),
    "training_load": ("Training load", XSS, None),
    "recovery_load": ("Recovery load", XSS, None),
    "form": ("Form", XSS, None),
    LOAD_DONE: ("Load done", XSS, None),
}

# Xert's terms: without a valid sign-in, its data may be kept for 30 days.
KEEP_WITHOUT_SIGN_IN = timedelta(days=30)
WARN_AFTER = timedelta(days=23)


class HistoryStore:
    """One value a day for each key. Days without a ride are left out."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True)
        self.days: dict[str, dict[str, float]] = {}
        self.invalid_since: datetime | None = None

    async def async_load(self) -> None:
        """Read the copy."""
        data = await self._store.async_load() or {}
        self.days = data.get("days", {})
        since = data.get("auth_invalid_since")
        self.invalid_since = dt_util.parse_datetime(since) if since else None

    async def _async_save(self) -> None:
        since = self.invalid_since.isoformat() if self.invalid_since else None
        await self._store.async_save({"days": self.days, "auth_invalid_since": since})

    async def _async_replace(self, days: dict[str, dict[str, float]]) -> bool:
        days = {day: values for day, values in sorted(days.items()) if values}
        if days == self.days:
            return False
        self.days = days
        await self._async_save()
        return True

    async def async_merge(self, points: Sequence[Point], window_start: date) -> bool:
        """Replace every day from window_start on, so rides deleted in Xert disappear here."""
        start = window_start.isoformat()
        days = {
            day: values if day < start else {key: value for key, value in values.items() if key == LOAD_DONE}
            for day, values in self.days.items()
        }
        for point in points:  # Oldest first, so the last ride of a day stays.
            if not point.planned and point.day >= window_start:
                day = days.setdefault(point.day.isoformat(), {})
                days[point.day.isoformat()] = {**day, **point.values}
        return await self._async_replace(days)

    async def async_merge_load_done(self, loads: Mapping[date, float]) -> bool:
        """Set the load done on these days. None done is left out."""
        days = {day: dict(values) for day, values in self.days.items()}
        for day, load in loads.items():
            values = days.setdefault(day.isoformat(), {})
            values.pop(LOAD_DONE, None)
            if load > 0:
                values[LOAD_DONE] = load
        return await self._async_replace(days)

    async def async_set_sign_in_valid(self, valid: bool) -> None:
        """Remember since when the sign-in hasn't worked."""
        if valid == (self.invalid_since is None):
            return
        self.invalid_since = None if valid else dt_util.utcnow()
        await self._async_save()

    async def async_clear(self) -> None:
        """Forget all days, but not that the sign-in doesn't work."""
        await self._async_replace({})

    async def async_remove(self) -> None:
        """Delete the copy."""
        await self._store.async_remove()


def fitness_point(day: date, fitness: Fitness) -> Point:
    """Return a day's reading, for accounts that can't ask Xert for history, and for today in graphs."""
    values = {
        "threshold_power": fitness.threshold,
        "lower_threshold_power": fitness.lower_threshold,
        "high_intensity_energy": fitness.high_intensity,
        "peak_power": fitness.peak_power,
        "training_load": fitness.training.total,
        "recovery_load": fitness.recovery.total,
        "form": fitness.form,
    }
    known = {key: value for key, value in values.items() if value is not None}
    return Point(day, None, planned=False, breakthrough=False, values=known)


def statistic_id(prefix: str, key: str) -> str:
    """Return the ID of a statistic."""
    return f"{DOMAIN}:{prefix}_{key}"


@callback
def async_clear_statistics(hass: HomeAssistant, prefix: str) -> None:
    """Remove an account's statistics."""
    if DATA_INSTANCE in hass.data:
        get_instance(hass).async_clear_statistics([statistic_id(prefix, key) for key in ALL_KEYS])


@callback
def async_import(hass: HomeAssistant, hub: XertHub, store: HistoryStore) -> None:
    """Write the statistics again from our copy. HA can't delete single days."""
    if DATA_INSTANCE not in hass.data:
        return
    async_clear_statistics(hass, hub.prefix)
    for key, (name, unit, unit_class) in STATISTICS.items():
        rows = [
            StatisticData(start=dt_util.start_of_local_day(date.fromisoformat(day)), mean=value, min=value, max=value)
            for day, values in store.days.items()
            if (value := values.get(key)) is not None
        ]
        if not rows:
            continue
        metadata = StatisticMetaData(
            mean_type=StatisticMeanType.ARITHMETIC,
            has_sum=False,
            name=f"{hub.display_name} {name}",
            source=DOMAIN,
            statistic_id=statistic_id(hub.prefix, key),
            unit_class=unit_class,
            unit_of_measurement=unit,
        )
        async_add_external_statistics(hass, metadata, rows)


async def async_daily_check(hass: HomeAssistant, now: datetime | None = None) -> None:
    """Remove the data of accounts whose sign-in has been invalid for too long, after a warning.

    Such an account often isn't loaded, so this also works without it.
    """
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            store = entry.runtime_data.store
        else:
            store = HistoryStore(hass, entry.entry_id)
            await store.async_load()
        since = store.invalid_since
        age = dt_util.utcnow() - since if since else timedelta(0)
        if age >= KEEP_WITHOUT_SIGN_IN and store.days:
            await store.async_clear()
            async_clear_statistics(hass, entry.data["prefix"])
        warn = since and store.days and age >= WARN_AFTER
        async_sync_removal_notice(hass, entry, since + KEEP_WITHOUT_SIGN_IN if since and warn else None)
