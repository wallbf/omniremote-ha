"""Shared ten-second polling and service-error translation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import (
    OmniRemoteClient,
    OmniRemoteError,
    connection_from_entry,
)
from .const import DOMAIN, DEFAULT_SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Snapshot:
    devices: dict[str, dict[str, Any]]


class OmniRemoteCoordinator(DataUpdateCoordinator[Snapshot]):
    def __init__(self, hass, entry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.entry = entry
        merged = {**entry.data, **(getattr(entry, "options", None) or {})}
        connection = connection_from_entry(merged)
        session = async_get_clientsession(hass)
        self.client = OmniRemoteClient.from_connection(connection, session=session)

    async def _async_update_data(self) -> Snapshot:
        try:
            devices = await self.client.devices()
        except OmniRemoteError as error:
            raise UpdateFailed(str(error)) from error
        return Snapshot(
            devices={
                device["id"]: device
                for device in devices
                if isinstance(device, dict) and isinstance(device.get("id"), str)
            }
        )

    async def _run(self, operation, *args, **kwargs) -> Any:
        try:
            result = await operation(*args, **kwargs)
        except OmniRemoteError as error:
            raise HomeAssistantError(str(error)) from None
        try:
            await self.async_refresh()
        except Exception:  # noqa: BLE001 - the command itself already succeeded
            pass
        return result

    async def send_keys(self, device_id: str, keys: list[str], **kwargs) -> Any:
        return await self._run(self.client.send_keys, device_id, keys, **kwargs)

    async def power(self, device_id: str, target: bool) -> Any:
        return await self._run(self.client.power, device_id, target)

    async def async_shutdown(self) -> None:
        await self.client.close()
