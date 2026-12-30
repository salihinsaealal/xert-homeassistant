"""The integration serves the Pace Rider cards: a Lovelace resource in storage mode, else an injected script."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.pace_rider.cards import _digest, async_register_cards

from .common import full_entry, mock_xert


@pytest.fixture(autouse=True)
def xert(aioclient_mock):
    mock_xert(aioclient_mock)


def _entry(hass, n: int):
    entry = full_entry(prefix=f"pace_rider_{n}", username=f"rider{n}", name=f"Rider {n}")
    entry.add_to_hass(hass)
    return entry


async def test_cards_js_served(hass, hass_client):
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    resp = await (await hass_client()).get("/pace_rider_cards/cards.js")
    assert resp.status == 200
    assert "Pace Rider cards" in await resp.text()


async def test_pictures_are_served_and_may_be_kept(hass, hass_client):
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client()
    picture = await client.get("/pace_rider_cards/pictures/block-day.avif")
    assert picture.status == 200
    assert "max-age" in picture.headers["Cache-Control"]
    script = await client.get("/pace_rider_cards/cards.js")
    assert "max-age" not in script.headers.get("Cache-Control", "")


def test_any_changed_script_changes_the_address(tmp_path):
    (tmp_path / "frontend").mkdir()
    for name in ("cards.js", "road.js"):
        (tmp_path / "frontend" / name).write_text("1")
    with patch("custom_components.pace_rider.cards._HERE", tmp_path):
        before = _digest()
        (tmp_path / "frontend" / "road.js").write_text("2")
        assert _digest() != before


async def test_js_url_added_once(hass, stub_frontend):
    add_js = stub_frontend
    first, second = _entry(hass, 1), _entry(hass, 2)
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(first.entry_id)
    await hass.async_block_till_done()
    assert second.state.value == "loaded"
    assert add_js.call_count == 1
    assert add_js.call_args.args[1].startswith("/pace_rider_cards/cards.js?v=")


class FakeResources:
    """Stand-in for Lovelace's resource collection."""

    def __init__(self, items=None, loaded=True):
        self.items = list(items or [])
        self.loaded = loaded
        self.async_create_item = AsyncMock(
            side_effect=lambda d: self.items.append({"id": "new", "url": d["url"], "type": d["res_type"]})
        )
        self.async_update_item = AsyncMock(side_effect=self._update)
        self.async_delete_item = AsyncMock(
            side_effect=lambda i: self.items.__setitem__(slice(None), [x for x in self.items if x["id"] != i])
        )

    def _update(self, item_id, data):
        for x in self.items:
            if x["id"] == item_id:
                x.update(url=data["url"], type=data["res_type"])

    def async_items(self):
        return self.items

    async def async_get_info(self):
        self.loaded = True


def _lovelace(hass, resources, mode="storage"):
    hass.data["lovelace"] = SimpleNamespace(resource_mode=mode, resources=resources)


async def test_resource_created_in_storage_mode(hass, stub_frontend):
    res = FakeResources(loaded=False)
    _lovelace(hass, res)
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(res.items) == 1
    assert res.items[0]["url"].startswith("/pace_rider_cards/cards.js?v=")
    assert res.items[0]["type"] == "module"
    assert stub_frontend.call_count == 0


async def test_old_resource_updated_and_duplicates_dropped(hass, stub_frontend):
    res = FakeResources(
        [
            {"id": "a", "url": "/pace_rider_cards/cards.js?v=old", "type": "module"},
            {"id": "b", "url": "/pace_rider_cards/cards.js", "type": "module"},
        ]
    )
    _lovelace(hass, res)
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    res.async_update_item.assert_awaited_once()
    assert res.async_update_item.call_args.args[0] == "a"
    res.async_delete_item.assert_awaited_once_with("b")
    res.async_create_item.assert_not_awaited()


async def test_new_address_at_each_start(hass, stub_frontend):
    """A proxy can keep a "not found" from while Home Assistant started, so that address isn't used again."""
    res = FakeResources()
    _lovelace(hass, res)
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    first = res.items[0]["url"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert res.items[0]["url"] == first  # Only a start changes it.

    del hass.data["pace_rider_cards_url"]
    with patch.object(hass.http, "async_register_static_paths"):
        await async_register_cards(hass)
    assert len(res.items) == 1
    assert res.items[0]["url"] != first
    assert res.items[0]["url"].startswith("/pace_rider_cards/cards.js?v=")


async def test_yaml_mode_injects_script(hass, stub_frontend):
    _lovelace(hass, FakeResources(), mode="yaml")
    entry = _entry(hass, 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert stub_frontend.call_count == 1


async def test_resource_removed_with_last_account(hass, stub_frontend):
    res = FakeResources()
    _lovelace(hass, res)
    first, second = _entry(hass, 1), _entry(hass, 2)
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(first.entry_id)
    await hass.async_block_till_done()
    assert len(res.items) == 1  # an account is left
    assert await hass.config_entries.async_remove(second.entry_id)
    await hass.async_block_till_done()
    assert res.items == []
