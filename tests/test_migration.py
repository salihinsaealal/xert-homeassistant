"""Upgrading an account from 2.x."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pace_rider.const import DOMAIN


def old_entry(username="rider@example.com"):
    return MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title=username,
        unique_id=username,
        data={
            "username": username,
            "access_token": "OLD",
            "refresh_token": "OLD",
            "expires_in": 3600,
            "token_expires_at": "2026-10-01T00:00:00+00:00",
        },
    )


async def setup(hass, entry):
    if not hass.config_entries.async_get_entry(entry.entry_id):
        entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_v1_entry_becomes_v2_and_asks_to_sign_in(hass):
    entry = old_entry()
    await setup(hass, entry)
    assert entry.version == 2
    assert entry.data["prefix"] == "pace_rider"
    assert entry.data["username"] is None
    assert entry.unique_id is None
    assert "OLD" not in str(entry.data)
    assert "@" not in entry.title + entry.data["name"]
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_two_v1_accounts_get_different_prefixes(hass):
    first, second = old_entry(), old_entry("ali@example.com")
    first.add_to_hass(hass)
    second.add_to_hass(hass)
    await setup(hass, first)
    assert {first.data["prefix"], second.data["prefix"]} == {"pace_rider", "pace_rider_ali"}


def register(hass, entry, key):
    return er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_{key}", suggested_object_id=f"old_{key}", config_entry=entry
    )


async def test_v1_entities_renamed_or_removed(hass):
    entry = old_entry()
    entry.add_to_hass(hass)
    for key in ("fitness_status", "recent_activity", "wotd", "training_progress", "workout_manager", "token_status"):
        register(hass, entry, key)
    await setup(hass, entry)
    found = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert {(e.entity_id, e.unique_id) for e in found} == {
        ("sensor.pace_rider_fitness_status", f"{entry.entry_id}_status"),
        ("sensor.pace_rider_rides_last_ride", f"{entry.entry_id}_last_ride"),
        ("sensor.pace_rider_today_workout_of_the_day", f"{entry.entry_id}_workout_of_the_day"),
    }


async def test_migration_when_new_id_is_taken(hass):
    entry = old_entry()
    entry.add_to_hass(hass)
    register(hass, entry, "fitness_status")
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", "other", "x", suggested_object_id="pace_rider_fitness_status")
    await setup(hass, entry)
    assert entry.version == 2
    assert registry.async_get("sensor.old_fitness_status").unique_id == f"{entry.entry_id}_status"
