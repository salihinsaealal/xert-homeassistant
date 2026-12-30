"""The API client keeps Xert's own reasons and never leaks credentials."""

import asyncio
import logging

import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.pace_rider.api import (
    XertAuthError,
    XertClient,
    XertError,
    XertNoData,
    XertRateLimited,
    XertScopeError,
    XertSetupRequired,
    XertSubscriptionError,
    XertUnavailable,
)

URL = "https://www.xertonline.com/oauth/v2/user"


class FakeTokens:
    """Hands out TOKEN1, then TOKEN2 after a refresh."""

    def __init__(self):
        self.refreshes = 0

    async def async_get_token(self):
        return f"TOKEN{self.refreshes + 1}"

    async def async_force_refresh(self):
        self.refreshes += 1
        return await self.async_get_token()


@pytest.fixture
def tokens():
    return FakeTokens()


@pytest.fixture
def client(hass, aioclient_mock, tokens):
    return XertClient(async_get_clientsession(hass), tokens)


async def test_get_returns_reply_and_sends_token(client, aioclient_mock):
    aioclient_mock.get(URL, json={"username": "rider"})
    assert await client.get("user", limit=5) == {"username": "rider"}
    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert headers["Authorization"] == "Bearer TOKEN1"
    assert url.query["limit"] == "5"


@pytest.mark.parametrize(
    ("status", "code", "exc"),
    [
        (403, "subscription_required", XertSubscriptionError),
        (403, "insufficient_scope", XertScopeError),
        (403, "forbidden", XertScopeError),
        (409, "setup_required", XertSetupRequired),
        (404, "not_found", XertNoData),
        (500, "server_error", XertUnavailable),
    ],
)
async def test_error_mapping(client, aioclient_mock, status, code, exc):
    aioclient_mock.get(URL, status=status, json={"error": code, "message": "the reason"})
    with pytest.raises(exc) as err:
        await client.get("user")
    assert (err.value.code, err.value.message, err.value.status) == (code, "the reason", status)


async def test_401_refreshes_once_then_retries(hass, aioclient_mock, tokens, client):
    calls = []

    async def answer(method, url, data):
        calls.append(url)
        return aioclient_mock_response(url, ok=tokens.refreshes == 1)

    aioclient_mock.get(URL, side_effect=answer)
    assert await client.get("user") == {"ok": True}
    assert tokens.refreshes == 1
    assert len(calls) == 2


def aioclient_mock_response(url, ok):
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

    if ok:
        return AiohttpClientMockResponse("GET", url, json={"ok": True})
    return AiohttpClientMockResponse("GET", url, status=401, json={"error": "invalid_token", "message": "expired"})


async def test_401_twice_raises_auth_error(client, aioclient_mock, tokens):
    aioclient_mock.get(URL, status=401, json={"error": "invalid_token", "message": "expired"})
    with pytest.raises(XertAuthError):
        await client.get("user")
    assert tokens.refreshes == 1


@pytest.mark.parametrize("status", [200, 403, 500])
async def test_html_page_is_unavailable(client, aioclient_mock, status):
    aioclient_mock.get(URL, status=status, text="<html>500 Server Error</html>")
    with pytest.raises(XertUnavailable):
        await client.get("user")


async def test_json_that_is_not_an_object_is_unavailable(client, aioclient_mock):
    aioclient_mock.get(URL, json=[1])
    with pytest.raises(XertUnavailable):
        await client.get("user")


async def test_network_error_and_timeout(client, aioclient_mock):
    from aiohttp import ClientError

    for error in (ClientError("boom"), TimeoutError()):
        aioclient_mock.clear_requests()
        aioclient_mock.get(URL, exc=error)
        with pytest.raises(XertUnavailable):
            await client.get("user")


@pytest.mark.parametrize(("headers", "wait"), [({"Retry-After": "40"}, 40), ({}, 60), ({"Retry-After": "soon"}, 60)])
async def test_429_pauses_all_requests(client, aioclient_mock, freezer, headers, wait):
    aioclient_mock.get(URL, status=429, headers=headers, json={"success": False, "error": "rate_limited"})
    with pytest.raises(XertRateLimited) as err:
        await client.get("user")
    assert err.value.retry_after == wait
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json={"ok": True})
    freezer.tick(wait - 1)
    with pytest.raises(XertRateLimited):
        await client.get("user")
    assert aioclient_mock.call_count == 0
    freezer.tick(2)
    assert await client.get("user") == {"ok": True}


async def test_token_never_in_logs(client, aioclient_mock, caplog):
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(URL, status=401, json={"error": "invalid_token", "message": "expired"})
    with pytest.raises(XertAuthError) as err:
        await client.get("user")
    assert "TOKEN" not in caplog.text
    assert "TOKEN" not in str(err.value)


async def test_expired_token_with_parallel_requests_refreshes_once(hass, aioclient_mock, tokens, client):
    """Refresh tokens rotate, so a second refresh could sign the rider out."""

    async def answer(method, url, data):
        used = aioclient_mock.mock_calls[-1][3]["Authorization"]
        await asyncio.sleep(0)
        return aioclient_mock_response(url, ok=used == "Bearer TOKEN2")

    aioclient_mock.get(URL, side_effect=answer)
    assert await asyncio.gather(*(client.get("user") for _ in range(3))) == [{"ok": True}] * 3
    assert tokens.refreshes == 1


async def test_at_most_four_requests_at_once(client, aioclient_mock):
    running = peak = 0

    async def answer(method, url, data):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return aioclient_mock_response(url, ok=True)

    aioclient_mock.get(URL, side_effect=answer)
    await asyncio.gather(*(client.get("user") for _ in range(9)))
    assert peak == 4


async def test_unknown_403_does_not_ask_for_a_new_sign_in(client, aioclient_mock):
    aioclient_mock.get(URL, status=403, json={"error": "something_new", "message": "m"})
    with pytest.raises(XertError) as err:
        await client.get("user")
    assert not isinstance(err.value, XertAuthError)
    assert err.value.code == "something_new"
