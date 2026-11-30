"""Pure entity-description builder, testable without Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .const import DOMAIN, KEY_LABELS, normalize_key


@dataclass(frozen=True)
class EntitySpec:
    platform: str
    suffix: str
    translation_key: str | None
    device_id: str = ""
    key: str | None = None
    icon: str | None = None
    name: str | None = None


def supported_keys(device: Mapping[str, Any]) -> list[str]:
    raw = device.get("supported_keys")
    if not isinstance(raw, list):
        return []
    result: list[str] = []
    for value in raw:
        key = normalize_key(value)
        if key is not None and key not in result:
            result.append(key)
    return result


def build_device_specs(device: Mapping[str, Any]) -> list[EntitySpec]:
    device_id = device.get("id")
    if not isinstance(device_id, str) or not device_id:
        return []
    keys = supported_keys(device)
    specs = [
        EntitySpec("remote", "remote", "remote", device_id),
        EntitySpec("switch", "power", "power", device_id, key="power", icon="mdi:power"),
        EntitySpec(
            "binary_sensor",
            "connectivity",
            "connectivity",
            device_id,
            icon="mdi:lan-connect",
        ),
    ]
    for key in keys:
        if key == "power":
            continue
        specs.append(
            EntitySpec(
                "button",
                f"button_{key}",
                key if key in KEY_LABELS else None,
                device_id,
                key=key,
                icon="mdi:remote",
                name=None if key in KEY_LABELS else button_label(key),
            )
        )
    return specs


def device_identifier(entry_id: str, device_id: str) -> tuple[str, str]:
    return (DOMAIN, f"{entry_id}:{device_id}")


def device_info(entry_id: str, device: Mapping[str, Any]) -> dict[str, Any]:
    device_id = str(device.get("id") or "")
    return {
        "identifiers": {device_identifier(entry_id, device_id)},
        "name": str(device.get("name") or device_id),
        "manufacturer": "OmniRemote",
        "model": str(device.get("driver") or "device"),
    }


def button_label(key: str) -> str:
    return KEY_LABELS.get(key, key.replace("_", " ").title())
