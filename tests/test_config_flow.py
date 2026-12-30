"""Signing in, signing in again, and switching between the ways to do it."""

import base64
import hashlib
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import valid_entity_id
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.config_entry_oauth2_flow import async_get_redirect_uri
from yarl import URL

from custom_components.pace_rider.config_flow import make_prefix
from custom_components.pace_rider.const import API_URL, DOMAIN

from .common import TOKEN_URL, USER, basic_entry, full_entry, mock_xert, token, token_posts

SCOPES = "profile training:read workouts:read activities:read calendar:read"


@pytest.fixture(autouse=True)
def my_home_assistant(hass):
    """HA sends sign-ins back through My Home Assistant when that is loaded, as it is by default."""
    hass.config.components.add("my")


async def configure(hass, result, data=None):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def start(hass, choice, entry=None, source=config_entries.SOURCE_REAUTH):
    if entry is None:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    elif source == config_entries.SOURCE_REAUTH:
        result = await entry.start_reauth_flow(hass)
    else:
        result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.MENU
    return await configure(hass, result, {"next_step_id": choice})


async def approve(hass, result, answer=None):
    """Come back from Xert's approval page."""
    assert result["type"] is FlowResultType.EXTERNAL_STEP
    state = {"flow_id": result["flow_id"], "redirect_uri": async_get_redirect_uri(hass)}
    result = await configure(hass, result, {"state": state, **(answer or {"code": "CODE"})})
    assert result["type"] is FlowResultType.EXTERNAL_STEP_DONE
    result = await configure(hass, result)
    await hass.async_block_till_done()
    return result


async def full(hass, entry=None, source=config_entries.SOURCE_REAUTH, client_id="xa_mine"):
    result = await start(hass, "full", entry, source)
    return await approve(hass, await configure(hass, result, {"client_id": client_id}))


def test_prefix():
    assert make_prefix("Salihin", set()) == "pace_rider"
    assert make_prefix("Ali", {"pace_rider"}) == "pace_rider_ali"
    assert make_prefix("Ali", {"pace_rider", "pace_rider_ali"}) == "pace_rider_ali_2"
    assert make_prefix("!!!", {"pace_rider"}) == "pace_rider_2"
    prefix = make_prefix("سالحين", {"pace_rider"})
    assert prefix.startswith("pace_rider_")
    assert valid_entity_id(f"sensor.{prefix}_x")


