"""Pace Rider: training data from Xert."""

from __future__ import annotations

from datetime import datetime, timedelta

import voluptuous as vol
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .api import XertClient
from .auth import token_source
from .cards import async_register_cards, async_unregister_cards
from .const import DOMAIN
from .coordinator import XertConfigEntry, XertHub
from .entity import async_create_account_device
from .history import HistoryStore, async_clear_statistics, async_daily_check
from .repairs import async_clear_issues

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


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
    async_clear_statistics(hass, entry.data["prefix"])
