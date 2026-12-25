"""Pace Rider: training data from Xert."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import XertAuthError, XertClient, XertError, XertNoData
from .auth import token_source
from .config_flow import make_prefix
from .const import ACCESS_FULL, DOMAIN

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# 2.x sensor -> its device and key in 3.0. The others have no equivalent.
RENAMED = {
    "fitness_status": ("fitness", "status"),
    "recent_activity": ("rides", "last_ride"),
    "wotd": ("today", "workout_of_the_day"),
}
REMOVED = ("training_progress", "workout_manager", "token_status")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an account."""
    if not entry.data.get("token"):
        raise ConfigEntryAuthFailed("Version 3 needs a new sign-in")
    client = XertClient(async_get_clientsession(hass), token_source(hass, entry))
    try:
        await client.get("training_info")
    except XertNoData:
        pass
    except XertAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except XertError as err:
        raise ConfigEntryNotReady(str(err)) from err
    entry.runtime_data = client
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an account."""
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Upgrade an account from 2.x. Its login no longer works, so the rider signs in again."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        # 2.x asked for a username or an email address. Neither is kept.
        name = entry.title.split("@")[0].strip() or "Xert"
        others = hass.config_entries.async_entries(DOMAIN)
        prefix = make_prefix(name, {e.data["prefix"] for e in others if "prefix" in e.data})
        _migrate_entities(hass, entry, prefix)
        hass.config_entries.async_update_entry(
            entry,
            version=2,
            title=name,
            unique_id=None,
            data={"access": ACCESS_FULL, "prefix": prefix, "name": name, "username": None, "token": None},
        )
    return True


@callback
def _migrate_entities(hass: HomeAssistant, entry: ConfigEntry, prefix: str) -> None:
    registry = er.async_get(hass)
    for old in REMOVED:
        if entity_id := registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{old}"):
            registry.async_remove(entity_id)
    for old, (device, key) in RENAMED.items():
        if not (entity_id := registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{old}")):
            continue
        registry.async_update_entity(entity_id, new_unique_id=f"{entry.entry_id}_{key}")
        new_id = f"sensor.{prefix}_{device}_{key}"
        if registry.async_get(new_id) is None and hass.states.get(new_id) is None:
            registry.async_update_entity(entity_id, new_entity_id=new_id)
