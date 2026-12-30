"""Past fitness and load in Home Assistant's statistics."""

from datetime import UTC, date, datetime, timedelta

import pytest
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import list_statistic_ids, statistics_during_period
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.pace_rider.const import DOMAIN
from custom_components.pace_rider.history import HistoryStore, async_daily_check, statistic_id

from .common import TOKEN_URL, basic_entry, fixture, full_entry, mock_xert, pass_time, set_up, token


@pytest.fixture(autouse=True)
async def on_the_day(hass, freezer):
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-12-23 12:00:00+00:00")


async def rows(hass, key, prefix="pace_rider"):
    """Return {local day: (mean, min, max)}."""
    await async_wait_recording_done(hass)
    name = statistic_id(prefix, key)
    start = datetime(2020, 1, 1, tzinfo=UTC)
    found = await get_instance(hass).async_add_executor_job(
        statistics_during_period, hass, start, None, {name}, "hour", None, {"mean", "min", "max"}
    )
    zone = dt_util.get_default_time_zone()
    result = {}
    for row in found.get(name, []):
        moment = datetime.fromtimestamp(row["start"], zone)
        assert (moment.hour, moment.minute) == (0, 0)
        assert moment.date() not in result
        result[moment.date()] = (row["mean"], row["min"], row["max"])
    return result


def stored(hass_storage, entry):
    return hass_storage[f"pace_rider.{entry.entry_id}"]["data"]


def without(path):
    history = fixture("history")
    return history | {"points": [p for p in history["points"] if p["path"] != path]}


def test_statistic_id():
    assert statistic_id("pace_rider_ali", "form") == "pace_rider:pace_rider_ali_form"


async def test_import_makes_daily_rows(recorder_mock, hass, aioclient_mock):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    assert await rows(hass, "threshold_power") == {
        date(2026, 12, 1): (266.0, 266.0, 266.0),
        date(2026, 12, 21): (267.5, 267.5, 267.5),
        date(2026, 12, 23): (268.4, 268.4, 268.4),
    }
    ids = await get_instance(hass).async_add_executor_job(list_statistic_ids, hass)
    found = {i["statistic_id"]: i for i in ids if i["source"] == DOMAIN}
    keys = ("threshold_power", "lower_threshold_power", "high_intensity_energy", "peak_power")
    keys += ("training_load", "recovery_load", "form", "load_done")
    assert set(found) == {f"pace_rider:pace_rider_{key}" for key in keys}
    power = found["pace_rider:pace_rider_threshold_power"]
    assert (power["statistics_unit_of_measurement"], power["unit_class"], power["has_sum"]) == ("W", "power", False)
    assert power["name"] == "Pace Rider Threshold power"
    assert found["pace_rider:pace_rider_training_load"]["unit_class"] is None


async def test_load_done_comes_from_daily_targets(recorder_mock, hass, aioclient_mock):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    assert await rows(hass, "load_done") == {date(2026, 12, 23): (54.0, 54.0, 54.0)}
    asked = [c[1].query for c in aioclient_mock.mock_calls if c[1].path.endswith("training/targets")]
    assert {"from": "2026-11-23", "to": "2026-12-23"} in [dict(query) for query in asked]


async def test_deleted_ride_disappears(recorder_mock, hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=864000))
    assert date(2026, 12, 1) in await rows(hass, "threshold_power")
    mock_xert(aioclient_mock, fitness__history=without("bt1"))
    await pass_time(hass, freezer, hours=6, minutes=1)
    assert date(2026, 12, 1) not in await rows(hass, "threshold_power")
    assert date(2026, 12, 21) in await rows(hass, "threshold_power")


