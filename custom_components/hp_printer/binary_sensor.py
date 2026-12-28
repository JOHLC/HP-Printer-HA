"""Binary sensor platform for HP Printer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from .const import DOMAIN
from .entity import (
    HPPrinterCoordinatorEntity,
    get_alert,
    get_alerts,
    get_common_status_attributes,
    get_cover,
    get_covers,
    get_status,
)


def _error_bitmap_exists(min_bytes: int = 1) -> Callable[[dict[str, Any]], bool]:
    """Return a function checking whether an error bitmap exists."""

    def exists(data: dict[str, Any]) -> bool:
        status = get_status(data)
        raw = status.get("error_state_raw") or []
        return len(raw) >= min_bytes

    return exists


def _flag_is_on(flag: str) -> Callable[[dict[str, Any]], bool]:
    """Return a function checking whether an error-state flag is active."""

    return lambda data: flag in (get_status(data).get("error_flags") or [])


def _flag_attributes(data: dict[str, Any]) -> Mapping[str, Any]:
    """Return shared error bitmap attributes."""

    status = get_status(data)
    return {
        "error_state_hex": status.get("error_state_hex"),
        "active_flags": status.get("error_flags"),
        **get_common_status_attributes(data),
    }


@dataclass(frozen=True, kw_only=True)
class HPPrinterBinarySensorDescription(BinarySensorEntityDescription):
    """HP printer binary sensor description."""

    is_on_fn: Callable[[dict[str, Any]], bool]
    exists_fn: Callable[[dict[str, Any]], bool]
    attributes_fn: Callable[[dict[str, Any]], Mapping[str, Any]] = lambda _data: {}


BINARY_SENSORS: tuple[HPPrinterBinarySensorDescription, ...] = (
    HPPrinterBinarySensorDescription(
        key="online",
        name="Online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        is_on_fn=lambda data: bool(get_status(data).get("online", False)),
        exists_fn=lambda data: bool(get_status(data)),
        attributes_fn=get_common_status_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="low_paper",
        name="Low Paper",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("low_paper"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="no_paper",
        name="No Paper",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("no_paper"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="low_toner",
        name="Low Toner",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("low_toner"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="no_toner",
        name="No Toner",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("no_toner"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="door_open",
        name="Door Open",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("door_open"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="jammed",
        name="Jammed",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("jammed"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="offline_flag",
        name="Offline Flag",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        is_on_fn=_flag_is_on("offline"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="service_requested",
        name="Service Requested",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("service_requested"),
        exists_fn=_error_bitmap_exists(1),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="input_tray_missing",
        name="Input Tray Missing",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("input_tray_missing"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="output_tray_missing",
        name="Output Tray Missing",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("output_tray_missing"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="marker_supply_missing",
        name="Marker Supply Missing",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("marker_supply_missing"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="output_near_full",
        name="Output Near Full",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("output_near_full"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="output_full",
        name="Output Full",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("output_full"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="input_tray_empty",
        name="Input Tray Empty",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("input_tray_empty"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
    HPPrinterBinarySensorDescription(
        key="overdue_prevent_maint",
        name="Overdue Preventative Maintenance",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=_flag_is_on("overdue_prevent_maint"),
        exists_fn=_error_bitmap_exists(2),
        attributes_fn=_flag_attributes,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HP printer binary sensors from a config entry."""

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    data = coordinator.data or {}
    entities = [
        HPPrinterBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
        if description.exists_fn(data)
    ]

    known_cover_indexes: set[str] = set()
    known_alert_signatures: set[str] = set()

    def _build_cover_entities() -> list[BinarySensorEntity]:
        new_entities: list[BinarySensorEntity] = []
        for cover in get_covers(coordinator.data):
            index = cover.get("index")
            description = cover.get("description")
            if not index or not description or index in known_cover_indexes:
                continue
            known_cover_indexes.add(index)
            new_entities.append(HPPrinterCoverBinarySensor(coordinator, index, description))
        return new_entities

    def _build_alert_entities() -> list[BinarySensorEntity]:
        new_entities: list[BinarySensorEntity] = []
        for alert in get_alerts(coordinator.data):
            signature = alert.get("signature")
            label = alert.get("label") or alert.get("description")
            if not signature or not label or signature in known_alert_signatures:
                continue
            known_alert_signatures.add(signature)
            new_entities.append(HPPrinterAlertBinarySensor(coordinator, signature, label))
        return new_entities

    entities.extend(_build_cover_entities())
    entities.extend(_build_alert_entities())
    async_add_entities(entities)

    @callback
    def _async_add_dynamic_entities() -> None:
        new_entities = _build_cover_entities() + _build_alert_entities()
        if new_entities:
            async_add_entities(new_entities)

    config_entry.async_on_unload(coordinator.async_add_listener(_async_add_dynamic_entities))


