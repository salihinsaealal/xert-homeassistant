"""Made-up accounts and replies for the tests."""

import json
import time
from datetime import timedelta
from pathlib import Path

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.pace_rider.const import API_URL, DOMAIN

TOKEN_URL = "https://www.xertonline.com/oauth/token"


def fixture(name):
    return json.loads((Path(__file__).parent / "fixtures" / f"{name}.json").read_text())


USER = fixture("user")


def token(n=1, expires_in=3600, refresh=True):
    reply = {"access_token": f"ACCESS{n}", "expires_in": expires_in, "token_type": "Bearer"}
    return reply | ({"refresh_token": f"REFRESH{n}"} if refresh else {})


def stored(n=1, left=3600, refresh=True):
    return token(n, refresh=refresh) | {"expires_at": time.time() + left}


def full_entry(prefix="pace_rider", username="rider1", name="Rider One", left=3600, **data):
    return MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title=name,
        unique_id=username,
        data={
            "access": "full",
            "prefix": prefix,
            "name": name,
            "username": username,
            "client_id": "xa_mine",
            "token": stored(left=left),
            **data,
        },
    )


def basic_entry(prefix="pace_rider", left=7 * 86400, **data):
    return MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title="Rider One",
        unique_id="hash",
        data={
            "access": "basic",
            "prefix": prefix,
            "name": "Rider One",
            "username": None,
            "key": "xk_key",
            "secret": "xs_secret",
            "token": stored(left=left, refresh=False),
            **data,
        },
    )


REPLIES = {
    "user": "user",
    "training/status": "status",
    "training/targets": "targets",
    "training/today": "today",
    "training/pacer": "pacer",
    "plan/progress": "plan",
    "calendar": "calendar",
    "activity": "activity",
    "fitness/history": "history",
    "training_info": "training_info",
    "fitness/breakthroughs": "breakthroughs",
    "fitness/power-curve": "power_curve",
    "activity/ride3/analysis": "analysis",
}
ERRORS = {
    401: "invalid_token",
    403: "subscription_required",
    404: "not_found",
    409: "setup_required",
    500: "server_error",
}


def mock_xert(aioclient_mock, everything=None, **changes):
    """Answer every endpoint. A change is a reply, or a status for its usual error; "/" is "__"."""
    aioclient_mock.clear_requests()
    for path, name in REPLIES.items():
        reply = changes.get(path.replace("/", "__").replace("-", "_"), everything or fixture(name))
        if isinstance(reply, int):
            reply = (reply, {"error": ERRORS[reply], "message": "why"})
        status, body = reply if isinstance(reply, tuple) else (200, reply)
        aioclient_mock.get(API_URL + path, status=status, json=body)


async def set_up(hass, entry):
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def pass_time(hass, freezer, **delta):
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def requests(aioclient_mock, path):
    return [call for call in aioclient_mock.mock_calls if str(call[1].with_query(None)) == API_URL + path]


def token_posts(aioclient_mock):
    return [call[2] for call in aioclient_mock.mock_calls if call[0].lower() == "post"]
