"""Config flow for HP Printer."""

from __future__ import annotations

from typing import Any, Mapping

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    CONF_SNMP_VERSION,
    CONF_UPDATE_INTERVAL,
    DEFAULT_COMMUNITY,
    DEFAULT_PORT,
    DEFAULT_SNMP_VERSION,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
    SUPPORTED_AUTH_PROTOCOLS,
    SUPPORTED_PRIV_PROTOCOLS,
    SUPPORTED_SNMP_VERSIONS,
    get_entry_value,
)
from .snmp_client import HPPrinterConnectionError, HPPrinterNotSupportedError, HPPrinterSNMPClient

_AUTH_OPTIONS = {"": "None", **{protocol: protocol for protocol in SUPPORTED_AUTH_PROTOCOLS}}
_PRIV_OPTIONS = {"": "None", **{protocol: protocol for protocol in SUPPORTED_PRIV_PROTOCOLS}}
_SNMP_VERSION_OPTIONS = {version: version for version in SUPPORTED_SNMP_VERSIONS}


class InvalidAuthError(Exception):
    """Raised when SNMP authentication settings are invalid."""


def _general_defaults(data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return defaults for the general connection step."""

    values = dict(data or {})
    return {
        CONF_HOST: values.get(CONF_HOST, ""),
        CONF_PORT: values.get(CONF_PORT, DEFAULT_PORT),
        CONF_SNMP_VERSION: values.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION),
        CONF_UPDATE_INTERVAL: values.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
    }


def _schema_defaults(data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return schema defaults with blank placeholders for optional auth fields."""

    values = dict(data or {})
    return {
        CONF_HOST: values.get(CONF_HOST, ""),
        CONF_PORT: values.get(CONF_PORT, DEFAULT_PORT),
        CONF_SNMP_VERSION: values.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION),
        CONF_COMMUNITY: values.get(CONF_COMMUNITY, DEFAULT_COMMUNITY),
        CONF_USERNAME: values.get(CONF_USERNAME, ""),
        CONF_AUTH_PROTOCOL: values.get(CONF_AUTH_PROTOCOL) or "",
        CONF_AUTH_KEY: values.get(CONF_AUTH_KEY, ""),
        CONF_PRIV_PROTOCOL: values.get(CONF_PRIV_PROTOCOL) or "",
        CONF_PRIV_KEY: values.get(CONF_PRIV_KEY, ""),
        CONF_UPDATE_INTERVAL: values.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
    }


def _build_general_schema(data: Mapping[str, Any] | None = None) -> vol.Schema:
    """Build the general config and options schema."""

    defaults = _general_defaults(data)
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults[CONF_HOST]): str,
            vol.Required(CONF_PORT, default=defaults[CONF_PORT]): vol.All(
                vol.Coerce(int),
                vol.Range(min=1, max=65535),
            ),
            vol.Required(CONF_SNMP_VERSION, default=defaults[CONF_SNMP_VERSION]): vol.In(_SNMP_VERSION_OPTIONS),
            vol.Required(CONF_UPDATE_INTERVAL, default=defaults[CONF_UPDATE_INTERVAL]): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL),
            ),
        }
    )


def _build_auth_schema(snmp_version: str, data: Mapping[str, Any] | None = None) -> vol.Schema:
    """Build the auth schema for the selected SNMP version."""

    defaults = _schema_defaults(data)
    if snmp_version == "3":
        return vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=defaults[CONF_USERNAME]): str,
                vol.Optional(CONF_AUTH_PROTOCOL, default=defaults[CONF_AUTH_PROTOCOL]): vol.In(_AUTH_OPTIONS),
                vol.Optional(CONF_AUTH_KEY, default=defaults[CONF_AUTH_KEY]): str,
                vol.Optional(CONF_PRIV_PROTOCOL, default=defaults[CONF_PRIV_PROTOCOL]): vol.In(_PRIV_OPTIONS),
                vol.Optional(CONF_PRIV_KEY, default=defaults[CONF_PRIV_KEY]): str,
            }
        )

    return vol.Schema(
        {
            vol.Optional(CONF_COMMUNITY, default=defaults[CONF_COMMUNITY]): str,
        }
    )


