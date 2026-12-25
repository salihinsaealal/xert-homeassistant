"""A button that reads everything again. It changes nothing in Xert."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XertConfigEntry
from .entity import ACCOUNT, XertEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: XertConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the button."""
    async_add_entities([XertRefreshButton(entry.runtime_data, "fitness", "button", ACCOUNT, "refresh")])


class XertRefreshButton(XertEntity, ButtonEntity):
    """Refresh."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Always: it is most useful when something failed."""
        return True

    async def async_press(self) -> None:
        """Read everything now."""
        await self._hub.async_refresh_all()
