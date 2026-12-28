"""Constants for the HP Printer integration."""

from __future__ import annotations

from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_USERNAME, Platform

DOMAIN: Final = "hp_printer"
MANUFACTURER: Final = "HP"
PLATFORMS: Final = (Platform.SENSOR, Platform.BINARY_SENSOR)

CONF_AUTH_KEY: Final = "auth_key"
CONF_AUTH_PROTOCOL: Final = "auth_protocol"
CONF_COMMUNITY: Final = "community"
CONF_PRIV_KEY: Final = "priv_key"
CONF_PRIV_PROTOCOL: Final = "priv_protocol"
CONF_SNMP_VERSION: Final = "snmp_version"
CONF_UPDATE_INTERVAL: Final = "update_interval"

DEFAULT_COMMUNITY: Final = "public"
DEFAULT_PORT: Final = 161
DEFAULT_RETRIES: Final = 1
DEFAULT_SNMP_VERSION: Final = "2c"
DEFAULT_TIMEOUT: Final = 3.0
DEFAULT_UPDATE_INTERVAL: Final = 60
MAX_UPDATE_INTERVAL: Final = 3600
MIN_UPDATE_INTERVAL: Final = 15

SUPPORTED_AUTH_PROTOCOLS: Final = ("MD5", "SHA")
SUPPORTED_PRIV_PROTOCOLS: Final = ("DES", "AES")
SUPPORTED_SNMP_VERSIONS: Final = ("1", "2c", "3")

STORAGE_VERSION: Final = 1
TO_REDACT: Final = [
    CONF_AUTH_KEY,
    CONF_COMMUNITY,
    CONF_HOST,
    CONF_PORT,
    CONF_PRIV_KEY,
    CONF_USERNAME,
]

OID_SYSTEM_DESCRIPTION: Final = "1.3.6.1.2.1.1.1.0"
OID_SYSTEM_OBJECT_ID: Final = "1.3.6.1.2.1.1.2.0"
OID_SYSTEM_UPTIME: Final = "1.3.6.1.2.1.1.3.0"
OID_SYSTEM_NAME: Final = "1.3.6.1.2.1.1.5.0"
OID_SYSTEM_LOCATION: Final = "1.3.6.1.2.1.1.6.0"

OID_INTERFACE_DESCRIPTION: Final = "1.3.6.1.2.1.2.2.1.2"
OID_INTERFACE_TYPE: Final = "1.3.6.1.2.1.2.2.1.3"
OID_INTERFACE_PHYS_ADDRESS: Final = "1.3.6.1.2.1.2.2.1.6"
OID_INTERFACE_OPER_STATUS: Final = "1.3.6.1.2.1.2.2.1.8"

OID_DEVICE_DESCRIPTION: Final = "1.3.6.1.2.1.25.3.2.1.3.1"
OID_PRINTER_STATUS: Final = "1.3.6.1.2.1.25.3.5.1.1.1"
OID_PRINTER_ERROR_STATE: Final = "1.3.6.1.2.1.25.3.5.1.2.1"
OID_SERIAL_NUMBER: Final = "1.3.6.1.2.1.43.5.1.1.17.1"
OID_PAGE_COUNT: Final = "1.3.6.1.2.1.43.10.2.1.4.1.1"

OID_COVER_DESCRIPTION: Final = "1.3.6.1.2.1.43.6.1.1.2.1"
OID_COVER_STATUS: Final = "1.3.6.1.2.1.43.6.1.1.3.1"

OID_MARKER_SUPPLIES_COLORANT_INDEX: Final = "1.3.6.1.2.1.43.11.1.1.3.1"
OID_MARKER_SUPPLIES_DESCRIPTION: Final = "1.3.6.1.2.1.43.11.1.1.6.1"
OID_MARKER_SUPPLIES_TYPE: Final = "1.3.6.1.2.1.43.11.1.1.4.1"
OID_MARKER_SUPPLIES_CLASS: Final = "1.3.6.1.2.1.43.11.1.1.5.1"
OID_MARKER_SUPPLIES_UNIT: Final = "1.3.6.1.2.1.43.11.1.1.7.1"
OID_MARKER_SUPPLIES_MAX_CAPACITY: Final = "1.3.6.1.2.1.43.11.1.1.8.1"
OID_MARKER_SUPPLIES_LEVEL: Final = "1.3.6.1.2.1.43.11.1.1.9.1"

OID_MARKER_COLORANT_MARKER_INDEX: Final = "1.3.6.1.2.1.43.12.1.1.2.1"
OID_MARKER_COLORANT_ROLE: Final = "1.3.6.1.2.1.43.12.1.1.3.1"
OID_MARKER_COLORANT_VALUE: Final = "1.3.6.1.2.1.43.12.1.1.4.1"
OID_MARKER_COLORANT_TONALITY: Final = "1.3.6.1.2.1.43.12.1.1.5.1"

OID_INPUT_DESCRIPTION: Final = "1.3.6.1.2.1.43.8.2.1.13.1"
OID_INPUT_MEDIA_NAME: Final = "1.3.6.1.2.1.43.8.2.1.18.1"
OID_INPUT_MAX_CAPACITY: Final = "1.3.6.1.2.1.43.8.2.1.9.1"
OID_INPUT_CURRENT_LEVEL: Final = "1.3.6.1.2.1.43.8.2.1.10.1"
OID_INPUT_STATUS: Final = "1.3.6.1.2.1.43.8.2.1.11.1"

