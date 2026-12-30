"""Sign in to Xert, sign in again, or switch between the ways to do it."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigEntry, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import AbstractOAuth2FlowHandler, async_get_redirect_uri
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.util import slugify

from .api import (
    XertAuthError,
    XertClient,
    XertError,
    XertNoData,
    XertRateLimited,
    XertSubscriptionError,
    XertUnavailable,
)
from .auth import XertImplementation, async_key_token
from .const import ACCESS_BASIC, ACCESS_FULL, DOMAIN, MY_APP_URL, NAME, SHARED_CLIENT_ID

_LOGGER = logging.getLogger(__name__)


def make_prefix(name: str, taken: set[str]) -> str:
    """Return the start of an account's entity IDs. It never changes afterwards."""
    if DOMAIN not in taken:
        return DOMAIN
    slug = slugify(name)
    base = DOMAIN if slug in ("", "unknown", DOMAIN) else f"{DOMAIN}_{slug}"
    prefix, n = base, 1
    while prefix in taken:
        n += 1
        prefix = f"{base}_{n}"
    return prefix


class _NewToken:
    """A token that isn't saved yet."""

    def __init__(self, token: dict[str, Any]) -> None:
        self._token = token["access_token"]

    async def async_get_token(self) -> str:
        return self._token

    async def async_force_refresh(self) -> str:
        return self._token


