"""Small transport client for the OmniRemote JSON API."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import asyncio
from typing import Any
from urllib.parse import urlparse

import aiohttp

from .const import (
    CONF_CONNECTION_TYPE,
    CONF_SOCKET_PATH,
    CONF_URL,
    CONNECTION_HTTP,
    CONNECTION_UNIX,
    DEFAULT_TIMEOUT,
)


class OmniRemoteError(Exception):
    def __init__(self, message: str, *, code: str = "omniremote_error",
                 status: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class ConnectionInfo:
    connection_type: str
    socket_path: str | None = None
    url: str | None = None

    @property
    def unique_id(self) -> str:
        value = self.socket_path if self.connection_type == CONNECTION_UNIX else self.url
        return f"{self.connection_type}:{value}"

    def entry_data(self) -> dict[str, str]:
        if self.connection_type == CONNECTION_UNIX:
            return {CONF_CONNECTION_TYPE: CONNECTION_UNIX,
                    CONF_SOCKET_PATH: self.socket_path or ""}
        return {CONF_CONNECTION_TYPE: CONNECTION_HTTP, CONF_URL: self.url or ""}


def normalize_connection(data: Mapping[str, Any]) -> ConnectionInfo:
    if not isinstance(data, Mapping):
        raise ValueError("Connection settings must be an object")
    kind = data.get(CONF_CONNECTION_TYPE, CONNECTION_UNIX)
    if kind == CONNECTION_UNIX:
        path = data.get(CONF_SOCKET_PATH, "")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("A Unix socket path is required")
        return ConnectionInfo(CONNECTION_UNIX, socket_path=path.strip())
    if kind == CONNECTION_HTTP:
        url = data.get(CONF_URL, "")
        if not isinstance(url, str) or not url.strip():
            raise ValueError("An HTTP URL is required")
        url = url.strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("The URL must start with http:// or https:// and include a host")
        if parsed.query or parsed.fragment:
            raise ValueError("The URL must not contain a query or fragment")
        return ConnectionInfo(CONNECTION_HTTP, url=url)
    raise ValueError("connection_type must be unix or http")


def connection_from_entry(data: Mapping[str, Any]) -> ConnectionInfo:
    return normalize_connection(data)


class OmniRemoteClient:
    """One API client; owns its session only when it must create one."""

    def __init__(
        self,
        *,
        session: aiohttp.ClientSession | None = None,
        socket_path: str | None = None,
        url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        if bool(socket_path) == bool(url):
            raise ValueError("Exactly one of socket_path or url is required")
        self.socket_path = socket_path
        self.url = url.rstrip("/") if url else None
        self.timeout = timeout
        self._session = session
        self._owns_session = False
        self._base_url = self.url or "http://localhost"

    @classmethod
    def from_connection(
        cls,
        connection: ConnectionInfo,
        *,
        session: aiohttp.ClientSession | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> "OmniRemoteClient":
        if connection.connection_type != CONNECTION_HTTP:
            session = None
        return cls(
            session=session,
            socket_path=connection.socket_path,
            url=connection.url,
            timeout=timeout,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is not None:
            return self._session
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        if self.socket_path:
            connector = aiohttp.UnixConnector(path=self.socket_path)
            self._session = aiohttp.ClientSession(connector=connector, timeout=timeout)
        else:
            self._session = aiohttp.ClientSession(timeout=timeout)
        self._owns_session = True
        return self._session

    async def close(self) -> None:
        if self._session is not None and self._owns_session:
            await self._session.close()
        self._session = None
        self._owns_session = False

    async def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        session = await self._get_session()
        try:
            async with asyncio.timeout(self.timeout):
                async with session.request(
                    method, self._base_url + path, json=body
                ) as response:
                    try:
                        payload = await response.json(content_type=None)
                    except ValueError:
                        raise OmniRemoteError(
                            f"API returned HTTP {response.status} without JSON",
                            code="invalid_response",
                            status=response.status,
                        ) from None
                    if not isinstance(payload, dict):
                        raise OmniRemoteError("API returned an invalid response",
                                              code="invalid_response", status=response.status)
                    if not payload.get("ok"):
                        error = payload.get("error")
                        if not isinstance(error, dict):
                            error = {}
                        raise OmniRemoteError(
                            str(error.get("message") or f"HTTP {response.status}"),
                            code=str(error.get("code") or "api_error"),
                            status=response.status,
                        )
                    return payload
        except OmniRemoteError:
            raise
        except TimeoutError as error:
            raise OmniRemoteError("OmniRemote request timed out", code="timeout") from error
        except aiohttp.ClientError as error:
            raise OmniRemoteError(
                f"Cannot connect to OmniRemote ({type(error).__name__})",
                code="cannot_connect",
            ) from error

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/v1/health")

    async def devices(self) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/v1/devices")
        devices = payload.get("devices")
        if not isinstance(devices, list):
            raise OmniRemoteError("API response has no devices list", code="invalid_response")
        return devices

    async def device(self, device_id: str) -> dict[str, Any]:
        payload = await self._request("GET", f"/v1/devices/{device_id}")
        return payload.get("device", {})

    async def power(self, device_id: str, target: bool) -> dict[str, Any]:
        payload = await self._request(
            "POST", f"/v1/devices/{device_id}/power",
            {"target": "on" if target else "off"},
        )
        return payload.get("device", {})

    async def send_keys(
        self,
        device_id: str,
        keys: list[str],
        *,
        hold_ms: int = 80,
        repeats: int = 1,
        delay_ms: int = 400,
    ) -> dict[str, Any]:
        return await self._request(
            "POST", f"/v1/devices/{device_id}/keys",
            {
                "keys": keys,
                "hold_ms": hold_ms,
                "repeats": repeats,
                "delay_ms": delay_ms,
            },
        )

    async def pairing_window(self, seconds: int) -> dict[str, Any]:
        return await self._request(
            "POST", "/v1/ble/pairing-window", {"seconds": seconds}
        )


async def async_validate_connection(connection: ConnectionInfo, timeout: float = 5) -> None:
    """Open a short-lived client and require a valid health response."""
    client = OmniRemoteClient.from_connection(connection, timeout=timeout)
    try:
        await client.health()
    finally:
        await client.close()
