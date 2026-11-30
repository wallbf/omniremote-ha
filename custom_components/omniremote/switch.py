"""Explicit power switch per device."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from .entity import OmniRemoteEntity
from .entity_map import build_device_specs


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for device in coordinator.data.devices.values():
        for spec in build_device_specs(device):
            if spec.platform == "switch":
                entities.append(OmniRemotePowerSwitch(coordinator, spec))
    async_add_entities(entities)


class OmniRemotePowerSwitch(OmniRemoteEntity, SwitchEntity):
    @property
    def available(self) -> bool:
        if not super().available:
            return False
        device = self.device
        return device.get("online") is not None or device.get("phase") is not None

    @property
    def is_on(self):
        device = self.device
        online = device.get("online")
        return online if online is not None else device.get("last_confirmed")

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.power(self._device_id, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.power(self._device_id, False)
