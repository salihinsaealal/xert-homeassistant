"""The device page: which devices and sensors there are, and what they say."""

import json
from pathlib import Path

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.pace_rider.const import DOMAIN

from .common import basic_entry, fixture, full_entry, mock_xert, pass_time, requests, set_up


@pytest.fixture(autouse=True)
async def on_the_day(hass, freezer):
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-12-23 12:00:00+00:00")


def value(hass, entity_id):
    state = hass.states.get(entity_id)
    return state.state if state else None


def ids(hass, entry):
    return {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


async def test_devices_and_ids(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    devices = {d.name: d for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    assert set(devices) == {
        "Pace Rider",
        "Pace Rider Fitness",
        "Pace Rider Today",
        "Pace Rider Pace",
        "Pace Rider Rides",
    }
    assert all(d.via_device_id == devices["Pace Rider"].id for name, d in devices.items() if name != "Pace Rider")
    state = hass.states.get("sensor.pace_rider_fitness_threshold_power")
    assert state.state == "268"
    assert state.attributes["unit_of_measurement"] == "W"
    assert state.attributes["state_class"] == "measurement"
    assert state.attributes["friendly_name"] == "Pace Rider Fitness Threshold power"


@pytest.mark.parametrize(
    ("entity_id", "expected"),
    [
        ("sensor.pace_rider_access", "full"),
        ("sensor.pace_rider_last_update", "2026-12-23T12:00:00+00:00"),
        ("sensor.pace_rider_fitness_status", "fresh"),
        ("sensor.pace_rider_fitness_stars", "3.4"),
        ("sensor.pace_rider_fitness_level", "competitive"),
        ("sensor.pace_rider_fitness_high_intensity_energy", "22.4"),
        ("sensor.pace_rider_fitness_training_load", "92.0"),
        ("sensor.pace_rider_fitness_recovery_load", "71.5"),
        ("sensor.pace_rider_fitness_recovery_time", "14"),
        ("sensor.pace_rider_today_target", "92.0"),
        ("sensor.pace_rider_today_done", "54.0"),
        ("sensor.pace_rider_today_left", "38.0"),
        ("sensor.pace_rider_today_target_peak", "3.0"),
        ("sensor.pace_rider_today_done_low", "50.0"),
        ("sensor.pace_rider_today_week_done", "134.0"),
        ("sensor.pace_rider_today_week_planned", "280.0"),
        ("sensor.pace_rider_today_workout_of_the_day", "Steady tempo"),
        ("sensor.pace_rider_pace_state", "behind"),
        ("sensor.pace_rider_pace_difference", "-218.0"),
        ("sensor.pace_rider_pace_difference_hours", "-3.9"),
        ("sensor.pace_rider_rides_last_ride", "Lunch ride"),
        ("sensor.pace_rider_rides_last_ride_load", "54.0"),
        ("sensor.pace_rider_rides_last_ride_time", "2026-12-23T11:30:00+00:00"),
        ("sensor.pace_rider_rides_last_breakthrough", "2026-12-01T06:30:00+00:00"),
    ],
)
async def test_values(hass, aioclient_mock, entity_id, expected):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    assert value(hass, entity_id) == expected


async def test_off_by_default(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    registry = er.async_get(hass)
    off = {e for e in ids(hass, entry) if registry.async_get(e).disabled_by}
    assert off == {"sensor.pace_rider_fitness_form"}
    # Full access renews itself every hour, so there is no expiry worth showing.
    assert registry.async_get("sensor.pace_rider_sign_in_expires") is None


async def test_every_sensor_has_a_name_and_an_icon(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    folder = Path("custom_components/pace_rider")
    names = json.loads((folder / "translations/en.json").read_text())["entity"]
    icons = json.loads((folder / "icons.json").read_text())["entity"]
    for found in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        platform = found.entity_id.split(".")[0]
        assert names[platform][found.translation_key]["name"]
        assert icons[platform][found.translation_key]["default"].startswith("mdi:")


async def test_second_account_ids(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry(prefix="pace_rider_ali", name="Ali")
    await set_up(hass, entry)
    assert value(hass, "sensor.pace_rider_ali_fitness_threshold_power") == "268"
    devices = {d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    assert {"Pace Rider Ali", "Pace Rider Ali Fitness"} <= devices


async def test_device_shows_manifest_version(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    manifest = json.loads(Path("custom_components/pace_rider/manifest.json").read_text())
    assert device.sw_version == manifest["version"]
    assert device.configuration_url == "https://www.xertonline.com"


async def test_basic_creates_only_what_it_can_fill(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = basic_entry()
    await set_up(hass, entry)
    assert ids(hass, entry) == {
        "button.pace_rider_refresh",
        "sensor.pace_rider_access",
        "sensor.pace_rider_last_update",
        "sensor.pace_rider_sign_in_expires",
        "sensor.pace_rider_fitness_status",
        "sensor.pace_rider_fitness_threshold_power",
        "sensor.pace_rider_fitness_lower_threshold_power",
        "sensor.pace_rider_fitness_high_intensity_energy",
        "sensor.pace_rider_fitness_peak_power",
        "sensor.pace_rider_fitness_weight",
        "sensor.pace_rider_fitness_training_load",
        *(f"sensor.pace_rider_today_{n}" for n in ("target", "done", "left", "workout_of_the_day")),
        *(f"sensor.pace_rider_today_{a}_{b}" for a in ("target", "done") for b in ("low", "high", "peak")),
        *(f"sensor.pace_rider_rides_last_ride{n}" for n in ("", "_load", "_time")),
    }
    devices = {d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    assert "Pace Rider Pace" not in devices


async def test_pacer_then_plan_entities(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    entry = full_entry(left=86400)
    await set_up(hass, entry)
    assert hass.states.get("sensor.pace_rider_pace_plan_day") is None
    today = fixture("today")
    today["program"]["forecast_ai"] = True
    mock_xert(aioclient_mock, training__today=today, training__pacer={"available": False})
    await pass_time(hass, freezer, minutes=16)
    assert value(hass, "sensor.pace_rider_pace_plan_day") == "21"
    assert value(hass, "sensor.pace_rider_pace_plan_completion") == "74"
    assert value(hass, "sensor.pace_rider_pace_plan_outlook") == "on_track"
    assert value(hass, "sensor.pace_rider_pace_state") == "slightly_behind"
    assert value(hass, "sensor.pace_rider_pace_difference") == "unavailable"
    assert "sensor.pace_rider_pace_difference" in ids(hass, entry)


async def test_yesterdays_today_is_unknown(hass, aioclient_mock, freezer):
    freezer.move_to("2026-12-23 22:55:00+00:00")
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    today = ("target", "done", "left", "workout_of_the_day", "reason", "done_low")
    assert value(hass, "sensor.pace_rider_today_done") == "54.0"
    freezer.move_to("2026-12-23 23:00:00+00:00")  # Midnight in Amsterdam.
    await pass_time(hass, freezer, seconds=1)
    assert {value(hass, f"sensor.pace_rider_today_{key}") for key in today} == {"unknown"}
    assert value(hass, "sensor.pace_rider_fitness_threshold_power") == "268"


async def test_long_reason_cut(hass, aioclient_mock):
    today = fixture("today")
    today["targets"]["reason"]["summary"] = "x" * 300
    mock_xert(aioclient_mock, training__today=today)
    await set_up(hass, full_entry())
    state = hass.states.get("sensor.pace_rider_today_reason")
    assert state.state == "x" * 254 + "…"
    assert state.attributes["full_text"] == "x" * 300


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("Untrained", "untrained"),
        ("Recreational", "recreational"),
        ("Trained", "trained"),
        ("Competitive", "competitive"),
        ("Elite", "elite"),
        ("Pro Level", "pro_level"),
        ("Pro-Level", "pro_level"),
    ],
)
async def test_every_level(hass, aioclient_mock, level, expected):
    """Xert's whole scale, from 0 to 5 stars."""
    mock_xert(aioclient_mock, training__status=fixture("status") | {"level": level})
    await set_up(hass, full_entry())
    assert value(hass, "sensor.pace_rider_fitness_level") == expected


async def test_new_wording_from_xert_is_unknown(hass, aioclient_mock):
    """A status we don't know must not break the other sensors."""
    mock_xert(aioclient_mock, training__status=fixture("status") | {"freshness": "Sparkling"})
    await set_up(hass, full_entry())
    assert value(hass, "sensor.pace_rider_fitness_status") == "unknown"
    assert value(hass, "sensor.pace_rider_fitness_stars") == "3.4"


async def test_old_data_becomes_unavailable(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    mock_xert(aioclient_mock, everything=500)
    for _ in range(9):
        await pass_time(hass, freezer, minutes=16)
    assert value(hass, "sensor.pace_rider_fitness_threshold_power") == "unavailable"
    assert value(hass, "sensor.pace_rider_last_update") == "2026-12-23T12:00:00+00:00"


async def test_last_update_ignores_slow_groups_that_are_on_schedule(hass, aioclient_mock, freezer):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry(left=86400))
    await pass_time(hass, freezer, minutes=15, seconds=1)
    assert value(hass, "sensor.pace_rider_last_update") == "2026-12-23T12:15:01+00:00"


async def test_refresh_button_and_service(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    entry = full_entry()
    await set_up(hass, entry)
    await hass.services.async_call("button", "press", {"entity_id": "button.pace_rider_refresh"}, blocking=True)
    assert len(requests(aioclient_mock, "user")) == 2
    await hass.services.async_call(DOMAIN, "refresh_data", {}, blocking=True)
    assert len(requests(aioclient_mock, "user")) == 3
    await hass.services.async_call(DOMAIN, "refresh_data", {"entry_id": entry.entry_id}, blocking=True)
    assert len(requests(aioclient_mock, "user")) == 4
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "refresh_data", {"entry_id": "nope"}, blocking=True)


async def test_download_workout_service_gone(hass, aioclient_mock):
    mock_xert(aioclient_mock)
    await set_up(hass, full_entry())
    assert set(hass.services.async_services()[DOMAIN]) == {"refresh_data"}


@pytest.mark.parametrize("make", [full_entry, basic_entry])
async def test_diagnostics_redacts(hass, aioclient_mock, make):
    from custom_components.pace_rider.diagnostics import async_get_config_entry_diagnostics

    mock_xert(aioclient_mock)
    entry = make()
    await set_up(hass, entry)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    private = ("ACCESS1", "REFRESH1", "xa_mine", "xk_key", "xs_secret", "rider1", "Rider One", "example.com")
    rides = ("Lunch ride", "ride3", "Steady tempo", "wo1", "Hill repeats")
    assert [word for word in (*private, *rides) if word in text] == []
    assert result["access"] == entry.data["access"]
    assert result["groups"]["fitness"]["last_error"] is None
    assert "threshold" in result["groups"]["fitness"]["fields"]


async def test_diagnostics_when_xert_fails_at_start(hass, aioclient_mock):
    """That is when they are needed most."""
    from custom_components.pace_rider.diagnostics import async_get_config_entry_diagnostics

    mock_xert(aioclient_mock, everything=500)
    entry = full_entry()
    await set_up(hass, entry)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result == {"access": "full", "first_account": True, "state": "setup_retry", "signed_in": True}


async def test_upgraded_sensor_is_taken_over(hass, aioclient_mock):
    """The entity renamed by the 2.x upgrade is the one that gets the new value."""
    mock_xert(aioclient_mock)
    entry = full_entry()
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_status", suggested_object_id="old_fitness_status", config_entry=entry
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert value(hass, "sensor.old_fitness_status") == "fresh"
    assert hass.states.get("sensor.pace_rider_fitness_status") is None
