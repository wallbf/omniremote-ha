import asyncio
from types import MappingProxyType

import aiohttp
import pytest
from aiohttp import web

from custom_components.omniremote.client import (
    ConnectionInfo,
    OmniRemoteClient,
    OmniRemoteError,
    async_validate_connection,
    normalize_connection,
)
from custom_components.omniremote.const import CONNECTION_HTTP, CONNECTION_UNIX
from tests.helpers import free_port, start_app


def test_normalize_connection_variants():
    unix = normalize_connection({"connection_type": "unix", "socket_path": " /tmp/x.sock "})
    assert unix.connection_type == CONNECTION_UNIX
    assert unix.socket_path == "/tmp/x.sock"
    assert unix.unique_id == "unix:/tmp/x.sock"

    http = normalize_connection({"connection_type": "http", "url": "http://127.0.0.1:8787/"})
    assert http.connection_type == CONNECTION_HTTP
    assert http.url == "http://127.0.0.1:8787"
    assert http.unique_id == "http:http://127.0.0.1:8787"

    assert http.entry_data() == {"connection_type": "http", "url": "http://127.0.0.1:8787"}

    proxied = normalize_connection(
        MappingProxyType({"connection_type": "http", "url": "http://127.0.0.1:8787"})
    )
    assert proxied == http


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"connection_type": "unix", "socket_path": ""},
        {"connection_type": "http", "url": "ftp://host"},
        {"connection_type": "http", "url": "http://"},
        {"connection_type": "http", "url": "http://host/path?x=1"},
        {"connection_type": "bogus"},
        "not-a-dict",
    ],
)
def test_normalize_connection_rejects(data):
    with pytest.raises(ValueError):
        normalize_connection(data)


def test_unix_client_never_reuses_tcp_session():
    session = object()
    client = OmniRemoteClient.from_connection(
        ConnectionInfo(CONNECTION_UNIX, socket_path="/tmp/x.sock"), session=session
    )
    assert client._session is None
    assert client._base_url == "http://localhost"


def test_client_requires_exactly_one_endpoint():
    with pytest.raises(ValueError):
        OmniRemoteClient()
    with pytest.raises(ValueError):
        OmniRemoteClient(socket_path="/x", url="http://x")


@pytest.fixture
async def api_server():
    calls = {"power": None, "keys": None}
    app = web.Application()

    async def health(request):
        return web.json_response({"ok": True, "version": "0.1.0", "devices": 1})

    async def devices(request):
        return web.json_response({"ok": True, "devices": [{"id": "tv", "name": "TV"}]})

    async def power(request):
        calls["power"] = await request.json()
        return web.json_response({"ok": True, "device": {"id": "tv", "online": True}})

    async def keys(request):
        calls["keys"] = await request.json()
        return web.json_response({"ok": True, "sent": ["volume_up"]})

    async def rejected(request):
        return web.json_response(
            {"ok": False, "error": {"code": "power_busy", "message": "busy"}},
            status=409,
        )

    async def malformed(request):
        return web.Response(text="not json", content_type="text/plain")

    async def slow(request):
        await asyncio.sleep(1)
        return web.json_response({"ok": True})

    async def device_detail(request):
        return web.json_response({"ok": True, "device": {"id": "tv"}})

    async def pairing(request):
        return web.json_response({"ok": True, "pairing_open": True})

    app.router.add_get("/v1/health", health)
    app.router.add_get("/v1/devices", devices)
    app.router.add_get("/v1/devices/tv", device_detail)
    app.router.add_post("/v1/devices/tv/power", power)
    app.router.add_post("/v1/devices/tv/keys", keys)
    app.router.add_post("/v1/ble/pairing-window", pairing)
    app.router.add_get("/v1/rejected", rejected)
    app.router.add_get("/v1/malformed", malformed)
    app.router.add_get("/v1/slow", slow)
    base, runner = await start_app(app)
    async with aiohttp.ClientSession() as session:
        yield session, base, calls
    await runner.cleanup()


async def test_client_health_devices_power_keys(api_server):
    session, base, calls = api_server
    client = OmniRemoteClient(session=session, url=base)
    assert (await client.health())["version"] == "0.1.0"
    assert (await client.devices())[0]["id"] == "tv"
    assert (await client.device("tv"))["id"] == "tv"
    assert (await client.power("tv", True))["online"] is True
    assert calls["power"] == {"target": "on"}
    assert (await client.send_keys("tv", ["volume_up"], hold_ms=120))["sent"]
    assert calls["keys"] == {
        "keys": ["volume_up"], "hold_ms": 120, "repeats": 1, "delay_ms": 400
    }
    assert (await client.pairing_window(60))["pairing_open"] is True


async def test_client_maps_api_errors(api_server):
    session, base, _ = api_server
    client = OmniRemoteClient(session=session, url=base)
    with pytest.raises(OmniRemoteError) as error:
        await client._request("GET", "/v1/rejected")
    assert error.value.code == "power_busy"
    assert error.value.status == 409
    assert str(error.value) == "busy"

    with pytest.raises(OmniRemoteError) as error:
        await client._request("GET", "/v1/malformed")
    assert error.value.code == "invalid_response"


async def test_client_connection_refused_and_timeout():
    client = OmniRemoteClient(url=f"http://127.0.0.1:{free_port()}", timeout=0.5)
    with pytest.raises(OmniRemoteError) as error:
        await client.health()
    # Some Windows network stacks turn a refused loopback connect into a
    # timeout; both are expected, non-secret transport failures.
    assert error.value.code in ("cannot_connect", "timeout")
    await client.close()

    app = web.Application()

    async def slow(request):
        await asyncio.sleep(1)
        return web.json_response({"ok": True})

    app.router.add_get("/v1/health", slow)
    base, runner = await start_app(app)
    client = OmniRemoteClient(url=base, timeout=0.05)
    try:
        with pytest.raises(OmniRemoteError) as error:
            await client.health()
        assert error.value.code == "timeout"
    finally:
        await client.close()
        await runner.cleanup()


async def test_validate_connection_success_and_failure():
    app = web.Application()

    async def health(request):
        return web.json_response({"ok": True})

    app.router.add_get("/v1/health", health)
    base, runner = await start_app(app)
    try:
        await async_validate_connection(
            ConnectionInfo(CONNECTION_HTTP, url=base), timeout=2
        )
    finally:
        await runner.cleanup()
    with pytest.raises(OmniRemoteError):
        await async_validate_connection(
            ConnectionInfo(CONNECTION_HTTP, url=f"http://127.0.0.1:{free_port()}"),
            timeout=0.3,
        )
