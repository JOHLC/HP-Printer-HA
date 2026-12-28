"""Coordinator for HP Printer."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AUTH_KEY,
    CONF_AUTH_PROTOCOL,
    CONF_COMMUNITY,
    CONF_PRIV_KEY,
    CONF_PRIV_PROTOCOL,
    CONF_SNMP_VERSION,
    CONF_UPDATE_INTERVAL,
    DEFAULT_PORT,
    DOMAIN,
    STORAGE_VERSION,
    get_entry_value,
)
from .snmp_client import HPPrinterConnectionError, HPPrinterNotSupportedError, HPPrinterSNMPClient

_LOGGER = logging.getLogger(__name__)


class HPPrinterCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate HP printer polling."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the coordinator."""

        super().__init__(
            hass,
            logger=_LOGGER,
            name=f"{DOMAIN}_{config_entry.title}",
            update_interval=timedelta(
                seconds=get_entry_value(config_entry, CONF_UPDATE_INTERVAL, 60)
            ),
            always_update=False,
        )
        self.config_entry = config_entry
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.{config_entry.entry_id}",
        )
        self._cached_data: dict[str, Any] | None = None
        self._client = HPPrinterSNMPClient(
            host=get_entry_value(config_entry, "host"),
            port=get_entry_value(config_entry, "port", DEFAULT_PORT),
            snmp_version=get_entry_value(config_entry, CONF_SNMP_VERSION),
            community=get_entry_value(config_entry, CONF_COMMUNITY),
            username=get_entry_value(config_entry, "username"),
            auth_protocol=get_entry_value(config_entry, CONF_AUTH_PROTOCOL),
            auth_key=get_entry_value(config_entry, CONF_AUTH_KEY),
            priv_protocol=get_entry_value(config_entry, CONF_PRIV_PROTOCOL),
            priv_key=get_entry_value(config_entry, CONF_PRIV_KEY),
        )

    async def async_load_cache(self) -> None:
        """Load any previously cached printer data."""

        if self._cached_data is None:
            self._cached_data = await self._store.async_load()

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch fresh printer data or fall back to cache."""

        await self.async_load_cache()

        try:
            data = await self._client.async_fetch_data()
        except HPPrinterConnectionError as err:
            if self._cached_data is None:
                raise UpdateFailed(f"Unable to reach printer: {err}") from err

            cached = deepcopy(self._cached_data)
            status = cached.setdefault("status", {})
            status["online"] = False
            status["cached"] = True
            status["last_error"] = str(err)
            status["offline_since"] = status.get("offline_since") or dt_util.utcnow().isoformat()
            return cached
        except HPPrinterNotSupportedError as err:
            raise UpdateFailed(str(err)) from err

        status = data.setdefault("status", {})
        status["online"] = True
        status["cached"] = False
        status["last_error"] = None
        status["offline_since"] = None
        status["last_success"] = dt_util.utcnow().isoformat()

        self._cached_data = data
        await self._store.async_save(data)
        return data
