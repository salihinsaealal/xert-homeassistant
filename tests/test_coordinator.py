"""Each group is fetched on its own, and says clearly what is wrong."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.pace_rider.const import API_URL, DOMAIN
from custom_components.pace_rider.models import Pace

from .common import TOKEN_URL, basic_entry, fixture, full_entry, mock_xert, pass_time, requests, set_up, token


@pytest.fixture(autouse=True)
def on_the_day(freezer):
    freezer.move_to("2026-12-23 12:00:00+00:00")


def status(stars):
    return fixture("status") | {"stars": stars}


def plan_today():
    today = fixture("today")
    return today | {"program": today["program"] | {"forecast_ai": True}}


def issues(hass):
    return {issue.translation_key for issue in ir.async_get(hass).issues.values() if issue.domain == DOMAIN}


async def test_loads_every_group(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    hub = entry.runtime_data
    assert entry.state is ConfigEntryState.LOADED
    assert list(hub.groups) == ["fitness", "today", "pace", "week", "rides", "history", "performance"]
    assert all(group.last_update_success for group in hub.groups.values())
    assert hub.groups["pace"].data.state == "behind"
    assert len(hub.groups["week"].data) == 15
    assert [p.path for p in hub.groups["history"].data] == ["bt1", "ride1", "ride1b", "ride3", "plan2"]
    assert hub.oldest_success is not None


async def test_dates_asked_for(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    week = requests(aioclient_mock, "calendar")[0][1].query
    assert (week["from"], week["to"]) == ("2026-12-16", "2026-12-30")
    done, planned = (call[1].query for call in requests(aioclient_mock, "fitness/history"))
    assert (done["kind"], done["from"], done["to"]) == ("completed", "2025-11-18", "2026-12-23")
    assert (planned["kind"], planned["from"], planned["to"]) == ("planned", "2026-12-23", "2027-01-22")
    assert requests(aioclient_mock, "activity")[0][1].query["include_details"] == "1"


async def test_failed_group_keeps_value_for_two_hours(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    fitness = entry.runtime_data.groups["fitness"]
    reached = fitness.last_success
    mock_xert(aioclient_mock, everything=500)
    for _ in range(7):
        await pass_time(hass, freezer, minutes=15, seconds=1)
    assert fitness.last_update_success
    assert fitness.data.stars == 3.4
    assert fitness.last_success == reached
    assert fitness.last_error == "server_error"
    await pass_time(hass, freezer, minutes=16)
    assert not fitness.last_update_success

    mock_xert(aioclient_mock, training__status=status(4))
    await pass_time(hass, freezer, minutes=16)
    assert fitness.last_update_success
    assert fitness.data.stars == 4
    assert fitness.last_error is None


async def test_one_group_failing_leaves_others(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    groups = entry.runtime_data.groups
    for _ in range(9):
        mock_xert(aioclient_mock, training__pacer=500, training__status=status(4))
        await pass_time(hass, freezer, minutes=16)
    assert not groups["pace"].last_update_success
    assert groups["fitness"].last_update_success
    assert groups["fitness"].data.stars == 4
    assert entry.runtime_data.oldest_success == groups["pace"].last_success


async def test_startup_without_data_retries(hass, aioclient_mock):
    mock_xert(aioclient_mock, everything=500)
    entry = full_entry()
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_startup_other_group_failing_still_loads(hass, aioclient_mock):
    mock_xert(aioclient_mock, calendar=500, fitness__history=500)
    entry = full_entry()
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.groups["week"].last_update_success


async def test_auth_error_starts_one_reauth(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    mock_xert(aioclient_mock, everything=401)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    for _ in range(3):
        await pass_time(hass, freezer, minutes=16)
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]
    # Still shows the last values: signing in again may take the rider a while.
    assert entry.runtime_data.groups["fitness"].last_update_success


async def test_missing_permission_is_named_when_asking_to_sign_in(hass, aioclient_mock):
    message = {"error": "insufficient_scope", "message": "This needs training:read"}
    mock_xert(aioclient_mock, training__status=(403, message))
    entry = full_entry()
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flow = hass.config_entries.flow.async_progress()[0]
    result = await hass.config_entries.flow.async_configure(flow["flow_id"])
    assert "training:read" in result["description_placeholders"]["reason"]


async def test_subscription_ended_creates_repair(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    mock_xert(aioclient_mock, training__pacer=403)
    await pass_time(hass, freezer, minutes=16)
    assert issues(hass) == {"subscription_ended"}
    mock_xert(aioclient_mock)
    await pass_time(hass, freezer, minutes=16)
    assert issues(hass) == set()


async def test_subscription_repair_leads_to_the_key_form(hass, aioclient_mock, freezer):
    assert await async_setup_component(hass, "repairs", {})
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    mock_xert(aioclient_mock, everything=403)
    await pass_time(hass, freezer, minutes=16)

    from homeassistant.components.repairs import repairs_flow_manager

    manager = repairs_flow_manager(hass)
    issue_id = next(i.issue_id for i in ir.async_get(hass).issues.values() if i.domain == DOMAIN)
    result = await manager.async_init(DOMAIN, data={"issue_id": issue_id})
    assert result["step_id"] == "confirm"
    result = await manager.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert [flow["step_id"] for flow in hass.config_entries.flow.async_progress()] == ["basic"]


async def test_setup_required_creates_repair(hass, aioclient_mock):
    mock_xert(aioclient_mock, everything=409)
    entry = full_entry()
    await set_up(hass, entry)
    assert issues(hass) == {"setup_required"}
    assert entry.state is ConfigEntryState.SETUP_RETRY
    await hass.config_entries.async_remove(entry.entry_id)
    assert issues(hass) == set()


async def test_no_data_reads_unknown(hass, aioclient_mock):
    mock_xert(aioclient_mock, everything=404)
    entry = full_entry()
    await set_up(hass, entry)
    groups = entry.runtime_data.groups
    assert entry.state is ConfigEntryState.LOADED
    assert all(group.last_update_success for group in groups.values())
    assert groups["fitness"].data.threshold is None
    assert groups["pace"].data == Pace("pacer")
    assert groups["week"].data == ()


async def test_plan_starts_overnight_switches_endpoint(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    pace = entry.runtime_data.groups["pace"]
    assert pace.data.kind == "pacer"
    assert not requests(aioclient_mock, "plan/progress")

    mock_xert(aioclient_mock, training__today=plan_today(), training__pacer={"available": False})
    await pass_time(hass, freezer, minutes=16)
    assert (pace.data.kind, pace.data.day) == ("plan", 21)

    ended = {"available": False, "program": fixture("today")["program"]}
    mock_xert(aioclient_mock, plan__progress=ended)
    await pass_time(hass, freezer, minutes=16)
    assert (pace.data.kind, pace.data.state) == ("pacer", "behind")


async def test_new_ride_refreshes_history(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    mock_xert(aioclient_mock)
    await pass_time(hass, freezer, minutes=31)
    assert not requests(aioclient_mock, "fitness/history")
    activity = fixture("activity")
    new = activity["activities"][0] | {"path": "ride4", "start_date": "2026-12-23T12:20:00+00:00"}
    mock_xert(aioclient_mock, activity={"activities": [new, *activity["activities"]]})
    await pass_time(hass, freezer, minutes=31)
    assert len(requests(aioclient_mock, "fitness/history")) == 2


async def test_requests_per_hour_under_40(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    aioclient_mock.mock_calls.clear()
    for _ in range(60):
        await pass_time(hass, freezer, minutes=1)
    assert 20 <= len(aioclient_mock.mock_calls) < 40


async def test_basic_shares_its_two_requests(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = basic_entry()
    await set_up(hass, entry)
    groups = entry.runtime_data.groups
    assert list(groups) == ["fitness", "today", "rides"]
    assert len(aioclient_mock.mock_calls) == 2
    assert groups["fitness"].data.threshold == 268.4
    assert groups["today"].data.done.total == 54
    assert groups["rides"].data[0].path == "ride3"
    aioclient_mock.mock_calls.clear()
    for _ in range(60):
        await pass_time(hass, freezer, minutes=1)
    assert 6 <= len(aioclient_mock.mock_calls) <= 10


@pytest.mark.parametrize("entry", [full_entry, basic_entry])
async def test_refresh_all_asks_xert_again(hass, aioclient_mock, entry):
    mock_xert(aioclient_mock)
    entry = entry()
    await set_up(hass, entry)
    before = len(aioclient_mock.mock_calls)
    await entry.runtime_data.async_refresh_all()
    assert len(aioclient_mock.mock_calls) == 2 * before


async def test_unload_stops_asking(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    aioclient_mock.mock_calls.clear()
    await pass_time(hass, freezer, hours=7)
    assert not aioclient_mock.mock_calls


# Performance


async def test_performance_asks_about_the_newest_ride(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    found = entry.runtime_data.groups["performance"].data
    assert (found.last_ride.name, found.last_ride.deep, found.new_best) == ("Lunch ride", 0.58, (300, 326))
    long, short = (dict(call[1].query) for call in requests(aioclient_mock, "fitness/power-curve"))
    assert long["durations"] == short["durations"]
    assert short["from"] == short["to"]
    assert long["from"] < long["to"]


async def test_performance_without_permission_never_asks_to_sign_in(hass, aioclient_mock):
    no = (403, {"error": "insufficient_scope", "message": "why"})
    mock_xert(aioclient_mock, fitness__power_curve=no, activity__ride3__analysis=no, fitness__breakthroughs=no)
    entry = full_entry()
    await set_up(hass, entry)
    group = entry.runtime_data.groups["performance"]
    assert group.last_update_success
    assert group.data.last_ride.name == "Lunch ride"
    assert (group.data.curve, group.data.last_ride.deep) == ((), None)
    assert not hass.config_entries.flow.async_progress()


async def test_performance_part_that_fails_keeps_its_last_value(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    group = entry.runtime_data.groups["performance"]
    mock_xert(aioclient_mock, fitness__power_curve=500)
    await group.async_refresh()
    assert group.last_update_success
    assert group.data.curve[0] == (5, 902)
    mock_xert(aioclient_mock, everything=500)
    await group.async_refresh()
    assert group.last_error == "server_error"
    assert group.data.curve[0] == (5, 902)


async def test_performance_of_another_ride_isnt_kept(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    hub = entry.runtime_data
    newer = fixture("activity")
    newer["activities"][0] |= {"path": "ride9", "name": "Evening ride"}
    mock_xert(aioclient_mock, activity=newer)
    aioclient_mock.get(f"{API_URL}activity/ride9/analysis", status=500, json={"error": "server_error"})
    await hub.groups["rides"].async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    ride = hub.groups["performance"].data.last_ride
    assert (ride.name, ride.deep, ride.rating) == ("Evening ride", None, None)


async def test_performance_gets_a_ride_that_came_late(hass, aioclient_mock):
    mock_xert(aioclient_mock, activity={"activities": []})
    entry = full_entry()
    await set_up(hass, entry)
    hub = entry.runtime_data
    await hass.async_block_till_done(wait_background_tasks=True)
    hub.groups["rides"].last_success = None  # As when the first call had failed.
    mock_xert(aioclient_mock)
    await hub.groups["rides"].async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hub.groups["performance"].data.last_ride.name == "Lunch ride"


async def test_failed_performance_doesnt_make_the_sensors_old(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    hub = entry.runtime_data
    group = hub.groups["performance"]
    group.last_error, group.last_success = "server_error", dt_util.utcnow() - timedelta(hours=7)
    assert hub.oldest_success > dt_util.utcnow() - timedelta(minutes=1)


async def test_performance_without_a_ride(hass, aioclient_mock):
    mock_xert(aioclient_mock, activity={"activities": []})
    entry = full_entry()
    await set_up(hass, entry)
    assert entry.runtime_data.groups["performance"].data.last_ride is None
    assert len(requests(aioclient_mock, "fitness/power-curve")) == 1