def _clean_input(data: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize config-flow values."""

    cleaned = dict(data)
    for key in (CONF_HOST, CONF_COMMUNITY, CONF_USERNAME, CONF_AUTH_PROTOCOL, CONF_AUTH_KEY, CONF_PRIV_PROTOCOL, CONF_PRIV_KEY):
        value = cleaned.get(key)
        if isinstance(value, str):
            value = value.strip()
        cleaned[key] = value or None

    cleaned[CONF_SNMP_VERSION] = cleaned.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION)
    cleaned[CONF_PORT] = int(cleaned.get(CONF_PORT, DEFAULT_PORT))
    cleaned[CONF_UPDATE_INTERVAL] = int(cleaned.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))

    if cleaned[CONF_SNMP_VERSION] != "3":
        cleaned[CONF_USERNAME] = None
        cleaned[CONF_AUTH_PROTOCOL] = None
        cleaned[CONF_AUTH_KEY] = None
        cleaned[CONF_PRIV_PROTOCOL] = None
        cleaned[CONF_PRIV_KEY] = None
        cleaned[CONF_COMMUNITY] = cleaned.get(CONF_COMMUNITY) or DEFAULT_COMMUNITY
    else:
        cleaned[CONF_COMMUNITY] = None

    return cleaned


async def _validate_input(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the supplied config-flow data."""

    cleaned = _clean_input(data)
    if cleaned[CONF_SNMP_VERSION] == "3":
        if not cleaned.get(CONF_USERNAME):
            raise InvalidAuthError

        auth_protocol = cleaned.get(CONF_AUTH_PROTOCOL)
        auth_key = cleaned.get(CONF_AUTH_KEY)
        priv_protocol = cleaned.get(CONF_PRIV_PROTOCOL)
        priv_key = cleaned.get(CONF_PRIV_KEY)

        if bool(auth_protocol) != bool(auth_key):
            raise InvalidAuthError
        if (priv_protocol or priv_key) and not (auth_protocol and auth_key):
            raise InvalidAuthError
        if bool(priv_protocol) != bool(priv_key):
            raise InvalidAuthError

    client = HPPrinterSNMPClient(
        host=cleaned[CONF_HOST],
        port=cleaned[CONF_PORT],
        snmp_version=cleaned[CONF_SNMP_VERSION],
        community=cleaned.get(CONF_COMMUNITY),
        username=cleaned.get(CONF_USERNAME),
        auth_protocol=cleaned.get(CONF_AUTH_PROTOCOL),
        auth_key=cleaned.get(CONF_AUTH_KEY),
        priv_protocol=cleaned.get(CONF_PRIV_PROTOCOL),
        priv_key=cleaned.get(CONF_PRIV_KEY),
    )
    probe = await client.async_probe()
    return {
        "cleaned": cleaned,
        "title": probe["title"],
        "unique_id": probe["unique_id"],
    }


class HPPrinterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for HP Printer."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""

        self._general_input: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle the initial config step."""

        if user_input is not None:
            self._general_input = dict(user_input)
            return await self.async_step_auth()

        return self.async_show_form(
            step_id="user",
            data_schema=_build_general_schema(user_input),
            last_step=False,
        )

    async def async_step_auth(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle the authentication step."""

        errors: dict[str, str] = {}
        snmp_version = self._general_input.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION)
        if user_input is not None:
            combined_input = {**self._general_input, **user_input}
            try:
                validated = await _validate_input(combined_input)
            except HPPrinterConnectionError:
                errors["base"] = "cannot_connect"
            except HPPrinterNotSupportedError:
                errors["base"] = "not_hp_printer"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            else:
                await self.async_set_unique_id(validated["unique_id"])
                self._abort_if_unique_id_configured(updates={CONF_HOST: validated["cleaned"][CONF_HOST]})
                return self.async_create_entry(
                    title=validated["title"],
                    data=validated["cleaned"],
                )

        return self.async_show_form(
            step_id="auth",
            data_schema=_build_auth_schema(snmp_version, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Return the options flow handler."""

        return HPPrinterOptionsFlow()


class HPPrinterOptionsFlow(config_entries.OptionsFlowWithReload):
    """Handle HP Printer options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage the options step."""

        current_values = {
            CONF_HOST: get_entry_value(self.config_entry, CONF_HOST),
            CONF_PORT: get_entry_value(self.config_entry, CONF_PORT, DEFAULT_PORT),
            CONF_SNMP_VERSION: get_entry_value(self.config_entry, CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION),
            CONF_UPDATE_INTERVAL: get_entry_value(self.config_entry, CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        }

        if user_input is not None:
            self._general_input = dict(user_input)
            return await self.async_step_auth()

        self._general_input = dict(current_values)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_general_schema(current_values),
            last_step=False,
        )

    async def async_step_auth(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage the authentication options step."""

        errors: dict[str, str] = {}
        current_values = {
            CONF_COMMUNITY: get_entry_value(self.config_entry, CONF_COMMUNITY, DEFAULT_COMMUNITY),
            CONF_USERNAME: get_entry_value(self.config_entry, CONF_USERNAME, ""),
            CONF_AUTH_PROTOCOL: get_entry_value(self.config_entry, CONF_AUTH_PROTOCOL, ""),
            CONF_AUTH_KEY: get_entry_value(self.config_entry, CONF_AUTH_KEY, ""),
            CONF_PRIV_PROTOCOL: get_entry_value(self.config_entry, CONF_PRIV_PROTOCOL, ""),
            CONF_PRIV_KEY: get_entry_value(self.config_entry, CONF_PRIV_KEY, ""),
        }
        auth_values = user_input or current_values
        snmp_version = self._general_input.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION)

        if user_input is not None:
            combined_input = {**self._general_input, **user_input}
            try:
                validated = await _validate_input(combined_input)
            except HPPrinterConnectionError:
                errors["base"] = "cannot_connect"
            except HPPrinterNotSupportedError:
                errors["base"] = "not_hp_printer"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            else:
                return self.async_create_entry(title="", data=validated["cleaned"])

        return self.async_show_form(
            step_id="auth",
            data_schema=_build_auth_schema(snmp_version, auth_values),
            errors=errors,
        )
