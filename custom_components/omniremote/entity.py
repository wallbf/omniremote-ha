"""Shared entity base for every platform."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .entity_map import EntitySpec, device_info


class OmniRemoteEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, spec: EntitySpec) -> None:
        super().__init__(coordinator)
        self.spec = spec
        self._device_id = spec.device_id
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{spec.device_id}_{spec.suffix}"
        )
        if spec.platform == "remote":
            self._attr_name = None
        elif spec.translation_key is not None:
            self._attr_translation_key = spec.translation_key
        else:
            self._attr_name = spec.name or spec.key
        if spec.icon:
            self._attr_icon = spec.icon
        self._attr_device_info = device_info(
            coordinator.entry.entry_id, self.device
        )

    @property
    def device(self) -> dict[str, Any]:
        if self.coordinator.data is None:
            return {"id": self._device_id}
        return self.coordinator.data.devices.get(self._device_id, {"id": self._device_id})

    @property
    def available(self) -> bool:
        return bool(
            super().available
            and self.coordinator.data is not None
            and self._device_id in self.coordinator.data.devices
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        device = self.device
        return {
            "online": device.get("online"),
            "phase": device.get("phase"),
            "reason": device.get("reason"),
            "transport_ready": device.get("transport_ready"),
        }
