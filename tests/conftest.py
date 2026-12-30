"""Shared fixtures."""

from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockModule, mock_integration


@pytest.fixture(autouse=True)
def home_assistant(request):
    """Load custom_components/pace_rider, without HA's frontend, which isn't in the test kit."""
    if "hass" not in request.fixturenames:
        return
    real_recorder = "recorder_mock" in request.fixturenames
    if real_recorder:
        request.getfixturevalue("recorder_mock")  # Has to come before hass.
    hass = request.getfixturevalue("hass")
    request.getfixturevalue("enable_custom_integrations")
    request.getfixturevalue("hass_storage")  # Nothing is written to disk.
    mock_integration(hass, MockModule("frontend"))
    if not real_recorder:
        mock_integration(hass, MockModule("recorder"))


@pytest.fixture(autouse=True)
def allow_local_server(request):
    """The login check runs its own local server; HA's test kit blocks sockets otherwise."""
    if request.module.__name__.endswith("test_login_check"):
        request.getfixturevalue("socket_enabled")


@pytest.fixture(autouse=True)
def stub_frontend():
    """Stand in for the script HA's frontend would load; yields add_extra_js_url."""
    with patch("custom_components.pace_rider.cards.add_extra_js_url") as add_js:
        yield add_js
