"""Minimal Home Assistant module stubs for offline integration tests."""

from __future__ import annotations

import sys
import types


def _module(name: str, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    module.__path__ = []
    sys.modules[name] = module
    return module


def install_homeassistant_stubs() -> None:
    if "homeassistant" in sys.modules and getattr(
        sys.modules["homeassistant"], "_omniremote_stub", False
    ):
        return

    class Platform:
        REMOTE = "remote"
        SWITCH = "switch"
        BINARY_SENSOR = "binary_sensor"
        BUTTON = "button"

    class HomeAssistantError(Exception):
        pass

    class ConfigEntryNotReady(HomeAssistantError):
        pass

    class AbortFlow(Exception):
        def __init__(self, reason: str) -> None:
            super().__init__(reason)
            self.reason = reason

    class FlowResult(dict):
        pass

    class ConfigEntry:
        def __init__(self, entry_id="entry", data=None, options=None):
            self.entry_id = entry_id
            self.data = data or {}
            self.options = options or {}
            self.runtime_data = None

    class ConfigFlow:
        domain = None

        def __init_subclass__(cls, domain=None, **kwargs):
            super().__init_subclass__(**kwargs)
            if domain is not None:
                cls.domain = domain

        def __init__(self) -> None:
            self.hass = None
            self.unique_id = None

        async def async_set_unique_id(self, value):
            self.unique_id = value

        def _abort_if_unique_id_configured(self):
            if self.hass is not None and self.unique_id in self.hass.config_entries.unique_ids:
                raise AbortFlow("already_configured")

        def async_create_entry(self, *, title, data):
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(self, *, step_id, data_schema=None, errors=None):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
            }

        def async_show_menu(self, *, step_id, menu_options, description_placeholders=None):
            return {"type": "menu", "step_id": step_id, "menu_options": menu_options}

    class OptionsFlow:
        def __init__(self) -> None:
            self.config_entry = None

        def async_create_entry(self, *, title="", data):
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(self, *, step_id, data_schema=None, errors=None):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
            }

    class Entity:
        _attr_has_entity_name = False

        def __init__(self, *args, **kwargs) -> None:
            pass

        @property
        def available(self):
            return True

        @property
        def unique_id(self):
            return getattr(self, "_attr_unique_id", None)

        @property
        def translation_key(self):
            return getattr(self, "_attr_translation_key", None)

        @property
        def icon(self):
            return getattr(self, "_attr_icon", None)

        @property
        def device_info(self):
            return getattr(self, "_attr_device_info", None)

        async def async_write_ha_state(self):
            return None

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, logger, *, config_entry=None, name=None,
                     update_interval=None):
            self.hass = hass
            self.logger = logger
            self.config_entry = config_entry
            self.entry = config_entry
            self.name = name
            self.update_interval = update_interval
            self.data = None
            self.last_update_success = True
            self._listeners = []

        async def _async_update_data(self):
            raise NotImplementedError

        async def async_config_entry_first_refresh(self):
            try:
                self.data = await self._async_update_data()
            except ConfigEntryNotReady:
                raise
            except Exception as error:
                raise ConfigEntryNotReady(str(error)) from error
            self.last_update_success = True
            return self.data

        async def async_refresh(self):
            try:
                self.data = await self._async_update_data()
                self.last_update_success = True
            except Exception:
                self.last_update_success = False
                raise
            self.async_update_listeners()
            return self.data

        def async_set_updated_data(self, data):
            self.data = data
            self.last_update_success = True
            self.async_update_listeners()

        def async_add_listener(self, update_callback, context=None):
            self._listeners.append(update_callback)
            return lambda: None

        def async_update_listeners(self):
            for listener in list(self._listeners):
                listener()

    class CoordinatorEntity(Entity):
        def __init__(self, coordinator):
            super().__init__()
            self.coordinator = coordinator

        @property
        def available(self):
            return bool(self.coordinator.last_update_success)

        def async_write_ha_state(self):
            return None

        def _handle_coordinator_update(self):
            return None

    class RemoteEntity(Entity):
        is_on = None

        async def async_send_command(self, command, **kwargs):
            return None

        async def async_turn_on(self, **kwargs):
            return None

        async def async_turn_off(self, **kwargs):
            return None

    class SwitchEntity(Entity):
        is_on = None

        async def async_turn_on(self, **kwargs):
            return None

        async def async_turn_off(self, **kwargs):
            return None

    class BinarySensorEntity(Entity):
        is_on = None

    class BinarySensorDeviceClass:
        CONNECTIVITY = "connectivity"

    class ButtonEntity(Entity):
        async def async_press(self):
            return None

    def callback(function):
        return function

    def async_get_clientsession(hass):
        return hass.session

    def async_forward_entry_setups(entry, platforms):
        return None

    def async_unload_platforms(entry, platforms):
        return True

    homeassistant = _module("homeassistant")
    homeassistant._omniremote_stub = True
    _module("homeassistant.const", Platform=Platform)
    _module(
        "homeassistant.exceptions",
        HomeAssistantError=HomeAssistantError,
        ConfigEntryNotReady=ConfigEntryNotReady,
    )
    _module(
        "homeassistant.config_entries",
        ConfigFlow=ConfigFlow,
        OptionsFlow=OptionsFlow,
        ConfigEntry=ConfigEntry,
        AbortFlow=AbortFlow,
    )
    _module(
        "homeassistant.data_entry_flow",
        FlowResult=FlowResult,
        AbortFlow=AbortFlow,
    )
    _module("homeassistant.core", HomeAssistant=object, callback=callback)
    _module("homeassistant.helpers")
    _module("homeassistant.helpers.aiohttp_client",
            async_get_clientsession=async_get_clientsession)
    _module("homeassistant.helpers.device_registry", DeviceInfo=dict)
    _module("homeassistant.helpers.entity", Entity=Entity)
    _module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    _module(
        "homeassistant.helpers.update_coordinator",
        DataUpdateCoordinator=DataUpdateCoordinator,
        CoordinatorEntity=CoordinatorEntity,
        UpdateFailed=UpdateFailed,
    )
    _module("homeassistant.components")
    _module("homeassistant.components.remote", RemoteEntity=RemoteEntity)
    _module("homeassistant.components.switch", SwitchEntity=SwitchEntity)
    _module(
        "homeassistant.components.binary_sensor",
        BinarySensorEntity=BinarySensorEntity,
        BinarySensorDeviceClass=BinarySensorDeviceClass,
    )
    _module("homeassistant.components.button", ButtonEntity=ButtonEntity)


install_homeassistant_stubs()
