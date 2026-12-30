"""What the cards read. Read-only, for anyone signed in to Home Assistant, as sensors are."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import XertConfigEntry, XertHub
from .history import LOAD_DONE, fitness_point
from .models import Fitness, Today
from .sensor import DEVICE_OF, is_over

GRAPH_DAYS = 366
# Accounts that aren't running are listed too, so a card can say what is going on.
STATES = {
    ConfigEntryState.LOADED: "ok",
    ConfigEntryState.SETUP_IN_PROGRESS: "waiting",
    ConfigEntryState.SETUP_RETRY: "waiting",
    ConfigEntryState.SETUP_ERROR: "stopped",
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_accounts)
    websocket_api.async_register_command(hass, ws_details)


def _plain(value: Any) -> dict[str, Any]:
    """Turn a dataclass into a dict that can be sent. HA's encoder doesn't take plain dates."""

    def as_dict(items: list[tuple[str, Any]]) -> dict[str, Any]:
        return {key: item.isoformat() if isinstance(item, date) else item for key, item in items}

    return asdict(value, dict_factory=as_dict)


def _entries(hass: HomeAssistant) -> list[XertConfigEntry]:
    """The first account first."""
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state in STATES]
    return sorted(entries, key=lambda entry: (entry.data["prefix"] != DOMAIN, entry.data["name"]))


def _updated(hub: XertHub) -> dict[str, str | None]:
    return {name: g.last_success.isoformat() if g.last_success else None for name, g in hub.groups.items()}


@websocket_api.websocket_command({vol.Required("type"): "pace_rider/accounts"})
@callback
def ws_accounts(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """List the accounts, and which entity holds what, whatever it is called now."""
    registry = er.async_get(hass)
    accounts = []
    for entry in _entries(hass):
        start = f"{entry.entry_id}_"
        entities = {}
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            key = entity.unique_id.removeprefix(start)
            if device := DEVICE_OF.get(key):
                entities[f"{device}.{key}"] = entity.entity_id
        accounts.append(
            {
                "prefix": entry.data["prefix"],
                "name": entry.data["name"],
                "access": entry.data["access"],
                "state": STATES[entry.state],
                "entities": entities,
                "updated": _updated(entry.runtime_data) if entry.state is ConfigEntryState.LOADED else {},
            }
        )
    connection.send_result(msg["id"], accounts)


@websocket_api.websocket_command({vol.Required("type"): "pace_rider/details", vol.Required("prefix"): str})
@callback
def ws_details(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Send one account's data."""
    hubs = [entry.runtime_data for entry in hass.config_entries.async_loaded_entries(DOMAIN)]
    hub = next((hub for hub in hubs if hub.prefix == msg["prefix"]), None)
    if hub is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such Xert account")
        return
    data = {name: group.data for name, group in hub.groups.items()}
    today = dt_util.now().date()
    history, breakthroughs = _history(hub, today)
    connection.send_result(
        msg["id"],
        {
            "today_date": today.isoformat(),
            "updated": _updated(hub),
            "fitness": _fitness(data["fitness"]),
            "pace": _plain(data["pace"]) if data.get("pace") else None,
            "today": _today(data["today"]),
            "week": [_plain(day) for day in data.get("week") or ()],
            "history": history,
            "breakthroughs": breakthroughs,
            "performance": _plain(data["performance"]) if data.get("performance") else None,
        },
    )


def _fitness(data: Fitness | None) -> dict[str, Any] | None:
    """Return the breakthrough as a day here. Xert gives a time in UTC."""
    if not data:
        return None
    result = _plain(data)
    if data.last_breakthrough:
        result["last_breakthrough"] = dt_util.as_local(data.last_breakthrough).date().isoformat()
    return result


def _today(data: Today | None) -> dict[str, Any] | None:
    """Return nothing after midnight, until Xert was asked about the new day."""
    if data is None or is_over(data):
        return None
    result = _plain(data)
    for workout in filter(None, (result["workout"], *result["suggestions"])):
        workout.pop("path")
    return result


def _now(hub: XertHub, today: date) -> dict[str, Any] | None:
    """Today's point. Xert's history only has the days with a ride, so graphs would stop at the last one."""
    group = hub.groups["fitness"]
    if not group.data or not group.last_success or dt_util.as_local(group.last_success).date() != today:
        return None
    values = fitness_point(today, group.data).values
    return {"day": today.isoformat(), "planned": False, **values} if values else None


def _history(hub: XertHub, today: date) -> tuple[list[dict[str, Any]], list[str]]:
    """One point a day: the past from our copy, and what is planned from Xert."""
    first = (today - timedelta(days=GRAPH_DAYS)).isoformat()
    past = [
        {"day": day, "planned": False, **values}
        for day, values in hub.store.days.items()
        if day >= first and values.keys() != {LOAD_DONE}
    ]
    if not any(point["day"] == today.isoformat() for point in past) and (now := _now(hub, today)):
        past.append(now)
    group = hub.groups.get("history")
    points = (group.data if group else None) or ()
    planned = {
        point.day.isoformat(): {"day": point.day.isoformat(), "planned": True, **point.values}
        for point in points
        if point.planned
    }
    breakthroughs = {point.day.isoformat() for point in points if point.breakthrough and not point.planned}
    return [*past, *planned.values()], sorted(breakthroughs)
