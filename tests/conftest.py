"""Shared fixtures."""

import pytest
from pytest_homeassistant_custom_component.common import MockModule, mock_integration


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/xert in every test."""
    yield


@pytest.fixture(autouse=True)
def allow_local_server(request):
    """The login check runs its own local server; HA's test kit blocks sockets otherwise."""
    if request.module.__name__.endswith("test_login_check"):
        request.getfixturevalue("socket_enabled")


@pytest.fixture(autouse=True)
def stub_dependencies(request):
    """Stand in for HA's frontend (not in the test kit), and for the recorder where unused."""
    if "hass" not in request.fixturenames:
        return
    real_recorder = "recorder_mock" in request.fixturenames
    hass = request.getfixturevalue("hass")
    mock_integration(hass, MockModule("frontend"))
    if not real_recorder:
        mock_integration(hass, MockModule("recorder"))
