"""Diagnostics to share in a bug report: what was read and what failed, but no one's data."""

from __future__ import annotations

from dataclasses import fields
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .coordinator import GroupCoordinator, XertConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: XertConfigEntry) -> dict[str, Any]:
    """Return which fields are filled, never their values."""
    if entry.state is not ConfigEntryState.LOADED:
        return {
            "access": entry.data.get("access"),
            "first_account": entry.data.get("prefix") == entry.domain,
            "state": entry.state.value,
            "signed_in": bool(entry.data.get("token")),
        }
    hub = entry.runtime_data
    return {
        "access": hub.access,
        "first_account": hub.prefix == entry.domain,
        "groups": {name: _describe(group) for name, group in hub.groups.items()},
    }


def _describe(group: GroupCoordinator[Any]) -> dict[str, Any]:
    result: dict[str, Any] = {
        "last_success": group.last_success.isoformat() if group.last_success else None,
        "last_error": group.last_error,
        "available": group.last_update_success,
    }
    if isinstance(group.data, tuple):
        result["items"] = len(group.data)
    elif group.data is not None:
        result["fields"] = [f.name for f in fields(group.data) if getattr(group.data, f.name) is not None]
    return result
