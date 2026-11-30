from custom_components.omniremote.const import STANDARD_KEYS
from custom_components.omniremote.entity_map import (
    build_device_specs,
    device_identifier,
    device_info,
    supported_keys,
)


def device(**overrides):
    value = {
        "id": "tv",
        "name": "Living Room TV",
        "driver": "xiaomi_tv",
        "online": True,
        "supported_keys": list(STANDARD_KEYS) + ["wakeup", "sleep"],
    }
    value.update(overrides)
    return value


def test_supported_keys_normalizes_aliases_and_deduplicates():
    keys = supported_keys(
        {"supported_keys": ["volup", "volume_up", "ok", "ENTER", "brand_extra", "Bad Key", 3]}
    )
    assert keys == ["volume_up", "ok", "brand_extra"]


def test_unknown_brand_extra_key_gets_a_name_without_translation():
    specs = build_device_specs(device(supported_keys=["up", "brand_extra"]))
    extra = next(spec for spec in specs if spec.key == "brand_extra")
    assert extra.translation_key is None
    assert extra.name == "Brand Extra"


def test_specs_create_one_primary_entity_and_buttons():
    specs = build_device_specs(device())
    by_platform = {}
    for spec in specs:
        by_platform.setdefault(spec.platform, []).append(spec)
    assert len(by_platform["remote"]) == 1
    assert len(by_platform["switch"]) == 1
    assert len(by_platform["binary_sensor"]) == 1
    button_keys = [spec.key for spec in by_platform["button"]]
    assert "power" not in button_keys
    assert "volume_up" in button_keys
    assert "wakeup" in button_keys
    assert len(button_keys) == len(STANDARD_KEYS) + 1  # sleep/wakeup minus power
    assert all(spec.device_id == "tv" for spec in specs)


def test_specs_are_empty_without_a_valid_device_id():
    assert build_device_specs({"supported_keys": ["up"]}) == []
    assert build_device_specs({"id": "", "supported_keys": ["up"]}) == []


def test_device_info_and_identifier():
    info = device_info("entry", device())
    assert info["name"] == "Living Room TV"
    assert info["manufacturer"] == "OmniRemote"
    assert info["model"] == "xiaomi_tv"
    assert info["identifiers"] == {device_identifier("entry", "tv")}
    assert device_identifier("entry", "tv") == ("omniremote", "entry:tv")
