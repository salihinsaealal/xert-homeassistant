"""What people see before and around the integration: listing, dashboards and releases."""

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from custom_components.pace_rider.cards import CARDS_FILE
from custom_components.pace_rider.const import DOMAIN
from custom_components.pace_rider.entity import entity_id
from custom_components.pace_rider.history import STATISTICS, statistic_id
from custom_components.pace_rider.sensor import ACCOUNT_SENSORS, DEVICE_OF, SENSORS

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "pace_rider"
NAME = "Pace Rider (works with Xert)"
MANIFEST = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
CARDS = {
    f"pace-rider-{name}" for name in ("card", "pace-card", "today-card", "fitness-card", "graph-card", "week-card")
}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def walk(node):
    """Every mapping in a YAML file."""
    if isinstance(node, dict):
        yield node
        node = node.values()
    if isinstance(node, dict) or not isinstance(node, str):
        for child in node if hasattr(node, "__iter__") else ():
            yield from walk(child)


def test_plain_yaml_uses_only_built_in_cards():
    assert "custom:" not in read("dashboard/plain.yaml")


def test_yaml_entities_and_statistics_exist():
    off = {d.key for d in (*SENSORS, *ACCOUNT_SENSORS) if not d.entity_registry_enabled_default}
    known = {
        f"sensor.pace_rider_{key}" if device == "account" else f"sensor.pace_rider_{device}_{key}"
        for key, device in DEVICE_OF.items()
        if key not in off
    } | {statistic_id("pace_rider", key) for key in STATISTICS}
    used = set(re.findall(r"\b(?:sensor\.|pace_rider:)\w+", read("dashboard/plain.yaml")))
    assert len(used) > 20
    assert used <= known


def test_every_plain_section_hides_when_missing():
    blocks = yaml.safe_load(read("dashboard/plain.yaml"))
    assert len(blocks) == 5
    for block in blocks:
        (condition,) = block["visibility"]
        assert condition["condition"] == "state"
        assert condition["state_not"] == ["unavailable", "unknown"]
        assert condition["entity"].startswith("sensor.pace_rider_")


def test_plain_cards_hide_without_a_value():
    """Home Assistant takes an entity that isn't there for "unknown", not for "unavailable"."""
    conditions = [node for node in walk(yaml.safe_load(read("dashboard/plain.yaml"))) if "state_not" in node]
    assert len(conditions) > 5
    assert all(condition["state_not"] == ["unavailable", "unknown"] for condition in conditions)


def test_cards_yaml_uses_our_cards():
    nodes = list(walk(yaml.safe_load(read("dashboard/cards.yaml"))))
    used = {node["type"].removeprefix("custom:") for node in nodes if str(node.get("type", "")).startswith("custom:")}
    assert used and used <= CARDS


def test_version_only_in_manifest():
    version = MANIFEST["version"]
    for path in (*COMPONENT.rglob("*"), ROOT / "hacs.json", ROOT / "README.md"):
        if path.is_file() and path.suffix in {".py", ".js", ".json", ".yaml", ".md"} and path.name != "manifest.json":
            assert version not in path.read_text(encoding="utf-8"), path
    for gone in ("VERSION", "version.py", "strings.json"):
        assert not (COMPONENT / gone).exists()


def test_name_is_the_same_everywhere():
    assert MANIFEST["name"] == NAME
    assert json.loads(read("hacs.json")) == {"name": NAME, "homeassistant": "2026.2.0", "render_readme": True}
    assert f"# {NAME}\n" in read("README.md")


def test_readme_covers_every_card_and_file_it_links_to():
    readme = read("README.md")
    for card in CARDS:
        assert f"custom:{card}" in readme
    for target in re.findall(r'(?:\]\(|src=")(?!https?:|#)([^)"]+)', readme):
        assert (ROOT / target).exists(), target


