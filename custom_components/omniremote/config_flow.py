"""Connection setup and options flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries

from .client import (
    OmniRemoteError,
    async_validate_connection,
    normalize_connection,
)
from .const import (
    CONF_CONNECTION_TYPE,
    CONF_SOCKET_PATH,
    CONF_URL,
    CONNECTION_HTTP,
    CONNECTION_TYPES,
    CONNECTION_UNIX,
    DEFAULT_SOCKET_PATH,
    DEFAULT_TITLE,
    DEFAULT_URL,
    DOMAIN,
)


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_CONNECTION_TYPE,
                default=defaults.get(CONF_CONNECTION_TYPE, CONNECTION_HTTP),
            ): vol.In(CONNECTION_TYPES),
            vol.Optional(
                CONF_SOCKET_PATH,
                default=defaults.get(CONF_SOCKET_PATH, DEFAULT_SOCKET_PATH),
            ): str,
            vol.Optional(
                CONF_URL,
                default=defaults.get(CONF_URL, DEFAULT_URL),
            ): str,
        }
    )


class OmniRemoteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                connection = normalize_connection(user_input)
            except ValueError:
                errors["base"] = "invalid_connection"
            else:
                await self.async_set_unique_id(connection.unique_id)
                self._abort_if_unique_id_configured()
                try:
                    await async_validate_connection(connection)
                except OmniRemoteError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=DEFAULT_TITLE, data=connection.entry_data()
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return OmniRemoteOptionsFlow(config_entry)


class OmniRemoteOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry=None) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        entry = getattr(self, "config_entry", None) or self._config_entry
        errors: dict[str, str] = {}
        defaults = dict(entry.data)
        defaults.update(entry.options)
        if user_input is not None:
            try:
                connection = normalize_connection(user_input)
            except ValueError:
                errors["base"] = "invalid_connection"
            else:
                try:
                    await async_validate_connection(connection)
                except OmniRemoteError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title="", data=connection.entry_data()
                    )
            defaults.update(user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(defaults),
            errors=errors,
        )
