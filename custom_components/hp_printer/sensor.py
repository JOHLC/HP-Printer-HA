"""Sensor platform for HP Printer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from .const import DOMAIN
from .entity import (
    HPPrinterCoordinatorEntity,
    get_alerts,
    get_common_status_attributes,
    get_covers,
    get_identity,
    get_status,
    get_supply,
    get_supplies,
    get_tray,
    get_trays,
)

StateValue = str | int | float | None


def _supply_icon(supply: dict[str, Any] | None) -> str:
    """Return the icon for a supply sensor."""

    if supply is None:
        return "mdi:chart-donut"

    description = (supply.get("description") or "").casefold()
    supply_type = supply.get("supply_type")
    if supply_type in {"ink", "ink_cartridge"} or "ink" in description:
        return "mdi:water"
    return "mdi:chart-donut"


def _status_attributes(data: dict[str, Any]) -> Mapping[str, Any]:
    """Return status sensor attributes."""

    identity = get_identity(data)
    status = get_status(data)
    active_alerts = [
        alert.get("label") or alert.get("description")
        for alert in get_alerts(data)
        if alert.get("label") or alert.get("description")
    ]
    open_covers = [
        cover.get("description")
        for cover in get_covers(data)
        if cover.get("is_open") and cover.get("description")
    ]
    return {
        **get_common_status_attributes(data),
        "error_state_hex": status.get("error_state_hex"),
        "error_flags": status.get("error_flags"),
        "active_alerts": active_alerts,
        "open_covers": open_covers,
        "ip_address": identity.get("ip_address"),
        "model": identity.get("model"),
        "serial_number": identity.get("serial_number"),
        "firmware": identity.get("firmware"),
    }


@dataclass(frozen=True, kw_only=True)
class HPPrinterSensorDescription(SensorEntityDescription):
    """HP printer sensor description."""

    value_fn: Callable[[dict[str, Any]], StateValue]
    exists_fn: Callable[[dict[str, Any]], bool]
    attributes_fn: Callable[[dict[str, Any]], Mapping[str, Any]] = lambda _data: {}


SENSORS: tuple[HPPrinterSensorDescription, ...] = (
    HPPrinterSensorDescription(
        key="status",
        name="Status",
        icon="mdi:printer",
        device_class=SensorDeviceClass.ENUM,
        options=["offline", "other", "unknown", "idle", "printing", "warmup"],
        value_fn=lambda data: "offline" if not get_status(data).get("online", True) else get_status(data).get("state"),
        exists_fn=lambda data: bool(get_status(data).get("state")),
        attributes_fn=_status_attributes,
    ),
    HPPrinterSensorDescription(
        key="page_count",
        name="Page Count",
        icon="mdi:counter",
        native_unit_of_measurement="pages",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: get_status(data).get("page_count"),
        exists_fn=lambda data: get_status(data).get("page_count") is not None,
        attributes_fn=get_common_status_attributes,
    ),
    HPPrinterSensorDescription(
        key="uptime",
        name="Uptime",
        icon="mdi:timer-outline",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: get_status(data).get("uptime_seconds"),
        exists_fn=lambda data: get_status(data).get("uptime_seconds") is not None,
        attributes_fn=get_common_status_attributes,
    ),
    HPPrinterSensorDescription(
        key="ip_address",
        name="IP Address",
        icon="mdi:ip-network-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: get_identity(data).get("ip_address"),
        exists_fn=lambda data: bool(get_identity(data).get("ip_address")),
    ),
    HPPrinterSensorDescription(
        key="model",
        name="Model",
        icon="mdi:printer-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: get_identity(data).get("model"),
        exists_fn=lambda data: bool(get_identity(data).get("model")),
    ),
    HPPrinterSensorDescription(
        key="serial_number",
        name="Serial Number",
        icon="mdi:identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: get_identity(data).get("serial_number"),
        exists_fn=lambda data: bool(get_identity(data).get("serial_number")),
    ),
    HPPrinterSensorDescription(
        key="firmware",
        name="Firmware",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: get_identity(data).get("firmware"),
        exists_fn=lambda data: bool(get_identity(data).get("firmware")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HP printer sensors from a config entry."""

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    data = coordinator.data or {}
    entities: list[SensorEntity] = [
        HPPrinterSensor(coordinator, description)
        for description in SENSORS
        if description.exists_fn(data)
    ]

    for supply in get_supplies(data):
        if supply.get("percentage") is None:
            continue
        entities.append(
            HPPrinterSupplySensor(
                coordinator,
                supply["index"],
                supply["description"],
                supply.get("raw_description") or supply["description"],
            )
        )

    for tray in get_trays(data):
        if tray.get("percentage") is None:
            continue
        entities.append(HPPrinterTraySensor(coordinator, tray["index"], tray["description"]))

    async_add_entities(entities)


