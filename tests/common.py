"""Made-up accounts and replies for the tests."""

import json
import time
from pathlib import Path

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.xert.const import API_URL, DOMAIN

TOKEN_URL = "https://www.xertonline.com/oauth/token"
USER = {"username": "rider1", "name": "Rider One", "email": "rider@example.com", "weight": 70}
INFO = {"status": "Fresh", "signature": {"ftp": 250, "ltp": 200, "hie": 20, "pp": 1000}, "wotd": None}


def token(n=1, expires_in=3600, refresh=True):
    reply = {"access_token": f"ACCESS{n}", "expires_in": expires_in, "token_type": "Bearer"}
    return reply | ({"refresh_token": f"REFRESH{n}"} if refresh else {})


def stored(n=1, left=3600, refresh=True):
    return token(n, refresh=refresh) | {"expires_at": time.time() + left}


def full_entry(prefix="xert", username="rider1", name="Rider One", left=3600, **data):
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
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


def basic_entry(prefix="xert", left=7 * 86400, **data):
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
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


def mock_xert(aioclient_mock, user=USER):
    aioclient_mock.get(API_URL + "user", json=user)
    aioclient_mock.get(API_URL + "training_info", json=INFO)


def token_posts(aioclient_mock):
    return [call[2] for call in aioclient_mock.mock_calls if call[0].lower() == "post"]


def fixture(name):
    return json.loads((Path(__file__).parent / "fixtures" / f"{name}.json").read_text())
