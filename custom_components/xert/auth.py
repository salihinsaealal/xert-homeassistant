"""Access tokens: from the rider's own app, or from their key and secret."""

from __future__ import annotations

import asyncio
import time
from abc import abstractmethod
from typing import Any

from aiohttp import BasicAuth, ClientError, ClientSession
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import LocalOAuth2ImplementationWithPkce

from .api import TIMEOUT, XertAuthError, XertError, XertUnavailable, parse_reply
from .const import ACCESS_BASIC, AUTHORIZE_URL, DOMAIN, SCOPES, TOKEN_URL

REJECTED = {"invalid_grant", "invalid_client", "unauthorized_client"}
FULL_MARGIN = 60
KEY_MARGIN = 24 * 3600


async def async_request_token(
    session: ClientSession, form: dict[str, str], auth: BasicAuth | None = None
) -> dict[str, Any]:
    """Ask Xert for a token. Its errors never carry what was sent."""
    try:
        async with session.post(
            TOKEN_URL, data=form, auth=auth, timeout=TIMEOUT, allow_redirects=False
        ) as response:
            status, text = response.status, await response.text(errors="replace")
    except TimeoutError:
        raise XertUnavailable("timeout", "Xert took too long to answer") from None
    except ClientError as err:
        raise XertUnavailable("network", f"Could not reach Xert ({type(err).__name__})") from None
    try:
        token = parse_reply(status, text)
    except XertError as err:
        if err.code in REJECTED:
            raise XertAuthError(err.code, err.message, err.status) from None
        raise
    try:
        lifetime = int(token["expires_in"])
        return {**token, "access_token": str(token["access_token"]), "expires_at": time.time() + lifetime}
    except (KeyError, TypeError, ValueError):
        raise XertUnavailable("bad_token", "Xert sent an incomplete token") from None


async def async_key_token(session: ClientSession, key: str, secret: str) -> dict[str, Any]:
    """Get a token for a client key and secret."""
    return await async_request_token(session, {"grant_type": "client_credentials"}, BasicAuth(key, secret))


class XertImplementation(LocalOAuth2ImplementationWithPkce):
    """Sign in through a Xert app. Such apps have no secret."""

    def __init__(self, hass: HomeAssistant, client_id: str) -> None:
        super().__init__(hass, DOMAIN, client_id, AUTHORIZE_URL, TOKEN_URL)

    @property
    def name(self) -> str:
        """Name of the implementation."""
        return "Xert"

    @property
    def extra_authorize_data(self) -> dict[str, str]:
        """Add the scopes to the approval address."""
        return {"scope": SCOPES, **super().extra_authorize_data}

    async def _token_request(self, data: dict[str, str]) -> dict[str, Any]:
        """Keep Xert's reason, and tokens out of the log."""
        return await async_request_token(async_get_clientsession(self.hass), {**data, "client_id": self.client_id})


class StoredTokens:
    """The token kept in a config entry.

    Refresh tokens work once. So there is only ever one refresh at a time, and it is finished
    and saved even when the request that needed it is cancelled, as happens when HA stops.
    """

    margin: int

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._lock = asyncio.Lock()

    @abstractmethod
    async def _fetch(self, token: dict[str, Any]) -> dict[str, Any]:
        """Get the next token from Xert."""

    async def async_get_token(self) -> str:
        """Return a token that is valid now."""
        token = self._entry.data["token"]
        if token["expires_at"] - self.margin > time.time():
            return token["access_token"]
        return await self._renew(token)

    async def async_force_refresh(self) -> str:
        """Replace a token Xert has rejected."""
        return await self._renew(self._entry.data["token"], force=True)

    async def _renew(self, old: dict[str, Any], force: bool = False) -> str:
        task = self._hass.async_create_task(self._locked_renew(old, force), "xert token refresh")
        return await asyncio.shield(task)

    async def _locked_renew(self, old: dict[str, Any], force: bool) -> str:
        async with self._lock:
            if self._entry.data["token"] == old:
                try:
                    new = await self._fetch(old)
                except XertAuthError:
                    raise
                except XertError:
                    if force or old["expires_at"] <= time.time():
                        raise
                    return old["access_token"]
                # Signing in again meanwhile gave a newer token. Keep that one.
                if self._entry.data["token"] == old:
                    self._hass.config_entries.async_update_entry(self._entry, data={**self._entry.data, "token": new})
            return self._entry.data["token"]["access_token"]


class OAuthTokens(StoredTokens):
    """Tokens of a Xert app: one hour, renewed with a refresh token."""

    margin = FULL_MARGIN

    async def _fetch(self, token: dict[str, Any]) -> dict[str, Any]:
        return await XertImplementation(self._hass, self._entry.data["client_id"]).async_refresh_token(token)


class KeyTokens(StoredTokens):
    """Tokens of a client key: seven days, and no refresh token."""

    margin = KEY_MARGIN

    async def _fetch(self, token: dict[str, Any]) -> dict[str, Any]:
        data = self._entry.data
        return await async_key_token(async_get_clientsession(self._hass), data["key"], data["secret"])


def token_source(hass: HomeAssistant, entry: ConfigEntry) -> StoredTokens:
    """Return the tokens for an account."""
    return (KeyTokens if entry.data["access"] == ACCESS_BASIC else OAuthTokens)(hass, entry)