class HPPrinterSensor(HPPrinterCoordinatorEntity, SensorEntity):
    """Fixed HP printer sensor entity."""

    entity_description: HPPrinterSensorDescription

    def __init__(self, coordinator: Any, description: HPPrinterSensorDescription) -> None:
        """Initialize the fixed sensor."""

        super().__init__(coordinator, description.key, description.name)
        self.entity_description = description
        if description.entity_category is not None:
            self._attr_entity_category = description.entity_category
        self._attr_entity_registry_enabled_default = description.entity_registry_enabled_default

    @property
    def available(self) -> bool:
        """Return whether the source data exists."""

        return super().available and self.entity_description.exists_fn(self.coordinator.data)

    @property
    def native_value(self) -> StateValue:
        """Return the sensor value."""

        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return extra attributes."""

        attributes = dict(self.entity_description.attributes_fn(self.coordinator.data))
        return attributes or None


class HPPrinterSupplySensor(HPPrinterCoordinatorEntity, SensorEntity):
    """Dynamic supply percentage sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: Any, index: str, description: str, raw_description: str) -> None:
        """Initialize the supply sensor."""

        super().__init__(coordinator, f"supply_{index}_{slugify(raw_description)}", description)
        self._index = index

    @property
    def available(self) -> bool:
        """Return whether the supply row exists."""

        return super().available and get_supply(self.coordinator.data, self._index) is not None

    @property
    def native_value(self) -> int | None:
        """Return the supply percentage."""

        supply = get_supply(self.coordinator.data, self._index)
        return None if supply is None else supply.get("percentage")

    @property
    def icon(self) -> str:
        """Return the supply icon."""

        return _supply_icon(get_supply(self.coordinator.data, self._index))

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return supply diagnostics."""

        supply = get_supply(self.coordinator.data, self._index)
        if supply is None:
            return None
        return {
            "index": supply.get("index"),
            "raw_description": supply.get("raw_description"),
            "colorant": supply.get("colorant"),
            "colorant_index": supply.get("colorant_index"),
            "supply_type": supply.get("supply_type"),
            "supply_class": supply.get("supply_class"),
            "level": supply.get("level"),
            "max_capacity": supply.get("max_capacity"),
            "unit_code": supply.get("unit_code"),
            **get_common_status_attributes(self.coordinator.data),
        }


class HPPrinterTraySensor(HPPrinterCoordinatorEntity, SensorEntity):
    """Dynamic tray level sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:tray-full"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: Any, index: str, description: str) -> None:
        """Initialize the tray sensor."""

        super().__init__(coordinator, f"tray_{index}_{slugify(description)}", f"{description} Level")
        self._index = index

    @property
    def available(self) -> bool:
        """Return whether the tray row exists."""

        return super().available and get_tray(self.coordinator.data, self._index) is not None

    @property
    def native_value(self) -> int | None:
        """Return the tray fill percentage."""

        tray = get_tray(self.coordinator.data, self._index)
        return None if tray is None else tray.get("percentage")

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return tray diagnostics."""

        tray = get_tray(self.coordinator.data, self._index)
        if tray is None:
            return None
        return {
            "index": tray.get("index"),
            "current_level": tray.get("current_level"),
            "max_capacity": tray.get("max_capacity"),
            "status_code": tray.get("status_code"),
            **get_common_status_attributes(self.coordinator.data),
        }
