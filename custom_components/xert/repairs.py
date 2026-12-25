"""Notices for what only the rider can put right."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import DOMAIN, XERT_URL

if TYPE_CHECKING:
    from .coordinator import XertHub

# Xert's error code -> our notice, and whether it leads somewhere in Home Assistant.
NOTICES = {"subscription_required": ("subscription_ended", True), "setup_required": ("setup_required", False)}

REMOVAL = "data_removed_soon"


@callback
def async_sync_issues(hub: XertHub) -> None:
    """Show a notice while any group has its error."""
    errors = {group.last_error for group in hub.groups.values()}
    for code, (notice, fixable) in NOTICES.items():
        issue_id = f"{notice}_{hub.entry.entry_id}"
        if code not in errors:
            ir.async_delete_issue(hub.hass, DOMAIN, issue_id)
            continue
        ir.async_create_issue(
            hub.hass,
            DOMAIN,
            issue_id,
            data={"entry_id": hub.entry.entry_id},
            is_fixable=fixable,
            learn_more_url=XERT_URL,
            severity=ir.IssueSeverity.WARNING,
            translation_key=notice,
            translation_placeholders={"name": hub.entry.title},
        )


@callback
def async_sync_removal_notice(hass: HomeAssistant, entry: ConfigEntry, on: datetime | None) -> None:
    """Warn before stored data is removed, as Xert's terms require without a sign-in."""
    issue_id = f"{REMOVAL}_{entry.entry_id}"
    if on is None:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=REMOVAL,
        translation_placeholders={"name": entry.title, "date": dt_util.as_local(on).date().isoformat()},
    )


@callback
def async_clear_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Remove an account's notices."""
    for notice in (*(notice for notice, _ in NOTICES.values()), REMOVAL):
        ir.async_delete_issue(hass, DOMAIN, f"{notice}_{entry_id}")


class SwitchToKeyFlow(ConfirmRepairFlow):
    """Continue with the rider's key and secret, which need no subscription."""

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id

    async def async_step_confirm(self, user_input: dict[str, str] | None = None) -> FlowResult:
        """Open the form for the key."""
        if user_input is not None and (entry := self.hass.config_entries.async_get_entry(self._entry_id)):
            entry.async_start_reauth(self.hass, data={"step": "basic"})
        return await super().async_step_confirm(user_input)


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None) -> RepairsFlow:
    """Start the flow for a notice."""
    return SwitchToKeyFlow(str((data or {}).get("entry_id")))