async def test_days_older_than_window_kept(recorder_mock, hass, aioclient_mock, hass_storage):
    entry = full_entry()
    old, dropped = "2025-08-10", "2026-01-10"
    days = {old: {"threshold_power": 240.0}, dropped: {"threshold_power": 250.0}}
    data = {"days": days, "auth_invalid_since": None}
    hass_storage[f"pace_rider.{entry.entry_id}"] = {"version": 1, "data": data}
    mock_xert(aioclient_mock)
    await set_up(hass, entry)
    found = await rows(hass, "threshold_power")
    assert found[date(2025, 8, 10)][0] == 240.0
    assert date(2026, 1, 10) not in found


async def test_planned_points_never_imported(recorder_mock, hass, aioclient_mock, hass_storage):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    assert max(await rows(hass, "threshold_power")) == date(2026, 12, 23)
    assert max(stored(hass_storage, entry)["days"]) == "2026-12-23"


async def test_daylight_saving_day_has_one_row(recorder_mock, hass, aioclient_mock):
    history = fixture("history")
    point = history["points"][0]
    # Clocks went back in Amsterdam on 25 October 2026, so 02:30 happened twice.
    history["points"] = [point | {"date": f"2026-10-25T{t}:00+00:00", "path": t} for t in ("00:30", "01:30", "22:30")]
    mock_xert(aioclient_mock, fitness__history=history)
    await set_up(hass, full_entry())
    assert list(await rows(hass, "threshold_power")) == [date(2026, 10, 25)]


async def test_half_hour_time_zone(recorder_mock, hass, aioclient_mock):
    await hass.config.async_set_time_zone("Asia/Kolkata")
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    assert date(2026, 12, 23) in await rows(hass, "threshold_power")


async def test_failed_fetch_changes_nothing(recorder_mock, hass, aioclient_mock, freezer, hass_storage):
    mock_xert(aioclient_mock)
    entry = full_entry(left=864000)
    await set_up(hass, entry)
    before, saved = await rows(hass, "threshold_power"), stored(hass_storage, entry)
    mock_xert(aioclient_mock, fitness__history=500)
    await pass_time(hass, freezer, hours=6, minutes=1)
    assert await rows(hass, "threshold_power") == before
    assert stored(hass_storage, entry) == saved


async def test_no_plan_does_not_wipe_history(recorder_mock, hass, aioclient_mock):
    """Only the planned part has nothing: Xert may call that "not found"."""
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

    from custom_components.pace_rider.const import API_URL

    async def answer(method, url, data):
        if url.query["kind"] == "planned":
            return AiohttpClientMockResponse(method, url, status=404, json={"error": "not_found"})
        return AiohttpClientMockResponse(method, url, json=fixture("history"))

    mock_xert(aioclient_mock, training__targets=404)
    aioclient_mock._mocks = [m for m in aioclient_mock._mocks if "fitness/history" not in str(m._url)]
    aioclient_mock.get(API_URL + "fitness/history", side_effect=answer)
    await set_up(hass, full_entry())
    assert len(await rows(hass, "threshold_power")) == 3


async def test_unchanged_history_is_not_written_again(recorder_mock, hass, aioclient_mock, freezer):
    from unittest.mock import patch

    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=864000))
    with patch("custom_components.pace_rider.history.async_add_external_statistics") as add:
        await pass_time(hass, freezer, hours=6, minutes=1)
    assert not add.called


async def test_basic_records_one_reading_a_day(recorder_mock, hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, basic_entry(left=30 * 86400))
    assert await rows(hass, "threshold_power") == {date(2026, 12, 23): (268.4, 268.4, 268.4)}
    assert (await rows(hass, "load_done"))[date(2026, 12, 23)] == (54.0, 54.0, 54.0)
    assert await rows(hass, "recovery_load") == {}
    info = fixture("training_info")
    info["signature"]["ftp"] = 270.0
    mock_xert(aioclient_mock, training_info=info)
    await pass_time(hass, freezer, days=1)
    assert await rows(hass, "threshold_power") == {
        date(2026, 12, 23): (268.4, 268.4, 268.4),
        date(2026, 12, 24): (270.0, 270.0, 270.0),
    }