OID_ALERT_SEVERITY: Final = "1.3.6.1.2.1.43.18.1.1.2.1"
OID_ALERT_TRAINING_LEVEL: Final = "1.3.6.1.2.1.43.18.1.1.3.1"
OID_ALERT_GROUP: Final = "1.3.6.1.2.1.43.18.1.1.4.1"
OID_ALERT_GROUP_INDEX: Final = "1.3.6.1.2.1.43.18.1.1.5.1"
OID_ALERT_LOCATION: Final = "1.3.6.1.2.1.43.18.1.1.6.1"
OID_ALERT_CODE: Final = "1.3.6.1.2.1.43.18.1.1.7.1"
OID_ALERT_DESCRIPTION: Final = "1.3.6.1.2.1.43.18.1.1.8.1"
OID_ALERT_TIME: Final = "1.3.6.1.2.1.43.18.1.1.9.1"

HP_OID_DEVICE_ID: Final = "1.3.6.1.4.1.11.2.3.9.1.1.7.0"
HP_OID_MODEL: Final = "1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.2.0"
HP_OID_SERIAL: Final = "1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.3.0"
HP_OID_FIRMWARE_PRIMARY: Final = "1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.5.0"
HP_OID_FIRMWARE_SECONDARY: Final = "1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.6.0"
HP_OID_PAGE_COUNT: Final = "1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.5.0"

PRINTER_STATUS_MAP: Final = {
    1: "other",
    2: "unknown",
    3: "idle",
    4: "printing",
    5: "warmup",
}

SUPPLY_CLASS_MAP: Final = {
    1: "other",
    2: "consumed",
    3: "filled",
}

COVER_STATUS_MAP: Final = {
    1: "other",
    3: "cover_open",
    4: "cover_closed",
    5: "interlock_open",
    6: "interlock_closed",
}

ALERT_SEVERITY_MAP: Final = {
    1: "other",
    3: "critical",
    4: "warning",
    5: "warning_binary_change",
}

ALERT_TRAINING_LEVEL_MAP: Final = {
    1: "other",
    2: "unknown",
    3: "untrained",
    4: "trained",
    5: "field_service",
    6: "management",
    7: "no_intervention_required",
}

ALERT_GROUP_MAP: Final = {
    1: "other",
    3: "host_resources_storage",
    4: "host_resources_device",
    5: "general_printer",
    6: "cover",
    7: "localization",
    8: "input",
    9: "output",
    10: "marker",
    11: "marker_supplies",
    12: "marker_colorant",
    13: "media_path",
    14: "channel",
    15: "interpreter",
    16: "console_display_buffer",
    17: "console_lights",
    18: "alert",
}

ALERT_CODE_MAP: Final = {
    3: "cover_open",
    4: "cover_closed",
    5: "interlock_open",
    6: "interlock_closed",
    7: "configuration_change",
    8: "jam",
    9: "subunit_missing",
    10: "subunit_life_almost_over",
    11: "subunit_life_over",
    12: "subunit_almost_empty",
    13: "subunit_empty",
    14: "subunit_almost_full",
    15: "subunit_full",
    16: "subunit_near_limit",
    17: "subunit_at_limit",
    18: "subunit_opened",
    19: "subunit_closed",
    22: "subunit_offline",
    24: "subunit_warming_up",
    29: "subunit_recoverable_failure",
    30: "subunit_unrecoverable_failure",
    31: "subunit_recoverable_storage_error",
    32: "subunit_unrecoverable_storage_error",
    33: "subunit_motor_failure",
    34: "subunit_memory_exhausted",
    35: "subunit_under_temperature",
    36: "subunit_over_temperature",
    37: "subunit_timing_failure",
    38: "subunit_thermistor_failure",
    507: "printer_ready_to_print",
    807: "input_media_supply_low",
    808: "input_media_supply_empty",
    809: "input_media_change_request",
    810: "input_manual_input_request",
    811: "input_tray_position_failure",
    812: "input_tray_elevation_failure",
    813: "input_cannot_feed_selected_size",
    902: "output_media_tray_almost_full",
    903: "output_media_tray_full",
    1001: "marker_fuser_under_temperature",
    1002: "marker_fuser_over_temperature",
    1003: "marker_fuser_timing_failure",
    1004: "marker_fuser_thermistor_failure",
    1005: "marker_adjusting_print_quality",
    1101: "marker_toner_empty",
    1102: "marker_ink_empty",
    1104: "marker_toner_almost_empty",
    1105: "marker_ink_almost_empty",
    1115: "marker_toner_cartridge_missing",
    1301: "media_path_tray_missing",
    1302: "media_path_tray_almost_full",
    1303: "media_path_tray_full",
    1304: "media_path_cannot_duplex_selected_media",
    1801: "alert_removed",
}

SUPPLY_TYPE_MAP: Final = {
    1: "other",
    2: "unknown",
    3: "toner",
    4: "waste_toner",
    5: "ink",
    6: "ink_cartridge",
    9: "opc",
    10: "developer",
    15: "fuser",
    21: "toner_cartridge",
    32: "staples",
}

ERROR_STATE_BITS: Final = (
    ("low_paper", 0),
    ("no_paper", 1),
    ("low_toner", 2),
    ("no_toner", 3),
    ("door_open", 4),
    ("jammed", 5),
    ("offline", 6),
    ("service_requested", 7),
    ("input_tray_missing", 8),
    ("output_tray_missing", 9),
    ("marker_supply_missing", 10),
    ("output_near_full", 11),
    ("output_full", 12),
    ("input_tray_empty", 13),
    ("overdue_prevent_maint", 14),
)


def get_entry_value(config_entry: ConfigEntry, key: str, default: Any = None) -> Any:
    """Return an option value, falling back to the original entry data."""

    return config_entry.options.get(key, config_entry.data.get(key, default))
