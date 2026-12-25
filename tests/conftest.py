"""Shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/xert in every test."""
    yield


@pytest.fixture(autouse=True)
def allow_local_server(request):
    """The login check runs its own local server; HA's test kit blocks sockets otherwise."""
    if request.module.__name__.endswith("test_login_check"):
        request.getfixturevalue("socket_enabled")
