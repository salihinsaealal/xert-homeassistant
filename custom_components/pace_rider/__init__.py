"""Pace Rider: training data from Xert."""

from __future__ import annotations

from datetime import datetime, timedelta

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .api import XertClient
from .auth import token_source
from .cards import async_register_cards, async_unregister_cards
from .config_flow import make_prefix
from .const import ACCESS_FULL, DOMAIN, NAME
from .coordinator import XertConfigEntry, XertHub
from .entity import async_create_account_device
from .history import HistoryStore, async_clear_statistics, async_daily_check
from .repairs import async_clear_issues

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# 2.x sensor -> its device and key in 3.0. The others have no equivalent.
RENAMED = {
    "fitness_status": ("fitness", "status"),
    "recent_activity": ("rides", "last_ride"),
    "wotd": ("today", "workout_of_the_day"),
}
REMOVED = ("training_progress", "workout_manager", "token_status")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up what all accounts share."""

    async def refresh(call: ServiceCall) -> None:
        entries: list[XertConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
        if entry_id := call.data.get("entry_id"):
            entries = [entry for entry in entries if entry.entry_id == entry_id]
            if not entries:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="account_not_loaded")
        for entry in entries:
            await entry.runtime_data.async_refresh_all()

    schema = vol.Schema({vol.Optional("entry_id"): cv.string})
    hass.services.async_register(DOMAIN, "refresh_data", refresh, schema=schema)

    async def daily_check(now: datetime | None = None) -> None:
        await async_daily_check(hass)

    websocket.async_register(hass)
    await async_register_cards(hass)
    async_track_time_interval(hass, daily_check, timedelta(days=1), cancel_on_shutdown=True)
    async_at_started(hass, daily_check)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: XertConfigEntry) -> bool:
    """Set up an account."""
    # Deleting the last account removes the cards, and adding one back must restore them.
    await async_register_cards(hass)
    if not entry.data.get("token"):
        reason = "Version 3 needs a new sign-in."
        entry.async_start_reauth(hass, data={"reason": reason})
        raise ConfigEntryAuthFailed(reason)
    client = XertClient(async_get_clientsession(hass), token_source(hass, entry))
    hub = XertHub(hass, entry, client)
    await hub.async_start()
    entry.runtime_data = hub
    await async_create_account_device(hass, hub)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: XertConfigEntry) -> bool:
    """Unload an account."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: XertConfigEntry) -> None:
    """Remove what an account left behind."""
    if all(other.entry_id == entry.entry_id for other in hass.config_entries.async_entries(DOMAIN)):
        await async_unregister_cards(hass)
    async_clear_issues(hass, entry.entry_id)
    await HistoryStore(hass, entry.entry_id).async_remove()
    if "prefix" in entry.data:
        async_clear_statistics(hass, entry.data["prefix"])


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Upgrade an account from 2.x. Its login no longer works, so the rider signs in again."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        # 2.x asked for a username or an email address. Neither is kept.
        name = entry.title.split("@")[0].strip() or NAME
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
