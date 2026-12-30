"""Read-only client for the Xert API, version 2."""

from __future__ import annotations

import asyncio
import json
import time
from http import HTTPStatus
from typing import Any, Protocol

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_URL

TIMEOUT = ClientTimeout(total=30)
MAX_PARALLEL = 4
DEFAULT_RETRY_AFTER = 60
MAX_RETRY_AFTER = 3600


class XertError(Exception):
    """Xert refused a request. Keeps the reason Xert gave."""

    def __init__(self, code: str, message: str = "", status: int | None = None) -> None:
        super().__init__(f"{message or code} ({code})" if message else code)
        self.code = code
        self.message = message
        self.status = status


class XertAuthError(XertError):
    """The sign-in is no longer valid."""


class XertScopeError(XertAuthError):
    """The sign-in is valid but does not cover this data."""


class XertSubscriptionError(XertError):
    """This data needs a Xert subscription or trial."""


class XertSetupRequired(XertError):
    """The rider has to finish something on Xert first."""


class XertNoData(XertError):
    """Xert has nothing to return."""


class XertUnavailable(XertError):
    """Xert cannot be reached, or did not answer properly."""


class XertRateLimited(XertError):
    """Too many requests."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("rate_limited", f"Too many requests, retry in {retry_after} s", 429)
        self.retry_after = retry_after


ERRORS: dict[tuple[int, str], type[XertError]] = {
    (403, "subscription_required"): XertSubscriptionError,
    (403, "insufficient_scope"): XertScopeError,
    (403, "forbidden"): XertScopeError,
    (409, "setup_required"): XertSetupRequired,
}


class TokenSource(Protocol):
    """Where the client gets its access token."""

    async def async_get_token(self) -> str:
        """Return a token that is valid now."""

    async def async_force_refresh(self) -> str:
        """Replace a token Xert has rejected."""


class XertClient:
    """Sends GET requests and turns Xert's errors into exceptions."""

    def __init__(self, session: ClientSession, tokens: TokenSource) -> None:
        self._session = session
        self._tokens = tokens
        self._slots = asyncio.Semaphore(MAX_PARALLEL)
        self._refresh_lock = asyncio.Lock()
        self._paused_until = 0.0

    async def get(self, path: str, **params: str | int) -> dict[str, Any]:
        """Return the reply for a path below /oauth/v2/."""
        async with self._slots:
            token = await self._tokens.async_get_token()
            try:
                return await self._request(path, params, token)
            except XertScopeError:
                raise
            except XertAuthError:
                token = await self._replace(token)
            return await self._request(path, params, token)

    async def _replace(self, rejected: str) -> str:
        """Refresh, unless a parallel request already did."""
        async with self._refresh_lock:
            current = await self._tokens.async_get_token()
            if current != rejected:
                return current
            return await self._tokens.async_force_refresh()

    async def _request(self, path: str, params: dict[str, str | int], token: str) -> dict[str, Any]:
        remaining = self._paused_until - time.monotonic()
        if remaining > 0:
            raise XertRateLimited(int(remaining) + 1)
        # "from None": aiohttp errors can carry the request headers, and so the token.
        try:
            async with self._session.get(
                API_URL + path,
                params=params,
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                status = response.status
                retry_after = response.headers.get("Retry-After")
                text = await response.text(errors="replace")
        except TimeoutError:
            raise XertUnavailable("timeout", "Xert took too long to answer") from None
        except ClientError as err:
            raise XertUnavailable("network", f"Could not reach Xert ({type(err).__name__})") from None

        if status == HTTPStatus.TOO_MANY_REQUESTS:
            wait = _seconds(retry_after)
            self._paused_until = time.monotonic() + wait
            raise XertRateLimited(wait)
        return parse_reply(status, text)


def _seconds(retry_after: str | None) -> int:
    try:
        return min(max(int(retry_after or ""), 1), MAX_RETRY_AFTER)
    except ValueError:
        return DEFAULT_RETRY_AFTER


def parse_reply(status: int, text: str) -> dict[str, Any]:
    """Return the reply, or raise the error it holds."""
    try:
        body = json.loads(text)
    except ValueError:
        body = None
    if status == HTTPStatus.OK and isinstance(body, dict):
        return body

    reply = body if isinstance(body, dict) else {}
    code = str(reply.get("error") or f"http_{status}")
    message = str(reply.get("message") or reply.get("error_description") or "")
    if status == HTTPStatus.UNAUTHORIZED:
        raise XertAuthError(code, message, status)
    if not reply or status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        raise XertUnavailable(code, message or "Xert did not send a proper answer", status)
    if status == HTTPStatus.NOT_FOUND:
        raise XertNoData(code, message, status)
    raise ERRORS.get((status, code), XertError)(code, message, status)
