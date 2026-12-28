"""Shared entity helpers for HP Printer."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, get_entry_value
from .coordinator import HPPrinterCoordinator


def get_identity(data: dict[str, Any] | None) -> dict[str, Any]:
    """Return normalized identity data."""

    if data is None:
        return {}
    return data.get("identity", {})


def get_status(data: dict[str, Any] | None) -> dict[str, Any]:
    """Return normalized status data."""

    if data is None:
        return {}
    return data.get("status", {})


def get_supplies(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return supply rows."""

    if data is None:
        return []
    return data.get("supplies", [])


def get_trays(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return tray rows."""

    if data is None:
        return []
    return data.get("trays", [])


def get_covers(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return cover rows."""

    if data is None:
        return []
    return data.get("covers", [])


def get_alerts(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return active alert rows."""

    if data is None:
        return []
    return data.get("alerts", [])


def get_supply(data: dict[str, Any] | None, index: str) -> dict[str, Any] | None:
    """Return one supply row by SNMP index."""

    return next((supply for supply in get_supplies(data) if supply.get("index") == index), None)


def get_tray(data: dict[str, Any] | None, index: str) -> dict[str, Any] | None:
    """Return one tray row by SNMP index."""

    return next((tray for tray in get_trays(data) if tray.get("index") == index), None)


def get_cover(data: dict[str, Any] | None, index: str) -> dict[str, Any] | None:
    """Return one cover row by SNMP index."""

    return next((cover for cover in get_covers(data) if cover.get("index") == index), None)


def get_alert(data: dict[str, Any] | None, signature: str) -> dict[str, Any] | None:
    """Return one alert row by stable signature."""

    return next((alert for alert in get_alerts(data) if alert.get("signature") == signature), None)


def get_common_status_attributes(data: dict[str, Any] | None) -> dict[str, Any]:
    """Return common coordinator status attributes."""

    status = get_status(data)
    return {
        "online": status.get("online"),
        "cached": status.get("cached"),
        "last_error": status.get("last_error"),
        "last_success": status.get("last_success"),
        "offline_since": status.get("offline_since"),
    }


class HPPrinterCoordinatorEntity(CoordinatorEntity[dict[str, Any]]):
    """Base HP printer entity."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HPPrinterCoordinator, key: str, name: str | None = None) -> None:
        """Initialize the entity."""

        super().__init__(coordinator)
        config_entry: ConfigEntry = coordinator.config_entry
        unique_prefix = config_entry.unique_id or config_entry.entry_id
        self._attr_unique_id = f"{unique_prefix}_{key}"
        self._attr_name = name

    @property
    def available(self) -> bool:
        """Return whether the entity has coordinator data."""

        return self.coordinator.data is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return printer device metadata."""

        config_entry: ConfigEntry = self.coordinator.config_entry
        identity = get_identity(self.coordinator.data)
        identifiers = {(DOMAIN, config_entry.unique_id or config_entry.entry_id)}
        device_info = DeviceInfo(
            identifiers=identifiers,
            manufacturer=identity.get("manufacturer") or MANUFACTURER,
            model=identity.get("model"),
            name=config_entry.title,
            serial_number=identity.get("serial_number"),
            sw_version=identity.get("firmware"),
            configuration_url=f"http://{get_entry_value(config_entry, 'host')}",
        )
        if mac_address := identity.get("mac_address"):
            device_info.connections = {(dr.CONNECTION_NETWORK_MAC, mac_address)}
        return device_info