def test_upgrade_guide_covers_every_old_attribute():
    guide = read("UPGRADE_GUIDE.md")
    old = """fitness_status training_progress workout_manager recent_activity token_status wotd
        weight signature_ftp signature_ltp signature_hie signature_pp tl_low tl_high tl_peak tl_total
        target_xss_low target_xss_high target_xss_peak target_xss_total source success
        total_workouts last_modified sample_workouts activity_type activity_date activity_timezone activity_timestamp
        description path token_expiry refresh_token_available last_successful_call
        type workout_id url difficulty download_workout""".split()
    assert [name for name in old if f"`{name}`" not in guide] == []


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_icons(name, size):
    data = (COMPONENT / "brand" / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (size, size)


def check_release(folder, tag, manifest="3.0.0", changelog="3.0.0"):
    (folder / "custom_components" / "pace_rider").mkdir(parents=True, exist_ok=True)
    (folder / "custom_components" / "pace_rider" / "manifest.json").write_text(json.dumps({"version": manifest}))
    (folder / "CHANGELOG.md").write_text(f"# Changelog\n\n## [{changelog}] - 2026-12-25\n\n## [2.0.2] - 2025-11-12\n")
    command = [sys.executable, str(ROOT / "scripts" / "check_release.py"), tag, str(folder)]
    return subprocess.run(command, capture_output=True, text=True, check=False)


def test_release_check(tmp_path):
    assert check_release(tmp_path, "v3.0.0").returncode == 0
    assert check_release(tmp_path, "3.0.0").returncode == 0  # Earlier tags had no v.
    for wrong in ({"tag": "v3.0.1"}, {"tag": "v3.0.0", "manifest": "3.0.1"}, {"tag": "v3.0.0", "changelog": "2.0.2"}):
        result = check_release(tmp_path, **wrong)
        assert result.returncode == 1
        assert "differ" in result.stderr


def test_this_repo_is_ready_for_its_own_version():
    command = [sys.executable, str(ROOT / "scripts" / "check_release.py"), MANIFEST["version"], str(ROOT)]
    assert subprocess.run(command, capture_output=True, check=False).returncode == 0


OLD_NAMES = re.compile(
    r"""(?:sensor|button)\.xert_|\bxert[:/]\w|custom:xert|["'`]xert["'`]|["'`]xert[-_]|xert_cards"""
    r"""|integration:\ xert\b|\bxert\.refresh|xert-(?:cards|art|core|plain)\b""",
    re.VERBOSE,
)


def test_no_name_of_ours_says_xert():
    """Xert's terms don't allow its name in ours. In sentences, "Xert" is Xert itself."""
    shipped = [
        path
        for folder in ("custom_components", "dashboard")
        for path in (ROOT / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    ]
    assert len(shipped) > 20
    ids = [entity_id("sensor", DOMAIN, device, key) for key, device in DEVICE_OF.items()]
    names = [DOMAIN, CARDS_FILE, *ids, *(statistic_id(DOMAIN, key) for key in STATISTICS), *CARDS]
    names += [str(path.relative_to(ROOT)) for path in shipped]
    assert [name for name in names if "xert" in name.lower()] == []
    for path in shipped:
        if path.suffix in {".py", ".js", ".json", ".yaml"}:
            assert OLD_NAMES.findall(path.read_text(encoding="utf-8")) == [], path


def test_upgrade_guide_covers_version_3():
    guide = read("UPGRADE_GUIDE.md")
    steps = re.search(r"## What to do\n\n(.+?)\n\n##", guide, re.DOTALL).group(1).splitlines()
    assert [step[:2] for step in steps] == ["1.", "2.", "3.", "4.", "5."]
    for card in CARDS:
        assert f"| `custom:{card.replace('pace-rider-', 'xert-', 1)}` | `custom:{card}` |" in guide
    for name in ("`pace_rider.refresh_data`", "`pace_rider:pace_rider_…`", "`button.pace_rider_refresh`"):
        assert name in guide


def test_readme_and_guide_name_only_entities_that_exist():
    known = {entity_id("sensor", DOMAIN, device, key) for key, device in DEVICE_OF.items()}
    known |= {statistic_id(DOMAIN, key) for key in STATISTICS}
    for name in ("README.md", "UPGRADE_GUIDE.md"):
        used = set(re.findall(r"`((?:sensor\.|pace_rider:)pace_rider_\w*[a-z])`", read(name)))
        assert used and used <= known, name
    assert OLD_NAMES.findall(read("README.md").replace("xert-homeassistant", "")) == []