class XertConfigFlow(AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Handle signing in."""

    DOMAIN = DOMAIN
    VERSION = 2

    def __init__(self) -> None:
        super().__init__()
        self._pending: dict[str, Any] = {}
        self._reason = ""

    @property
    def logger(self) -> logging.Logger:
        """Return the logger."""
        return _LOGGER

    @property
    def _target(self) -> ConfigEntry | None:
        """The account being signed in again or switched."""
        if self.source == SOURCE_REAUTH:
            return self._get_reauth_entry()
        if self.source == SOURCE_RECONFIGURE:
            return self._get_reconfigure_entry()
        return None

    # Choosing how

    def _menu(self, step_id: str) -> ConfigFlowResult:
        options = [ACCESS_FULL, ACCESS_BASIC]
        if SHARED_CLIENT_ID:
            options.insert(0, "shared")
        placeholders = {"name": self._target.title if self._target else "", "reason": self._reason}
        return self.async_show_menu(step_id=step_id, menu_options=options, description_placeholders=placeholders)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add an account."""
        return self._menu("user")

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Sign in again."""
        self._reason = str(entry_data.get("reason") or "")
        if entry_data.get("step") == ACCESS_BASIC:
            return await self.async_step_basic()
        return self._menu("reauth_confirm")

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the choices when signing in again."""
        return self._menu("reauth_confirm")

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Switch to another way of signing in."""
        return self._menu("reconfigure")

    # Through a Xert app

    async def async_step_shared(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use the app Xert approved for everyone."""
        if user_input is None or not SHARED_CLIENT_ID:
            return self.async_show_form(step_id="shared", data_schema=vol.Schema({}))
        return await self._approve_on_xert(SHARED_CLIENT_ID)

    async def async_step_full(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use the rider's own app."""
        errors = {}
        if user_input is not None:
            client_id = user_input["client_id"].strip()
            if client_id.startswith("xa_"):
                return await self._approve_on_xert(client_id)
            errors["client_id"] = "that_is_a_key" if client_id.startswith(("xk_", "xs_")) else "not_a_client_id"
        return self.async_show_form(
            step_id="full",
            data_schema=vol.Schema({vol.Required("client_id"): TextSelector()}),
            errors=errors,
            description_placeholders={"url": MY_APP_URL, "redirect_uri": async_get_redirect_uri(self.hass)},
        )

    async def _approve_on_xert(self, client_id: str) -> ConfigFlowResult:
        self.flow_impl = XertImplementation(self.hass, client_id)
        return await self.async_step_auth()

    async def async_step_creation(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Come back from Xert with its approval."""
        try:
            token = await self.flow_impl.async_resolve_external_data(self.external_data)
            user = await self._client(token).get("user")
        except XertSubscriptionError:
            return self.async_abort(reason="subscription_required")
        except (XertUnavailable, XertRateLimited):
            return await self.async_step_try_again()
        except XertError as err:
            return self.async_abort(reason="oauth_failed", description_placeholders={"reason": str(err)})
        username = str(user.get("username") or "") or None
        self._pending = {
            "access": ACCESS_FULL,
            "name": str(user.get("name") or username or NAME),
            "username": username,
            "client_id": self.flow_impl.client_id,
            "token": token,
        }
        return await self._finish(username)

    async def async_step_try_again(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for approval again after Xert failed. Its approval works only once."""
        if user_input is None:
            return self.async_show_form(step_id="try_again", data_schema=vol.Schema({}))
        return await self._approve_on_xert(self.flow_impl.client_id)

    # With a key and secret

    async def async_step_basic(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use the rider's own client key."""
        errors: dict[str, str] = {}
        reason = ""
        if user_input is not None:
            values = {field: value.strip() for field, value in user_input.items()}
            if values["key"].startswith("xa_"):
                errors["key"] = "that_is_an_app"
            else:
                try:
                    token = await async_key_token(async_get_clientsession(self.hass), values["key"], values["secret"])
                    await self._check_basic(token)
                except XertAuthError:
                    errors["base"] = "invalid_auth"
                except (XertUnavailable, XertRateLimited):
                    errors["base"] = "cannot_connect"
                except XertError as err:
                    errors["base"], reason = "refused", str(err)
                else:
                    self._pending = {
                        "access": ACCESS_BASIC,
                        "name": values.get("name") or NAME,
                        "username": None,
                        "key": values["key"],
                        "secret": values["secret"],
                        "token": token,
                    }
                    return await self._finish(hashlib.sha256(values["key"].encode()).hexdigest())
        fields: dict[Any, Any] = {} if self._target else {vol.Required("name"): TextSelector()}
        fields[vol.Required("key")] = TextSelector()
        fields[vol.Required("secret")] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        schema = vol.Schema(fields)
        shown = {k: v for k, v in (user_input or {}).items() if k != "secret"}
        return self.async_show_form(
            step_id="basic",
            data_schema=self.add_suggested_values_to_schema(schema, shown),
            errors=errors,
            description_placeholders={"url": MY_APP_URL, "reason": reason},
        )

    async def _check_basic(self, token: dict[str, Any]) -> None:
        try:
            await self._client(token).get("training_info")
        except XertNoData:
            pass  # A new rider without rides yet.

    def _client(self, token: dict[str, Any]) -> XertClient:
        return XertClient(async_get_clientsession(self.hass), _NewToken(token))

    # Saving

    async def _finish(self, unique_id: str | None) -> ConfigFlowResult:
        new, entry = self._pending, self._target
        if entry is None:
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()
            if self._is_elsewhere(new["username"], unique_id):
                return self.async_abort(reason="already_configured")
            taken = {e.data["prefix"] for e in self._async_current_entries() if "prefix" in e.data}
            data = {**new, "prefix": make_prefix(new["name"], taken)}
            return self.async_create_entry(title=new["name"], data=data)

        known = entry.data.get("username")
        if known and new["username"] and known.casefold() != new["username"].casefold():
            return self.async_abort(reason="wrong_account")
        if self._is_elsewhere(new["username"], unique_id):
            return self.async_abort(reason="already_configured")
        new["unique_id"] = known or unique_id
        same = (known and new["username"]) or (new.get("key") and new["key"] == entry.data.get("key"))
        return await self.async_step_confirm_account({} if same else None)

    def _is_elsewhere(self, username: str | None, unique_id: str | None) -> bool:
        """Whether another entry already holds this account."""
        for other in self._async_current_entries():
            if self._target and other.entry_id == self._target.entry_id:
                continue
            if unique_id and other.unique_id == unique_id:
                return True
            if username and (other.data.get("username") or "").casefold() == username.casefold():
                return True
        return False

    async def async_step_confirm_account(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask whether it is the same Xert account, when that can't be checked."""
        entry = self._target
        assert entry
        if user_input is None:
            return self.async_show_form(
                step_id="confirm_account",
                data_schema=vol.Schema({}),
                description_placeholders={
                    "account": entry.title,
                    "new_name": self._pending["name"] if self._pending["username"] else entry.title,
                },
            )
        data = dict(self._pending)
        unique_id = data.pop("unique_id")
        old = entry.data
        data["prefix"] = old["prefix"]
        data["username"] = data["username"] or old.get("username")
        # The key can't tell the name. Neither could 2.x.
        if data["access"] == ACCESS_BASIC or (old.get("token") and old.get("username")):
            data["name"] = old["name"]
        return self.async_update_reload_and_abort(entry, unique_id=unique_id, data=data)
