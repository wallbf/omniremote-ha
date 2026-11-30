from types import SimpleNamespace

import pytest

from custom_components.omniremote import config_flow
from custom_components.omniremote.config_flow import (
    OmniRemoteConfigFlow,
    OmniRemoteOptionsFlow,
)
from custom_components.omniremote.const import CONF_CONNECTION_TYPE, CONF_URL
from tests.helpers import free_port, start_app


class ConfigEntries:
    def __init__(self):
        self.unique_ids = set()


class FakeHass:
    def __init__(self):
        self.config_entries = ConfigEntries()
        self.data = {}


@pytest.fixture
async def health_server():
    from aiohttp import web

    app = web.Application()

    async def health(request):
        return web.json_response({"ok": True})

    app.router.add_get("/v1/health", health)
    base, runner = await start_app(app)
    yield base
    await runner.cleanup()


def flow():
    instance = OmniRemoteConfigFlow()
    instance.hass = FakeHass()
    return instance


async def test_user_step_http_creates_entry(health_server):
    instance = flow()
    result = await instance.async_step_user(
        {"connection_type": "http", "url": health_server}
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "OmniRemote"
    assert result["data"] == {"connection_type": "http", "url": health_server}
    assert instance.unique_id == f"http:{health_server}"


async def test_user_step_shows_form_initially():
    result = await flow().async_step_user()
    assert result["type"] == "form"
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    assert CONF_CONNECTION_TYPE in result["data_schema"].schema


async def test_user_step_invalid_connection_shows_form():
    result = await flow().async_step_user(
        {"connection_type": "http", "url": "not-a-url"}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_connection"}


async def test_user_step_cannot_connect_shows_form():
    result = await flow().async_step_user(
        {"connection_type": "http", "url": f"http://127.0.0.1:{free_port()}"}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_step_duplicate_aborts(health_server):
    instance = flow()
    instance.hass.config_entries.unique_ids.add(f"http:{health_server}")
    with pytest.raises(config_flow.config_entries.AbortFlow):
        await instance.async_step_user({"connection_type": "http", "url": health_server})


async def test_user_step_unix_validates_through_helper(monkeypatch):
    calls = []

    async def validate(connection, timeout=5):
        calls.append(connection)

    monkeypatch.setattr(config_flow, "async_validate_connection", validate)
    result = await flow().async_step_user(
        {"connection_type": "unix", "socket_path": "/tmp/omni.sock"}
    )
    assert result["type"] == "create_entry"
    assert result["data"] == {"connection_type": "unix", "socket_path": "/tmp/omni.sock"}
    assert len(calls) == 1


async def test_options_flow_updates_endpoint(monkeypatch):
    calls = []

    async def validate(connection, timeout=5):
        calls.append(connection)

    monkeypatch.setattr(config_flow, "async_validate_connection", validate)
    entry = SimpleNamespace(
        data={"connection_type": "unix", "socket_path": "/old.sock"},
        options={},
    )
    instance = OmniRemoteOptionsFlow(entry)
    result = await instance.async_step_init()
    assert result["type"] == "form"
    result = await instance.async_step_init(
        {"connection_type": "unix", "socket_path": "/new.sock"}
    )
    assert result["type"] == "create_entry"
    assert result["data"] == {"connection_type": "unix", "socket_path": "/new.sock"}
    assert len(calls) == 1


async def test_options_flow_invalid(monkeypatch):
    entry = SimpleNamespace(data={}, options={})
    instance = OmniRemoteOptionsFlow(entry)
    result = await instance.async_step_init({"connection_type": "http", "url": "bad"})
    assert result["errors"] == {"base": "invalid_connection"}


def test_async_get_options_flow():
    assert isinstance(
        OmniRemoteConfigFlow.async_get_options_flow(SimpleNamespace()),
        OmniRemoteOptionsFlow,
    )
