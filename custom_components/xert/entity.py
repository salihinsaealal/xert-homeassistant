"""The devices of an account, and what its entities share."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.loader import async_get_integration

from .const import DOMAIN, XERT_URL
from .coordinator import GroupCoordinator, XertHub

ACCOUNT = "account"  # The parent device.


def _account_name(hub: XertHub) -> str:
    """The first account needs no name of its own."""
    return "Xert" if hub.prefix == DOMAIN else f"Xert {hub.name}"


async def async_create_account_device(hass: HomeAssistant, hub: XertHub) -> None:
    """Create the parent device, before the devices that point to it."""
    integration = await async_get_integration(hass, DOMAIN)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=hub.entry.entry_id,
        identifiers={(DOMAIN, hub.entry.entry_id)},
        name=_account_name(hub),
        manufacturer="Xert",
        model="Account",
        entry_type=DeviceEntryType.SERVICE,
        sw_version=str(integration.version),
        hw_version=None,
        configuration_url=XERT_URL,
    )


def device_info(hub: XertHub, device: str) -> DeviceInfo:
    """Describe the device an entity belongs to."""
    entry_id = hub.entry.entry_id
    if device == ACCOUNT:
        return DeviceInfo(identifiers={(DOMAIN, entry_id)})
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_{device}")},
        name=f"{_account_name(hub)} {device.capitalize()}",
        manufacturer="Xert",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=XERT_URL,
        via_device=(DOMAIN, entry_id),
    )


def entity_id(platform: str, prefix: str, device: str, key: str) -> str:
    """Return the ID an entity gets at first. It doesn't depend on the language."""
    parts = (prefix, key) if device == ACCOUNT else (prefix, device, key)
    return f"{platform}.{'_'.join(parts)}"


class XertEntity(CoordinatorEntity[GroupCoordinator]):
    """An entity that shows part of one group."""

    _attr_has_entity_name = True

    def __init__(self, hub: XertHub, group: str, platform: str, device: str, key: str) -> None:
        super().__init__(hub.groups[group])
        self._hub = hub
        self._attr_unique_id = f"{hub.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = device_info(hub, device)
        self.entity_id = entity_id(platform, hub.prefix, device, key)
