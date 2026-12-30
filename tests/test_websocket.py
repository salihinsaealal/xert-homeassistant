"""What the cards can read."""

import json

import pytest
from homeassistant.helpers import entity_registry as er

from .common import TOKEN_URL, basic_entry, fixture, full_entry, mock_xert, set_up


@pytest.fixture(autouse=True)
async def on_the_day(hass, freezer):
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-12-23 12:00:00+00:00")


async def ask(client, kind, **data):
    await client.send_json_auto_id({"type": f"pace_rider/{kind}", **data})
    return await client.receive_json()


async def test_accounts(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    accounts = (await ask(await hass_ws_client(hass), "accounts"))["result"]
    assert [(a["prefix"], a["name"], a["access"]) for a in accounts] == [("pace_rider", "Rider One", "full")]
    assert accounts[0]["entities"]["fitness.threshold_power"] == "sensor.pace_rider_fitness_threshold_power"
    assert accounts[0]["entities"]["account.last_update"] == "sensor.pace_rider_last_update"
    assert accounts[0]["updated"]["fitness"] == "2026-12-23T12:00:00+00:00"
    assert accounts[0]["state"] == "ok"


async def test_accounts_follow_renamed_entity(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    er.async_get(hass).async_update_entity("sensor.pace_rider_fitness_threshold_power", new_entity_id="sensor.my_ftp")
    accounts = (await ask(await hass_ws_client(hass), "accounts"))["result"]
    assert accounts[0]["entities"]["fitness.threshold_power"] == "sensor.my_ftp"


async def test_details(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    details = (await ask(await hass_ws_client(hass), "details", prefix="pace_rider"))["result"]
    assert details["today_date"] == "2026-12-23"
    assert details["fitness"]["threshold"] == 268.4
    assert (details["pace"]["kind"], details["pace"]["state"], details["pace"]["xss"]) == ("pacer", "behind", -218)
    assert details["today"]["day"] == "2026-12-23"
    assert details["today"]["target"] == {"low": 80, "high": 9, "peak": 3, "total": 92}
    assert details["today"]["workout"]["name"] == "Steady tempo"
    assert len(details["today"]["suggestions"]) == 3
    assert details["week"][5] == {"day": "2026-12-21", "target": 68, "planned": None, "done": 80, "kind": "target"}
    history = details["history"]
    assert [(p["day"], p["planned"], p["threshold_power"]) for p in history] == [
        ("2026-12-01", False, 266.0),
        ("2026-12-21", False, 267.5),
        ("2026-12-23", False, 268.4),
        ("2026-12-25", True, 268.9),
    ]
    assert details["breakthroughs"] == ["2026-12-01"]
    assert set(details["updated"]) == {"fitness", "today", "pace", "week", "rides", "history", "performance"}


@pytest.mark.parametrize(("zone", "day"), [("America/New_York", "2026-12-22"), ("Asia/Kuala_Lumpur", "2026-12-23")])
async def test_a_breakthrough_is_on_the_riders_own_day(hass, aioclient_mock, hass_ws_client, zone, day):
    await hass.config.async_set_time_zone(zone)
    user = fixture("user")
    user["last_breakthrough"]["start_date"] = "2026-12-23T01:30:00Z"
    mock_xert(aioclient_mock, user=user)
    await set_up(hass, full_entry())
    details = (await ask(await hass_ws_client(hass), "details", prefix="pace_rider"))["result"]
    assert details["fitness"]["last_breakthrough"] == day


async def test_graphs_reach_today_without_a_ride(hass, aioclient_mock, hass_ws_client, freezer):
    """Xert's history only has a point for each ride, so the last one is what Xert says now."""
    mock_xert(aioclient_mock)
    entry = full_entry(left=172800)
    await set_up(hass, entry)
    client = await hass_ws_client(hass)  # Its sign-in lasts half an hour.
    freezer.move_to("2026-12-24 12:00:00+00:00")
    await entry.runtime_data.groups["fitness"].async_refresh()
    past = [p for p in (await ask(client, "details", prefix="pace_rider"))["result"]["history"] if not p["planned"]]
    assert [p["day"] for p in past] == ["2026-12-01", "2026-12-21", "2026-12-23", "2026-12-24"]
    assert past[-1] == {
        "day": "2026-12-24",
        "planned": False,
        "threshold_power": 268.4,
        "lower_threshold_power": 214.2,
        "high_intensity_energy": 22.4,
        "peak_power": 1090.6,
        "training_load": 92.0,
        "recovery_load": 71.5,
        "form": 20.5,
    }
    # After midnight, yesterday's figures aren't shown as today's.
    freezer.move_to("2026-12-24 23:01:00+00:00")
    history = (await ask(client, "details", prefix="pace_rider"))["result"]["history"]
    assert [p["day"] for p in history if not p["planned"]][-1] == "2026-12-23"


async def test_basic_details(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, basic_entry())
    details = (await ask(await hass_ws_client(hass), "details", prefix="pace_rider"))["result"]
    assert details["pace"] is None
    assert details["week"] == []
    assert details["today"]["done"]["total"] == 54
    assert [(p["day"], p["threshold_power"]) for p in details["history"]] == [("2026-12-23", 268.4)]


async def test_yesterdays_plan_is_not_todays(hass, aioclient_mock, hass_ws_client, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    client = await hass_ws_client(hass)  # Its sign-in lasts half an hour.
    assert (await ask(client, "details", prefix="pace_rider"))["result"]["today"]
    freezer.move_to("2026-12-23 23:01:00+00:00")
    details = (await ask(client, "details", prefix="pace_rider"))["result"]
    assert (details["today_date"], details["today"]) == ("2026-12-24", None)


async def test_details_unknown_prefix(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    reply = await ask(await hass_ws_client(hass), "details", prefix="nobody")
    assert (reply["success"], reply["error"]["code"]) == (False, "not_found")


async def test_details_has_no_secrets(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    client = await hass_ws_client(hass)
    text = json.dumps([await ask(client, "accounts"), await ask(client, "details", prefix="pace_rider")])
    assert [w for w in ("ACCESS1", "REFRESH1", "xa_mine", "rider1", "example.com") if w in text] == []


async def test_non_admin_can_read(hass, aioclient_mock, hass_ws_client, hass_read_only_access_token):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    client = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await ask(client, "accounts"))["success"]
    assert (await ask(client, "details", prefix="pace_rider"))["success"]


async def test_unloaded_entry_is_left_out(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    client = await hass_ws_client(hass)
    assert (await ask(client, "accounts"))["result"] == []
    assert not (await ask(client, "details", prefix="pace_rider"))["success"]


async def test_account_waiting_for_xert_is_still_listed(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock, everything=500)
    await set_up(hass, full_entry())
    client = await hass_ws_client(hass)
    (account,) = (await ask(client, "accounts"))["result"]
    assert (account["prefix"], account["name"], account["state"]) == ("pace_rider", "Rider One", "waiting")
    assert not (await ask(client, "details", prefix="pace_rider"))["success"]


async def test_account_without_a_sign_in_is_still_listed(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, status=400, json={"error": "invalid_grant"})
    await set_up(hass, full_entry(left=0))
    (account,) = (await ask(await hass_ws_client(hass), "accounts"))["result"]
    assert account["state"] == "stopped"


async def test_xerts_day_can_be_ahead(hass, aioclient_mock, hass_ws_client, freezer):
    """Xert follows the profile's time zone. Here it is on the 23rd while Home Assistant is on the 22nd."""
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    client = await hass_ws_client(hass)
    await hass.config.async_set_time_zone("America/New_York")
    freezer.move_to("2026-12-23 02:00:00+00:00")
    await entry.runtime_data.async_refresh_all()
    await hass.async_block_till_done()
    details = (await ask(client, "details", prefix="pace_rider"))["result"]
    assert (details["today_date"], details["today"]["day"]) == ("2026-12-22", "2026-12-23")
    assert hass.states.get("sensor.pace_rider_today_target").state == "92.0"


async def test_details_hold_the_performance(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    found = (await ask(await hass_ws_client(hass), "details", prefix="pace_rider"))["result"]["performance"]
    assert found["last_ride"]["day"] == "2026-12-23"
    assert found["new_best"] == [300, 326]
    assert found["curve"][0] == [5, 902]
    assert "path" not in str(found)


async def test_details_without_performance_on_basic_access(hass, aioclient_mock, hass_ws_client):
    mock_xert(aioclient_mock)
    await set_up(hass, basic_entry())
    assert (await ask(await hass_ws_client(hass), "details", prefix="pace_rider"))["result"]["performance"] is None