async def test_basic_ride_uploaded_late_counts_on_its_own_day(recorder_mock, hass, aioclient_mock, freezer):
    late = fixture("activity")
    ride = late["activities"].pop()  # From the 21st.
    mock_xert(aioclient_mock, activity=late)
    await set_up(hass, basic_entry(left=30 * 86400))
    assert set(await rows(hass, "load_done")) == {date(2026, 12, 23)}
    late["activities"].append(ride)
    mock_xert(aioclient_mock, activity=late)
    await pass_time(hass, freezer, minutes=16)
    assert await rows(hass, "load_done") == {
        date(2026, 12, 21): (80.0, 80.0, 80.0),
        date(2026, 12, 23): (54.0, 54.0, 54.0),
    }
    late["activities"].remove(ride)  # Deleted in Xert.
    mock_xert(aioclient_mock, activity=late)
    await pass_time(hass, freezer, minutes=16)
    assert set(await rows(hass, "load_done")) == {date(2026, 12, 23)}


async def test_basic_updates_the_day_after_a_ride(recorder_mock, hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock, activity={"activities": []})
    await set_up(hass, basic_entry(left=30 * 86400))
    assert await rows(hass, "load_done") == {}
    mock_xert(aioclient_mock)
    await pass_time(hass, freezer, minutes=16)
    assert (await rows(hass, "load_done"))[date(2026, 12, 23)] == (54.0, 54.0, 54.0)


async def test_remove_entry_clears_everything(recorder_mock, hass, aioclient_mock, hass_storage):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    assert await rows(hass, "threshold_power")
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert await rows(hass, "threshold_power") == {}
    assert f"pace_rider.{entry.entry_id}" not in hass_storage


def notices(hass):
    return {issue.translation_key for issue in ir.async_get(hass).issues.values() if issue.domain == DOMAIN}


async def test_invalid_sign_in_30_days(recorder_mock, hass, aioclient_mock, freezer, hass_storage):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    assert await rows(hass, "threshold_power")

    mock_xert(aioclient_mock, everything=401)
    aioclient_mock.post(TOKEN_URL, status=400, json={"error": "invalid_grant"})
    await pass_time(hass, freezer, minutes=70)
    assert stored(hass_storage, entry)["auth_invalid_since"]

    # The account isn't loaded after a restart: the check must work without it.
    await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(timedelta(days=22))
    await async_daily_check(hass)
    assert "data_removed_soon" not in notices(hass)
    freezer.tick(timedelta(days=1))
    await async_daily_check(hass)
    assert "data_removed_soon" in notices(hass)
    assert await rows(hass, "threshold_power")
    freezer.tick(timedelta(days=7))
    await async_daily_check(hass)
    assert "data_removed_soon" not in notices(hass)
    assert await rows(hass, "threshold_power") == {}
    assert stored(hass_storage, entry)["days"] == {}
    assert hass.config_entries.async_get_entry(entry.entry_id)

    mock_xert(aioclient_mock)
    aioclient_mock.post(TOKEN_URL, json=token(2))
    data = {**entry.data, "token": token(3) | {"expires_at": dt_util.utcnow().timestamp() + 3600}}
    hass.config_entries.async_update_entry(entry, data=data)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stored(hass_storage, entry)["auth_invalid_since"] is None
    assert await rows(hass, "threshold_power")


async def test_check_runs_daily(recorder_mock, hass, aioclient_mock, freezer, hass_storage):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400 * 40)
    await set_up(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    store = HistoryStore(hass, entry.entry_id)
    await store.async_load()
    await store.async_set_sign_in_valid(False)
    await pass_time(hass, freezer, days=24)
    assert "data_removed_soon" in notices(hass)

    data = {**entry.data, "token": token(3) | {"expires_at": dt_util.utcnow().timestamp() + 3600}}
    hass.config_entries.async_update_entry(entry, data=data)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "data_removed_soon" not in notices(hass)  # At once, not at the next daily check.
