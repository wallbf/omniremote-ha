from types import SimpleNamespace

import aiohttp
import pytest
from aiohttp import web

from custom_components import omniremote
from custom_components.omniremote import binary_sensor, button, remote, switch
from custom_components.omniremote.const import STANDARD_KEYS
from custom_components.omniremote.coordinator import Snapshot
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from tests.helpers import free_port, start_app


DEVICE = {
    "id": "tv",
    "name": "TV",
    "driver": "xiaomi_tv",
    "online": True,
    "phase": None,
    "reason": "",
    "last_confirmed": True,
    "transport_ready": True,
    "supported_keys": list(STANDARD_KEYS) + ["wakeup", "sleep"],
}


class FakeCoordinator:
    def __init__(self, device=DEVICE):
        self.entry = SimpleNamespace(entry_id="entry")
        self.data = Snapshot(devices={device["id"]: dict(device)})
        self.last_update_success = True
        self.sent = []
        self.powered = []

    async def send_keys(self, device_id, keys, **kwargs):
        self.sent.append((device_id, keys, kwargs))

    async def power(self, device_id, target):
        self.powered.append((device_id, target))


def entry(coordinator):
    return SimpleNamespace(entry_id="entry", runtime_data=coordinator)


async def collect(setup, coordinator):
    entities = []
    await setup(None, entry(coordinator), entities.extend)
    return entities


async def test_remote_entity_sends_commands_and_power():
    coordinator = FakeCoordinator()
    entities = await collect(remote.async_setup_entry, coordinator)
    assert len(entities) == 1
    entity = entities[0]
    assert entity.is_on is True
    assert entity.unique_id == "entry_tv_remote"
    assert entity.available is True
    assert entity.extra_state_attributes["online"] is True

    await entity.async_send_command("volup", hold_secs=0.12, num_repeats=2, delay_secs=0)
    assert coordinator.sent == [(
        "tv", ["volup"], {"hold_ms": 120, "repeats": 2, "delay_ms": 0}
    )]
    await entity.async_turn_off()
    assert coordinator.powered == [("tv", False)]

    await entity.async_send_command(["power", "up"])
    assert coordinator.powered[-1] == ("tv", False)
    assert coordinator.sent[-1][1] == ["up"]


async def test_remote_power_unknown_raises():
    coordinator = FakeCoordinator({**DEVICE, "online": None})
    entity = (await collect(remote.async_setup_entry, coordinator))[0]
    with pytest.raises(HomeAssistantError):
        await entity.async_send_command("power")


async def test_switch_entity_state_and_actions():
    coordinator = FakeCoordinator()
    entity = (await collect(switch.async_setup_entry, coordinator))[0]
    assert entity.is_on is True
    assert entity.unique_id == "entry_tv_power"
    await entity.async_turn_off()
    assert coordinator.powered == [("tv", False)]
    coordinator.data = Snapshot(devices={"tv": {**DEVICE, "online": None,
                                                "last_confirmed": False}})
    assert entity.is_on is False


async def test_binary_sensor_entity():
    coordinator = FakeCoordinator()
    entity = (await collect(binary_sensor.async_setup_entry, coordinator))[0]
    assert entity.is_on is True
    assert entity.unique_id == "entry_tv_connectivity"
    coordinator.data = Snapshot(devices={"tv": {**DEVICE, "online": None}})
    assert entity.is_on is None


async def test_buttons_are_generated_from_supported_keys():
    coordinator = FakeCoordinator()
    entities = await collect(button.async_setup_entry, coordinator)
    keys = [entity.spec.key for entity in entities]
    assert "power" not in keys
    assert "up" in keys and "wakeup" in keys and "sleep" in keys
    assert len(entities) == len(STANDARD_KEYS) + 1
    target = next(entity for entity in entities if entity.spec.key == "volume_up")
    await target.async_press()
    assert coordinator.sent == [("tv", ["volume_up"], {})]
    assert target.translation_key == "volume_up"
    assert target.unique_id == "entry_tv_button_volume_up"


async def test_entities_become_unavailable_when_device_disappears():
    coordinator = FakeCoordinator()
    entity = (await collect(remote.async_setup_entry, coordinator))[0]
    coordinator.data = Snapshot(devices={})
    assert entity.available is False


class FakeConfigEntries:
    def __init__(self):
        self.forwarded = []
        self.unloaded = []
        self.unique_ids = set()

    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded.append((entry, platforms))

    async def async_unload_platforms(self, entry, platforms):
        self.unloaded.append((entry, platforms))
        return True


class FakeHass:
    def __init__(self, session):
        self.session = session
        self.config_entries = FakeConfigEntries()
        self.data = {}


async def test_integration_setup_and_unload_with_real_coordinator():
    app = web.Application()

    async def device_list(request):
        return web.json_response({"ok": True, "devices": [DEVICE]})

    app.router.add_get("/v1/devices", device_list)
    base, runner = await start_app(app)
    try:
        async with aiohttp.ClientSession() as session:
            hass = FakeHass(session)
            config_entry = SimpleNamespace(
                entry_id="entry",
                data={"connection_type": "http", "url": base},
                options={},
                runtime_data=None,
            )
            assert await omniremote.async_setup_entry(hass, config_entry) is True
            assert config_entry.runtime_data.data.devices["tv"]["name"] == "TV"
            assert hass.config_entries.forwarded
            assert await omniremote.async_unload_entry(hass, config_entry) is True
            assert hass.config_entries.unloaded
    finally:
        await runner.cleanup()


async def test_integration_setup_raises_config_entry_not_ready():
    async with aiohttp.ClientSession() as session:
        hass = FakeHass(session)
        config_entry = SimpleNamespace(
            entry_id="entry",
            data={
                "connection_type": "http",
                "url": f"http://127.0.0.1:{free_port()}",
            },
            options={},
            runtime_data=None,
        )
        with pytest.raises(ConfigEntryNotReady):
            await omniremote.async_setup_entry(hass, config_entry)
