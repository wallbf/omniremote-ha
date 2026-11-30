"""One remote entity per core device."""

from __future__ import annotations

from homeassistant.components.remote import RemoteEntity
from homeassistant.exceptions import HomeAssistantError

from .entity import OmniRemoteEntity
from .entity_map import build_device_specs


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for device in coordinator.data.devices.values():
        for spec in build_device_specs(device):
            if spec.platform == "remote":
                entities.append(OmniRemote(coordinator, spec))
    async_add_entities(entities)


class OmniRemote(OmniRemoteEntity, RemoteEntity):
    _attr_name = None
    _attr_translation_key = None

    @property
    def is_on(self):
        return self.device.get("online")

    async def async_send_command(self, command, **kwargs) -> None:
        keys = [command] if isinstance(command, str) else list(command)
        if "power" in keys:
            online = self.device.get("online")
            if not isinstance(online, bool):
                raise HomeAssistantError("Power state is unknown; use the power switch")
            await self.coordinator.power(self._device_id, not online)
            keys = [key for key in keys if key != "power"]
        if keys:
            await self.coordinator.send_keys(
                self._device_id,
                keys,
                hold_ms=max(80, round(float(kwargs.get("hold_secs", 0)) * 1000)),
                repeats=int(kwargs.get("num_repeats", 1)),
                delay_ms=max(0, round(float(kwargs.get("delay_secs", 0.4)) * 1000)),
            )

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.power(self._device_id, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.power(self._device_id, False)
