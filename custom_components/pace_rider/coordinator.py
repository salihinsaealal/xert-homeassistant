"""Fetches each group of data on its own schedule, and remembers what went wrong."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import XertAuthError, XertClient, XertError, XertNoData, XertScopeError
from .const import ACCESS_BASIC, DOMAIN, NAME
from .history import HistoryStore, async_import, fitness_point
from .models import (
    Fitness,
    Pace,
    Point,
    Today,
    parse_basic,
    parse_basic_loads,
    parse_fitness,
    parse_history,
    parse_load_done,
    parse_pacer,
    parse_plan,
    parse_rides,
    parse_today,
    parse_week,
)
from .repairs import async_sync_issues, async_sync_removal_notice

_LOGGER = logging.getLogger(__name__)

SHORT = timedelta(minutes=15)
MEDIUM = timedelta(minutes=30)
LONG = timedelta(hours=6)
KEEP_FOR = timedelta(hours=2)

HISTORY_DAYS = 400
PLANNED_DAYS = 30
LOAD_DAYS = 30
RIDE_DAYS = 29  # With tomorrow, for riders ahead of UTC, this is the 31 days Xert allows.
SUGGESTIONS = 5
BASIC_SHARED_SECONDS = 300

type XertConfigEntry = ConfigEntry[XertHub]


class GroupCoordinator[T](DataUpdateCoordinator[T]):
    """One group. A failure keeps its last value for two hours."""

    config_entry: XertConfigEntry

    def __init__(
        self,
        hub: XertHub,
        group: str,
        interval: timedelta,
        fetch: Callable[[], Awaitable[T]],
        empty: T,
    ) -> None:
        super().__init__(
            hub.hass,
            _LOGGER,
            config_entry=hub.entry,
            name=f"{DOMAIN} {group}",
            update_interval=interval,
        )
        self.group = group
        self.last_success: datetime | None = None
        self.last_error: str | None = None
        self._hub = hub
        self._fetch = fetch
        self._empty = empty

    async def _async_update_data(self) -> T:
        try:
            data = await self._fetch()
        except XertNoData:
            data = self._empty
        except XertError as err:
            return await self._failed(err)
        self.last_success = dt_util.utcnow()
        self.last_error = None
        async_sync_issues(self._hub)
        await self._hub.store.async_set_sign_in_valid(True)
        async_sync_removal_notice(self.hass, self.config_entry, None)
        return data

    async def _failed(self, err: XertError) -> T:
        self.last_error = err.code
        async_sync_issues(self._hub)
        if isinstance(err, XertAuthError):
            if not isinstance(err, XertScopeError):
                await self._hub.store.async_set_sign_in_valid(False)
            # HA's coordinator would never poll this group again if it got the auth error.
            self.config_entry.async_start_reauth(self.hass, data={"reason": err.message})
            if self.data is None and self.config_entry.state is ConfigEntryState.SETUP_IN_PROGRESS:
                raise ConfigEntryAuthFailed(str(err)) from err
        if self.last_success and dt_util.utcnow() - self.last_success < KEEP_FOR:
            _LOGGER.debug("Keeping the last %s data: %s", self.group, err)
            return self.data
        raise UpdateFailed(str(err)) from err


class XertHub:
    """Everything known about one account."""

    def __init__(self, hass: HomeAssistant, entry: XertConfigEntry, client: XertClient) -> None:
        self.hass = hass
        self.entry = entry
        self.access: str = entry.data["access"]
        self.prefix: str = entry.data["prefix"]
        self.name: str = entry.data["name"]
        self.groups: dict[str, GroupCoordinator[Any]] = {}
        self.store = HistoryStore(hass, entry.entry_id)
        self._imported = False
        self._basic_recorded: tuple[Any, ...] | None = None
        self._client = client
        self._program: Mapping[str, Any] = {}
        self._sport: str | None = None
        self._newest_ride: str | None = None
        self._basic_lock = asyncio.Lock()
        self._basic_at: float | None = None
        self._basic_result: tuple[dict[str, Any], dict[str, Any]] | XertError | None = None

        if self.access == ACCESS_BASIC:
            self._add("fitness", SHORT, self._basic_fitness, Fitness())
            self._add("today", SHORT, self._basic_today, Today())
            self._add("rides", SHORT, self._basic_rides, ())
        else:
            self._add("fitness", SHORT, self._fitness, Fitness())
            self._add("today", SHORT, self._today, Today())
            self._add("pace", SHORT, self._pace, Pace("pacer"))
            self._add("week", MEDIUM, self._week, ())
            self._add("rides", MEDIUM, self._rides, ())
            self._add("history", LONG, self._history, ())

    def _add[T](self, group: str, interval: timedelta, fetch: Callable[[], Awaitable[T]], empty: T) -> None:
        self.groups[group] = GroupCoordinator(self, group, interval, fetch, empty)

    @property
    def display_name(self) -> str:
        """The first account needs no name of its own."""
        return NAME if self.prefix == DOMAIN else f"{NAME} {self.name}"

    @property
    def oldest_success(self) -> datetime | None:
        """Since when anything shown may be out of date.

        Groups read less often are left out while they are on schedule.
        """
        groups = [group for group in self.groups.values() if group.update_interval == SHORT or group.last_error]
        return min((group.last_success for group in groups if group.last_success), default=None)

    async def async_start(self) -> None:
        """Read everything once, and then keep it up to date. Only fitness has to succeed."""
        await self.store.async_load()
        await self.groups["fitness"].async_config_entry_first_refresh()
        await self.groups["today"].async_refresh()  # Says which kind of pace applies.
        others = [self.groups[name] for name in ("pace", "week", "rides") if name in self.groups]
        await asyncio.gather(*(group.async_refresh() for group in others))
        for group in self.groups.values():
            # HA only polls for listeners, and cards aren't listeners.
            self.entry.async_on_unload(group.async_add_listener(lambda: None))
        if history := self.groups.get("history"):
            self.entry.async_create_background_task(self.hass, history.async_refresh(), f"{DOMAIN} history")

    async def async_refresh_all(self) -> None:
        """Read everything now."""
        self._basic_at = None
        await self.groups["today"].async_refresh()
        await asyncio.gather(*(group.async_refresh() for name, group in self.groups.items() if name != "today"))

    @staticmethod
    def _date() -> date:
        return dt_util.now().date()

    # Full access

    async def _fitness(self) -> Fitness:
        user, status = await asyncio.gather(self._client.get("user"), self._client.get("training/status"))
        self._sport = str(user.get("sport") or "") or None
        return parse_fitness(user, status)

    async def _today(self) -> Today:
        targets, today = await asyncio.gather(
            self._client.get("training/targets"),
            self._client.get("training/today", limit=SUGGESTIONS),
        )
        self._program = today.get("program") or {}
        return parse_today(targets, today)

    async def _pace(self) -> Pace:
        """Ask the endpoint for the rider's kind of plan, and the other when it has just changed."""
        plan_first = self._program.get("forecast_ai") is True
        for kind in ("plan", "pacer") if plan_first else ("pacer", "plan"):
            reply = await self._client.get("plan/progress" if kind == "plan" else "training/pacer")
            self._program = reply.get("program") or self._program
            if reply.get("available"):
                return parse_plan(reply) if kind == "plan" else parse_pacer(reply, self._program, self._date())
        return Pace("plan" if plan_first else "pacer")

    async def _week(self) -> tuple[Any, ...]:
        today = self._date()
        return parse_week(await self._client.get("calendar", **_period(today, 7, 7)))

    async def _rides(self) -> tuple[Any, ...]:
        rides = parse_rides(
            await self._client.get("activity", **_period(self._date(), RIDE_DAYS, 1), include_details=1),
            self._sport,
        )
        newest = rides[0].path if rides else None
        if self.groups["rides"].last_success and newest != self._newest_ride:
            self.entry.async_create_background_task(
                self.hass, self.groups["history"].async_request_refresh(), f"{DOMAIN} history after a ride"
            )
        self._newest_ride = newest
        return rides

    async def _history(self) -> tuple[Point, ...]:
        today = self._date()
        start = today - timedelta(days=HISTORY_DAYS)
        done, planned, targets = await asyncio.gather(
            self._get_or_nothing("fitness/history", kind="completed", **_period(today, HISTORY_DAYS, 0)),
            self._get_or_nothing("fitness/history", kind="planned", **_period(today, 0, PLANNED_DAYS)),
            self._get_or_nothing("training/targets", **_period(today, LOAD_DAYS, 0)),
        )
        zone = dt_util.get_default_time_zone()
        points = tuple(point for point in parse_history(done, zone) if not point.planned)
        changed = await self.store.async_merge(points, start)
        changed |= await self.store.async_merge_load_done(parse_load_done(targets))
        self._import(changed)
        return (*points, *(point for point in parse_history(planned, zone) if point.planned))

    async def _get_or_nothing(self, path: str, **params: str) -> dict[str, Any]:
        """One part without data, such as planned training without a plan, says nothing about the others."""
        try:
            return await self._client.get(path, **params)
        except XertNoData:
            return {}

    def _import(self, changed: bool) -> None:
        """Write the statistics when something changed, and once after each start."""
        if changed or not self._imported:
            self._imported = True
            async_import(self.hass, self, self.store)

    # Basic access: two requests hold all there is

    async def _basic(self) -> tuple[Fitness, Today, Any]:
        async with self._basic_lock:
            now = time.monotonic()
            if self._basic_at is None or now - self._basic_at > BASIC_SHARED_SECONDS:
                self._basic_at = now
                try:
                    self._basic_result = await self._basic_request()
                except XertError as err:
                    self._basic_result = err
            result = self._basic_result
        if isinstance(result, XertError):
            raise result
        assert result
        fitness, today, ride = parse_basic(*result, day := self._date(), zone := dt_util.get_default_time_zone())
        loads = parse_basic_loads(*result, day - timedelta(days=RIDE_DAYS), day, zone)
        await self._record_basic(day, fitness, loads)
        return fitness, today, ride

    async def _record_basic(self, today: date, fitness: Fitness, loads: dict[date, float]) -> None:
        """Keep a reading for each day, taken again when a ride was added or removed."""
        reading = (today, loads)
        if reading == self._basic_recorded:
            return
        self._basic_recorded = reading
        changed = await self.store.async_merge([fitness_point(today, fitness)], today)
        changed |= await self.store.async_merge_load_done(loads)
        self._import(changed)

    async def _basic_request(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return await asyncio.gather(
            self._client.get("training_info"),
            self._client.get("activity", **_period(self._date(), RIDE_DAYS, 1), include_details=1),
        )

    async def _basic_fitness(self) -> Fitness:
        return (await self._basic())[0]

    async def _basic_today(self) -> Today:
        return (await self._basic())[1]

    async def _basic_rides(self) -> tuple[Any, ...]:
        ride = (await self._basic())[2]
        return (ride,) if ride else ()


def _period(today: date, before: int, after: int) -> dict[str, str]:
    return {
        "from": (today - timedelta(days=before)).isoformat(),
        "to": (today + timedelta(days=after)).isoformat(),
    }
