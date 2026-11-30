"""Connectivity sensor per device."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .entity import OmniRemoteEntity
from .entity_map import build_device_specs


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    entities = []
    for device in coordinator.data.devices.values():
        for spec in build_device_specs(device):
            if spec.platform == "binary_sensor":
                entities.append(OmniRemoteConnectivity(coordinator, spec))
    async_add_entities(entities)


class OmniRemoteConnectivity(OmniRemoteEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self):
        return self.device.get("online")
