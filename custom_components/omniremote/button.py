"""One button per supported key (power is handled by the switch)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .entity import OmniRemoteEntity
from .entity_map import build_device_specs


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for device in coordinator.data.devices.values():
        for spec in build_device_specs(device):
            if spec.platform == "button":
                entities.append(OmniRemoteButton(coordinator, spec))
    async_add_entities(entities)


class OmniRemoteButton(OmniRemoteEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.coordinator.send_keys(self._device_id, [self.spec.key])