class HPPrinterBinarySensor(HPPrinterCoordinatorEntity, BinarySensorEntity):
    """HP printer binary sensor."""

    entity_description: HPPrinterBinarySensorDescription

    def __init__(self, coordinator: Any, description: HPPrinterBinarySensorDescription) -> None:
        """Initialize the binary sensor."""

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
    def is_on(self) -> bool:
        """Return whether the binary sensor is active."""

        return self.entity_description.is_on_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return extra attributes."""

        attributes = dict(self.entity_description.attributes_fn(self.coordinator.data))
        return attributes or None


class HPPrinterCoverBinarySensor(HPPrinterCoordinatorEntity, BinarySensorEntity):
    """Dynamic binary sensor for a printer cover or interlock."""

    _attr_device_class = BinarySensorDeviceClass.DOOR
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: Any, index: str, description: str) -> None:
        """Initialize the cover binary sensor."""

        super().__init__(coordinator, f"cover_{index}", description)
        self._index = index

    @property
    def available(self) -> bool:
        """Return whether the cover row exists."""

        return super().available and get_cover(self.coordinator.data, self._index) is not None

    @property
    def is_on(self) -> bool:
        """Return whether the cover is open."""

        cover = get_cover(self.coordinator.data, self._index)
        return bool(cover and cover.get("is_open"))

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return cover diagnostics."""

        cover = get_cover(self.coordinator.data, self._index)
        if cover is None:
            return None
        return {
            "index": cover.get("index"),
            "status": cover.get("status"),
            "status_code": cover.get("status_code"),
            **get_common_status_attributes(self.coordinator.data),
        }


class HPPrinterAlertBinarySensor(HPPrinterCoordinatorEntity, BinarySensorEntity):
    """Dynamic binary sensor for an active printer alert."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: Any, signature: str, label: str) -> None:
        """Initialize the alert binary sensor."""

        super().__init__(coordinator, f"alert_{slugify(signature)}", label)
        self._signature = signature

    @property
    def available(self) -> bool:
        """Return whether the alert has ever been observed."""

        return super().available

    @property
    def is_on(self) -> bool:
        """Return whether the alert is currently active."""

        return get_alert(self.coordinator.data, self._signature) is not None

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return alert diagnostics."""

        alert = get_alert(self.coordinator.data, self._signature)
        attributes = {
            **get_common_status_attributes(self.coordinator.data),
        }
        if alert is None:
            return attributes
        attributes.update(
            {
                "severity": alert.get("severity"),
                "severity_code": alert.get("severity_code"),
                "training_level": alert.get("training_level"),
                "training_level_code": alert.get("training_level_code"),
                "group": alert.get("group"),
                "group_code": alert.get("group_code"),
                "group_index": alert.get("group_index"),
                "location": alert.get("location"),
                "code": alert.get("code"),
                "description": alert.get("description"),
                "time_ticks": alert.get("time_ticks"),
            }
        )
        return attributes