async def test_menu_offers_full_and_basic(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["menu_options"] == ["full", "basic"]


async def test_menu_offers_shared_first_when_set(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token())
    with patch("custom_components.pace_rider.config_flow.SHARED_CLIENT_ID", "shared-id"):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert result["menu_options"] == ["shared", "full", "basic"]
        result = await configure(hass, result, {"next_step_id": "shared"})
        assert result["type"] is FlowResultType.FORM
        assert not result["data_schema"].schema
        result = await configure(hass, result, {})
        assert URL(result["url"]).query["client_id"] == "shared-id"
        result = await approve(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["client_id"] == "shared-id"


async def test_shared_step_says_garmin_and_strava_rides_are_missing(hass):
    from homeassistant.helpers.translation import async_get_translations

    texts = await async_get_translations(hass, "en", "config", [DOMAIN])
    text = texts[f"component.{DOMAIN}.config.step.shared.description"]
    assert "Garmin Connect" in text
    assert "Strava" in text


async def test_switch_shared_to_own_app_keeps_prefix(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = full_entry(prefix="pace_rider_ali", client_id="shared-id")
    entry.add_to_hass(hass)
    result = await full(hass, entry, config_entries.SOURCE_RECONFIGURE)
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["prefix"] == "pace_rider_ali"
    assert entry.data["client_id"] == "xa_mine"


async def test_full_flow_creates_entry(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token())
    result = await start(hass, "full")
    result = await configure(hass, result, {"client_id": "xa_mine"})
    url = URL(result["url"])
    assert str(url.with_query(None)) == "https://www.xertonline.com/oauth/authorize"
    assert url.query["code_challenge_method"] == "S256"
    assert url.query["scope"] == SCOPES
    assert url.query["state"]
    assert url.query["client_id"] == "xa_mine"

    result = await approve(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Rider One"
    assert result["result"].unique_id == "rider1"
    data = result["data"]
    assert (data["access"], data["prefix"], data["name"], data["username"]) == (
        "full",
        "pace_rider",
        "Rider One",
        "rider1",
    )
    assert data["token"]["refresh_token"] == "REFRESH1"
    assert "email" not in str(data)

    sent = token_posts(aioclient_mock)[0]
    digest = hashlib.sha256(sent["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == url.query["code_challenge"]
    assert sent["code"] == "CODE"
    assert "client_secret" not in sent


async def test_full_form_shows_redirect_uri(hass):
    result = await start(hass, "full")
    assert result["description_placeholders"]["redirect_uri"] == async_get_redirect_uri(hass)


async def test_client_id_is_trimmed(hass):
    result = await configure(hass, await start(hass, "full"), {"client_id": "  xa_mine \n"})
    assert URL(result["url"]).query["client_id"] == "xa_mine"


@pytest.mark.parametrize(("client_id", "error"), [("xk_key", "that_is_a_key"), ("hello", "not_a_client_id")])
async def test_wrong_id_in_full_form(hass, client_id, error):
    result = await configure(hass, await start(hass, "full"), {"client_id": client_id})
    assert result["errors"] == {"client_id": error}


async def test_denied_consent_aborts(hass):
    result = await configure(hass, await start(hass, "full"), {"client_id": "xa_mine"})
    result = await approve(hass, result, {"error": "access_denied"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "user_rejected_authorize"


async def test_refused_exchange_aborts(hass, aioclient_mock):
    aioclient_mock.post(TOKEN_URL, status=400, text='{"error": "invalid_grant"}')
    result = await full(hass)
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "oauth_failed")


@pytest.mark.parametrize(("status", "text"), [(500, "<html>"), (200, '{"access_token": "ACCESS1"}')])
async def test_xert_failing_after_approval_can_be_tried_again(hass, aioclient_mock, caplog, status, text):
    aioclient_mock.post(TOKEN_URL, status=status, text=text)
    result = await full(hass)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "try_again")
    assert "ACCESS1" not in caplog.text

    aioclient_mock.clear_requests()
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token())
    result = await approve(hass, await configure(hass, result, {}))
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_full_without_subscription_says_so(hass, aioclient_mock):
    aioclient_mock.post(TOKEN_URL, json=token())
    aioclient_mock.get(API_URL + "user", status=403, json={"error": "subscription_required", "message": "m"})
    assert (await full(hass))["reason"] == "subscription_required"


BASIC = {"name": "Ali", "key": " xk_key ", "secret": " xs_secret "}


async def test_basic_flow_creates_entry(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(refresh=False, expires_in=7 * 86400))
    result = await start(hass, "basic")
    assert {str(k) for k in result["data_schema"].schema} == {"name", "key", "secret"}
    result = await configure(hass, result, BASIC)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ali"
    assert result["result"].unique_id == hashlib.sha256(b"xk_key").hexdigest()
    data = result["data"]
    assert (data["access"], data["key"], data["secret"], data["username"]) == ("basic", "xk_key", "xs_secret", None)
    assert token_posts(aioclient_mock)[0] == {"grant_type": "client_credentials"}


async def test_basic_wrong_secret(hass, aioclient_mock):
    aioclient_mock.post(TOKEN_URL, status=401, json={"error": "invalid_client"})
    result = await configure(hass, await start(hass, "basic"), BASIC)
    assert result["errors"] == {"base": "invalid_auth"}


async def test_basic_xert_down(hass, aioclient_mock):
    aioclient_mock.post(TOKEN_URL, status=500, text="<html>")
    result = await configure(hass, await start(hass, "basic"), BASIC)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_app_id_in_basic_form(hass):
    result = await configure(hass, await start(hass, "basic"), BASIC | {"key": "xa_mine"})
    assert result["errors"] == {"key": "that_is_an_app"}


async def test_same_username_twice_aborts(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = full_entry()
    entry.add_to_hass(hass)
    assert (await full(hass))["reason"] == "already_configured"
    assert entry.data["token"]["access_token"] == "ACCESS1"


async def test_second_account_gets_its_own_prefix(hass, aioclient_mock):
    mock_xert(aioclient_mock, user=USER | {"username": "ali", "name": "Ali"})
    aioclient_mock.post(TOKEN_URL, json=token(2))
    full_entry().add_to_hass(hass)
    assert (await full(hass))["data"]["prefix"] == "pace_rider_ali"


async def test_reauth_saves_the_new_sign_in(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = full_entry(prefix="pace_rider_ali")
    entry.add_to_hass(hass)
    assert (await full(hass, entry))["reason"] == "reauth_successful"
    assert entry.data["token"]["refresh_token"] == "REFRESH2"
    assert entry.data["prefix"] == "pace_rider_ali"


async def test_reauth_other_username_refused(hass, aioclient_mock):
    mock_xert(aioclient_mock, user=USER | {"username": "someone_else"})
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = full_entry()
    entry.add_to_hass(hass)
    assert (await full(hass, entry))["reason"] == "wrong_account"
    assert entry.data["token"]["access_token"] == "ACCESS1"


async def test_reauth_unknown_username_asks_confirmation(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = full_entry(username=None)
    entry.add_to_hass(hass)
    result = await full(hass, entry)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "confirm_account")
    assert result["description_placeholders"]["new_name"] == "Rider One"
    assert entry.data["username"] is None
    result = await configure(hass, result, {})
    assert result["reason"] == "reauth_successful"
    assert entry.data["username"] == "rider1"
    assert entry.unique_id == "rider1"


async def test_switch_to_an_account_already_here_is_refused(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    full_entry().add_to_hass(hass)
    entry = basic_entry(prefix="pace_rider_ali")
    entry.add_to_hass(hass)
    assert (await full(hass, entry, config_entries.SOURCE_RECONFIGURE))["reason"] == "already_configured"
    assert entry.data["access"] == "basic"


async def test_switch_basic_to_full_keeps_prefix(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    entry = basic_entry(prefix="pace_rider_ali")
    entry.add_to_hass(hass)
    result = await full(hass, entry, config_entries.SOURCE_RECONFIGURE)
    result = await configure(hass, result, {})
    assert result["reason"] == "reconfigure_successful"
    assert (entry.data["access"], entry.data["prefix"]) == ("full", "pace_rider_ali")
    assert "secret" not in entry.data


async def test_switch_full_to_basic_remembers_username(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2, refresh=False))
    entry = full_entry()
    entry.add_to_hass(hass)
    result = await start(hass, "basic", entry, config_entries.SOURCE_RECONFIGURE)
    assert "name" not in {str(k) for k in result["data_schema"].schema}
    result = await configure(hass, result, {"key": "xk_key", "secret": "xs_secret"})
    assert result["step_id"] == "confirm_account"
    await configure(hass, result, {})
    assert (entry.data["access"], entry.data["username"], entry.unique_id) == ("basic", "rider1", "rider1")
    assert "client_id" not in entry.data


async def test_basic_same_key_needs_no_confirmation(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2, refresh=False))
    entry = basic_entry()
    entry.add_to_hass(hass)
    result = await configure(hass, await start(hass, "basic", entry), {"key": "xk_key", "secret": "xs_new"})
    assert result["reason"] == "reauth_successful"
    assert entry.data["secret"] == "xs_new"


async def test_rotated_refresh_token_survives_restart(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2, expires_in=1))
    entry = full_entry(left=0)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.data["token"]["refresh_token"] == "REFRESH2"

    assert await hass.config_entries.async_reload(entry.entry_id)
    sent = [post["refresh_token"] for post in token_posts(aioclient_mock)]
    assert sent[0] == "REFRESH1"
    assert set(sent[1:]) == {"REFRESH2"}
    assert entry.state is ConfigEntryState.LOADED


async def test_rejected_refresh_asks_to_sign_in(hass, aioclient_mock):
    aioclient_mock.post(TOKEN_URL, status=400, json={"error": "invalid_grant"})
    entry = full_entry(left=0)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert len(hass.config_entries.flow.async_progress()) == 1


async def test_xert_down_at_startup_retries(hass, aioclient_mock):
    mock_xert(aioclient_mock, everything=500)
    entry = full_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress()


async def test_key_token_renewed_before_expiry(hass, aioclient_mock, freezer):
    from custom_components.pace_rider.auth import token_source

    aioclient_mock.post(TOKEN_URL, json=token(2, refresh=False, expires_in=7 * 86400))
    entry = basic_entry()
    entry.add_to_hass(hass)
    tokens = token_source(hass, entry)
    freezer.tick(timedelta(days=5, hours=23))
    assert await tokens.async_get_token() == "ACCESS1"
    freezer.tick(timedelta(hours=2))
    assert await tokens.async_get_token() == "ACCESS2"
    assert entry.data["token"]["access_token"] == "ACCESS2"


async def test_key_token_still_used_when_renewal_fails(hass, aioclient_mock):
    from custom_components.pace_rider.auth import token_source

    aioclient_mock.post(TOKEN_URL, status=500, text="<html>")
    entry = basic_entry(left=3600)
    entry.add_to_hass(hass)
    assert await token_source(hass, entry).async_get_token() == "ACCESS1"


async def test_late_refresh_does_not_undo_a_new_sign_in(hass, aioclient_mock):
    """The rider signs in again while an old refresh is still on its way."""
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

    from custom_components.pace_rider.auth import token_source

    entry = full_entry(left=0)
    entry.add_to_hass(hass)

    async def answer(method, url, data):
        hass.config_entries.async_update_entry(entry, data={**entry.data, "token": token(9) | {"expires_at": 9e9}})
        return AiohttpClientMockResponse(method, url, json=token(2))

    aioclient_mock.post(TOKEN_URL, side_effect=answer)
    assert await token_source(hass, entry).async_get_token() == "ACCESS9"
    assert entry.data["token"]["refresh_token"] == "REFRESH9"


def test_second_account_without_a_name():
    assert make_prefix("Pace Rider", {"pace_rider"}) == "pace_rider_2"
    assert make_prefix("", {"pace_rider"}) == "pace_rider_2"
    assert make_prefix("Ali", {"pace_rider"}) == "pace_rider_ali"
