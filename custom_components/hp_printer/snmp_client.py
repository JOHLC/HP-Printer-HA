"""SNMP client for HP network printers."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from homeassistant.util import slugify
from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    UsmUserData,
    bulk_walk_cmd,
    get_cmd,
    usmAesCfb128Protocol,
    usmDESPrivProtocol,
    usmHMACMD5AuthProtocol,
    usmHMACSHAAuthProtocol,
)

from .const import (
    ALERT_CODE_MAP,
    ALERT_GROUP_MAP,
    ALERT_SEVERITY_MAP,
    ALERT_TRAINING_LEVEL_MAP,
    COVER_STATUS_MAP,
    DEFAULT_COMMUNITY,
    DEFAULT_PORT,
    DEFAULT_RETRIES,
    DEFAULT_SNMP_VERSION,
    DEFAULT_TIMEOUT,
    ERROR_STATE_BITS,
    HP_OID_DEVICE_ID,
    HP_OID_FIRMWARE_PRIMARY,
    HP_OID_FIRMWARE_SECONDARY,
    HP_OID_MODEL,
    HP_OID_PAGE_COUNT,
    HP_OID_SERIAL,
    MANUFACTURER,
    OID_ALERT_CODE,
    OID_ALERT_DESCRIPTION,
    OID_ALERT_GROUP,
    OID_ALERT_GROUP_INDEX,
    OID_ALERT_LOCATION,
    OID_ALERT_SEVERITY,
    OID_ALERT_TIME,
    OID_ALERT_TRAINING_LEVEL,
    OID_COVER_DESCRIPTION,
    OID_COVER_STATUS,
    OID_DEVICE_DESCRIPTION,
    OID_INTERFACE_DESCRIPTION,
    OID_INTERFACE_OPER_STATUS,
    OID_INTERFACE_PHYS_ADDRESS,
    OID_INTERFACE_TYPE,
    OID_INPUT_CURRENT_LEVEL,
    OID_INPUT_DESCRIPTION,
    OID_INPUT_MAX_CAPACITY,
    OID_INPUT_MEDIA_NAME,
    OID_INPUT_STATUS,
    OID_MARKER_COLORANT_MARKER_INDEX,
    OID_MARKER_COLORANT_ROLE,
    OID_MARKER_COLORANT_TONALITY,
    OID_MARKER_COLORANT_VALUE,
    OID_MARKER_SUPPLIES_COLORANT_INDEX,
    OID_MARKER_SUPPLIES_CLASS,
    OID_MARKER_SUPPLIES_DESCRIPTION,
    OID_MARKER_SUPPLIES_LEVEL,
    OID_MARKER_SUPPLIES_MAX_CAPACITY,
    OID_MARKER_SUPPLIES_TYPE,
    OID_MARKER_SUPPLIES_UNIT,
    OID_PAGE_COUNT,
    OID_PRINTER_ERROR_STATE,
    OID_PRINTER_STATUS,
    OID_SERIAL_NUMBER,
    OID_SYSTEM_DESCRIPTION,
    OID_SYSTEM_LOCATION,
    OID_SYSTEM_NAME,
    OID_SYSTEM_OBJECT_ID,
    OID_SYSTEM_UPTIME,
    PRINTER_STATUS_MAP,
    SUPPLY_CLASS_MAP,
    SUPPLY_TYPE_MAP,
)

_MISSING_VALUE_RE = re.compile(
    r"^(?:No Such (?:Object|Instance)|No more variables left in this MIB View|endOfMibView)",
    re.IGNORECASE,
)
_SUPPLY_UNKNOWN_SUFFIX_RE = re.compile(
    r"\s+(?:hp|hewlett(?:-| )packard)\s+unknown$",
    re.IGNORECASE,
)
_NUMERIC_ONLY_RE = re.compile(r"^\d+$")
_SUPPLY_COLORS = ("black", "cyan", "magenta", "yellow")
_LOGGER = logging.getLogger(__name__)


class HPPrinterConnectionError(Exception):
    """Raised when the printer cannot be reached over SNMP."""


class HPPrinterNotSupportedError(Exception):
    """Raised when the target does not identify as an HP printer."""


def _is_missing_value(value: Any) -> bool:
    """Return whether an SNMP result indicates a missing object."""

    if value is None:
        return True
    text = value.prettyPrint() if hasattr(value, "prettyPrint") else str(value)
    return bool(_MISSING_VALUE_RE.match(text.strip()))


def _value_to_text(value: Any) -> str | None:
    """Normalize an SNMP value to text."""

    if _is_missing_value(value):
        return None

    if hasattr(value, "asOctets"):
        try:
            raw = bytes(value.asOctets())
        except Exception:
            raw = b""
        if raw:
            for encoding in ("utf-8", "latin-1"):
                try:
                    decoded = raw.decode(encoding).strip("\x00 ")
                except UnicodeDecodeError:
                    continue
                if decoded and any(char.isprintable() for char in decoded):
                    return decoded

    text = value.prettyPrint().strip() if hasattr(value, "prettyPrint") else str(value).strip()
    return text or None


def _value_to_int(value: Any) -> int | None:
    """Normalize an SNMP value to an integer."""

    if _is_missing_value(value):
        return None

    try:
        return int(value)
    except Exception:
        text = value.prettyPrint() if hasattr(value, "prettyPrint") else str(value)
        text = text.strip()
        if re.fullmatch(r"-?\d+", text):
            return int(text)
    return None


def _value_to_octets(value: Any) -> bytes | None:
    """Normalize an SNMP octet string to bytes."""

    if _is_missing_value(value):
        return None

    if hasattr(value, "asOctets"):
        try:
            return bytes(value.asOctets())
        except Exception:
            pass

    text = value.prettyPrint() if hasattr(value, "prettyPrint") else str(value)
    cleaned = text.replace(" ", "")
    if cleaned.lower().startswith("0x"):
        cleaned = cleaned[2:]
    if cleaned and len(cleaned) % 2 == 0 and re.fullmatch(r"[0-9A-Fa-f]+", cleaned):
        return bytes.fromhex(cleaned)
    return None


def _safe_percentage(current: int | None, maximum: int | None) -> int | None:
    """Calculate a bounded percentage."""

    if current is None or maximum is None or maximum <= 0 or current < 0:
        return None
    return max(0, min(100, round((current / maximum) * 100)))


def _sort_numeric_index(index: str) -> tuple[int, ...]:
    """Sort SNMP table indexes numerically."""

    return tuple(int(part) for part in index.split("."))


def _format_hex(raw: bytes | None) -> str | None:
    """Format raw bytes as an uppercase hex string."""

    if not raw:
        return None
    return " ".join(f"{byte:02X}" for byte in raw)


def _normalize_mac(raw: bytes | None) -> str | None:
    """Normalize a 6-byte hardware address to MAC notation."""

    if raw is None or len(raw) != 6:
        return None
    if all(byte == 0x00 for byte in raw) or all(byte == 0xFF for byte in raw):
        return None
    return ":".join(f"{byte:02x}" for byte in raw)


def _decode_error_state(raw: bytes | None) -> list[str]:
    """Decode hrPrinterDetectedErrorState bits."""

    if not raw:
        return []

    active: list[str] = []
    for flag, bit_number in ERROR_STATE_BITS:
        byte_index = bit_number // 8
        if byte_index >= len(raw):
            continue
        bit_offset = bit_number % 8
        mask = 1 << (7 - bit_offset)
        if raw[byte_index] & mask:
            active.append(flag)
    return active


def _normalize_supply_metadata(
    description: str | None,
    supply_type: str,
    colorant: str | None = None,
) -> tuple[str | None, str, str | None]:
    """Normalize supply descriptions from inconsistent printer MIB values."""

    if description is None:
        return None, supply_type, None

    cleaned = _SUPPLY_UNKNOWN_SUFFIX_RE.sub("", description).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    lowered = cleaned.casefold()
    normalized_colorant = _normalize_colorant_value(colorant)

    inferred_type = supply_type
    if "ink" in lowered:
        inferred_type = "ink"
    elif "toner" in lowered and supply_type == "unknown":
        inferred_type = "toner"
    elif inferred_type == "ink_cartridge":
        inferred_type = "ink"
    elif inferred_type == "toner_cartridge":
        inferred_type = "toner"

    color = normalized_colorant or next(
        (name for name in _SUPPLY_COLORS if re.search(rf"\b{name}\b", lowered)),
        None,
    )
    if color and inferred_type == "ink":
        cleaned = f"{color.title()} Ink"
    elif color and inferred_type == "toner":
        cleaned = f"{color.title()} Toner"
    elif color:
        cleaned = color.title()

    return cleaned or description, inferred_type, color


def _normalize_colorant_value(colorant: str | None) -> str | None:
    """Normalize a colorant string down to a canonical color name."""

    if not colorant:
        return None

    lowered = colorant.casefold()
    return next((name for name in _SUPPLY_COLORS if re.search(rf"\b{name}\b", lowered)), None)


def _format_label(value: str | None, fallback: str) -> str:
    """Format a stable title-cased label."""

    text = value or fallback
    return text.replace("_", " ").strip().title()


def _normalize_alert_description(description: str | None) -> str | None:
    """Return a human-meaningful alert description when available."""

    if not description:
        return None

    normalized = re.sub(r"\s+", " ", description).strip()
    if not normalized or _NUMERIC_ONLY_RE.fullmatch(normalized):
        return None
    return normalized


def _build_alert_label(
    description: str | None,
    code_label: str,
    group: str,
    *,
    location: int | None = None,
    group_index: int | None = None,
    duplicate: bool = False,
    row_index: str | None = None,
) -> str:
    """Build a readable label for an alert row."""

    normalized_description = _normalize_alert_description(description)
    if normalized_description:
        base_label = normalized_description
    else:
        normalized_code = None if code_label in {"alert", "other", "unknown"} else code_label
        normalized_group = None if group in {"alert", "other", "unknown"} else group

        code_text = _format_label(normalized_code, "Alert")
        group_text = _format_label(normalized_group, "Alert")

        if code_text == "Alert" and group_text != "Alert":
            base_label = f"{group_text} Alert"
        elif group_text == "Alert" or code_text.startswith(group_text):
            base_label = code_text
        else:
            base_label = f"{code_text} ({group_text})"

    if not duplicate:
        return base_label

    suffix_parts: list[str] = []
    if location is not None and location >= 0:
        suffix_parts.append(f"Location {location}")
    if group_index is not None and group_index > 0:
        suffix_parts.append(f"Index {group_index}")
    if not suffix_parts and row_index:
        suffix_parts.append(f"Row {row_index}")

    if not suffix_parts:
        return base_label
    return f"{base_label} ({', '.join(suffix_parts)})"


def _build_alert_signature(
    group_code: int | None,
    group_index: int | None,
    location: int | None,
    code: int | None,
    description: str | None,
) -> str:
    """Build a stable signature for an alert row."""

    parts = [
        str(group_code if group_code is not None else -1),
        str(group_index if group_index is not None else -1),
        str(location if location is not None else -2),
        str(code if code is not None else -1),
        slugify(description or "alert"),
    ]
    return "_".join(parts)


def _parse_device_id(device_id: str | None) -> dict[str, str]:
    """Parse an IEEE 1284 device ID string into key/value pairs."""

    if not device_id:
        return {}

    parsed: dict[str, str] = {}
    for part in device_id.split(";"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        parsed[key.strip().upper()] = value.strip()
    return parsed


def _build_snmp_engine() -> SnmpEngine:
    """Create an SNMP engine and preload core MIBs off the event loop."""

    engine = SnmpEngine()
    mib_builder = engine.message_dispatcher.mib_instrum_controller.get_mib_builder()
    mib_builder.load_modules(
        "PYSNMP-SOURCE-MIB",
        "SNMPv2-MIB",
        "SNMPv2-TM",
        "__SNMPv2-MIB",
    )
    return engine


class HPPrinterSNMPClient:
    """Async SNMP client for HP printers."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        snmp_version: str = DEFAULT_SNMP_VERSION,
        community: str | None = DEFAULT_COMMUNITY,
        username: str | None = None,
        auth_protocol: str | None = None,
        auth_key: str | None = None,
        priv_protocol: str | None = None,
        priv_key: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
    ) -> None:
        """Initialize the SNMP client."""

        self.host = host
        self.port = port
        self.snmp_version = snmp_version
        self.community = community or DEFAULT_COMMUNITY
        self.username = username
        self.auth_protocol = auth_protocol
        self.auth_key = auth_key
        self.priv_protocol = priv_protocol
        self.priv_key = priv_key
        self.timeout = timeout
        self.retries = retries

        self._engine: SnmpEngine | None = None
        self._transport: UdpTransportTarget | None = None
        self._transport_lock = asyncio.Lock()

    def _build_auth_data(self) -> CommunityData | UsmUserData:
        """Build SNMP authentication data for the configured version."""

        if self.snmp_version == "3":
            auth_protocol = None
            if self.auth_protocol == "MD5":
                auth_protocol = usmHMACMD5AuthProtocol
            elif self.auth_protocol == "SHA":
                auth_protocol = usmHMACSHAAuthProtocol

            priv_protocol = None
            if self.priv_protocol == "DES":
                priv_protocol = usmDESPrivProtocol
            elif self.priv_protocol == "AES":
                priv_protocol = usmAesCfb128Protocol

            return UsmUserData(
                self.username,
                authKey=self.auth_key if auth_protocol else None,
                authProtocol=auth_protocol,
                privKey=self.priv_key if priv_protocol else None,
                privProtocol=priv_protocol,
            )

        return CommunityData(self.community, mpModel=0 if self.snmp_version == "1" else 1)

    def _iter_auth_candidates(self) -> list[tuple[str | None, CommunityData | UsmUserData]]:
        """Return only the authentication configuration selected by the user."""

        return [(self.priv_protocol, self._build_auth_data())]

    async def _ensure_transport(self) -> None:
        """Ensure the transport target exists."""

        if self._engine is not None and self._transport is not None:
            return

        async with self._transport_lock:
            if self._engine is None:
                loop = asyncio.get_running_loop()
                self._engine = await loop.run_in_executor(None, _build_snmp_engine)

            if self._transport is None:
                self._transport = await UdpTransportTarget.create(
                    (self.host, self.port),
                    timeout=self.timeout,
                    retries=self.retries,
                )

    async def _get_oid_value(self, oid: str) -> Any | None:
        """Fetch one SNMP OID and return the raw value."""

        await self._ensure_transport()
        assert self._engine is not None
        assert self._transport is not None

        last_result: tuple[Any, Any, Any, list[Any]] | None = None
        for _, auth_data in self._iter_auth_candidates():
            result = await get_cmd(
                self._engine,
                auth_data,
                self._transport,
                ContextData(),
                ObjectType(ObjectIdentity(oid)),
                lookupMib=False,
            )
            last_result = result
            error_indication, _, _, _ = result
            if not error_indication:
                break

        if last_result is None:
            raise HPPrinterConnectionError("SNMP request failed without a result")

        error_indication, error_status, _, var_binds = last_result

        if error_indication:
            raise HPPrinterConnectionError(str(error_indication))

        if error_status:
            return None

        if not var_binds:
            return None

        return var_binds[0][1]

    async def _walk_oid_values(self, oid: str) -> dict[str, Any]:
        """Walk an OID subtree and return raw values keyed by index."""

        await self._ensure_transport()
        assert self._engine is not None
        assert self._transport is not None

        last_error: Any = None
        for _, auth_data in self._iter_auth_candidates():
            results: dict[str, Any] = {}
            async for error_indication, error_status, _, var_binds in bulk_walk_cmd(
                self._engine,
                auth_data,
                self._transport,
                ContextData(),
                0,
                25,
                ObjectType(ObjectIdentity(oid)),
                lexicographicMode=False,
                lookupMib=False,
            ):
                if error_indication:
                    last_error = error_indication
                    results = {}
                    break
                if error_status:
                    break
                for var_bind in var_binds:
                    full_oid = str(var_bind[0])
                    if not full_oid.startswith(f"{oid}."):
                        continue
                    index = full_oid[len(oid) + 1 :]
                    results[index] = var_bind[1]

            if results or last_error is None:
                return results

        if last_error is not None:
            raise HPPrinterConnectionError(str(last_error))

        return {}

    async def async_get_system_info(self) -> dict[str, Any]:
        """Return generic system information."""

        description, object_id, uptime, name, location = await asyncio.gather(
            self._get_oid_value(OID_SYSTEM_DESCRIPTION),
            self._get_oid_value(OID_SYSTEM_OBJECT_ID),
            self._get_oid_value(OID_SYSTEM_UPTIME),
            self._get_oid_value(OID_SYSTEM_NAME),
            self._get_oid_value(OID_SYSTEM_LOCATION),
        )
        uptime_ticks = _value_to_int(uptime)
        return {
            "description": _value_to_text(description),
            "object_id": _value_to_text(object_id),
            "name": _value_to_text(name),
            "location": _value_to_text(location),
            "uptime_seconds": int(uptime_ticks / 100) if uptime_ticks is not None else None,
        }

    async def async_get_mac_address(self) -> str | None:
        """Return the best candidate MAC address from the interface table."""

        descriptions, interface_types, phys_addresses, oper_statuses = await asyncio.gather(
            self._walk_oid_values(OID_INTERFACE_DESCRIPTION),
            self._walk_oid_values(OID_INTERFACE_TYPE),
            self._walk_oid_values(OID_INTERFACE_PHYS_ADDRESS),
            self._walk_oid_values(OID_INTERFACE_OPER_STATUS),
        )

        indexes = set(descriptions) | set(interface_types) | set(phys_addresses) | set(oper_statuses)
        best_mac: str | None = None
        best_score: int | None = None

        for index in sorted(indexes, key=_sort_numeric_index):
            mac_address = _normalize_mac(_value_to_octets(phys_addresses.get(index)))
            if mac_address is None:
                continue

            description = (_value_to_text(descriptions.get(index)) or "").lower()
            interface_type = _value_to_int(interface_types.get(index))
            oper_status = _value_to_int(oper_statuses.get(index))

            score = 0
            if interface_type == 6:
                score += 100
            if oper_status == 1:
                score += 25
            if any(token in description for token in ("eth", "jetdirect", "network", "lan")):
                score += 10
            if any(token in description for token in ("usb", "loopback", "parallel")):
                score -= 50

            if best_score is None or score > best_score:
                best_mac = mac_address
                best_score = score

        return best_mac

    async def async_get_identity(self, system: dict[str, Any] | None = None) -> dict[str, Any]:
        """Return normalized printer identity data."""

        if system is None:
            system = await self.async_get_system_info()

        standard_serial, standard_model, device_id, hp_model, hp_serial, fw_primary, fw_secondary, hp_page_count, mac_address = await asyncio.gather(
            self._get_oid_value(OID_SERIAL_NUMBER),
            self._get_oid_value(OID_DEVICE_DESCRIPTION),
            self._get_oid_value(HP_OID_DEVICE_ID),
            self._get_oid_value(HP_OID_MODEL),
            self._get_oid_value(HP_OID_SERIAL),
            self._get_oid_value(HP_OID_FIRMWARE_PRIMARY),
            self._get_oid_value(HP_OID_FIRMWARE_SECONDARY),
            self._get_oid_value(HP_OID_PAGE_COUNT),
            self.async_get_mac_address(),
        )

        device_id_text = _value_to_text(device_id)
        device_id_parts = _parse_device_id(device_id_text)

        description = system.get("description") or ""
        object_id = system.get("object_id") or ""
        model = (
            _value_to_text(standard_model)
            or _value_to_text(hp_model)
            or device_id_parts.get("MDL")
            or device_id_parts.get("DES")
        )
        serial_number = _value_to_text(standard_serial) or _value_to_text(hp_serial)
        firmware = (
            _value_to_text(fw_primary)
            or _value_to_text(fw_secondary)
            or device_id_parts.get("FWVER")
        )

        manufacturer = device_id_parts.get("MFG")
        if not manufacturer:
            if object_id.startswith("1.3.6.1.4.1.11"):
                manufacturer = MANUFACTURER
            elif any(token in description.lower() for token in ("hp", "hewlett-packard")):
                manufacturer = MANUFACTURER

        manufacturer_text = manufacturer.lower() if manufacturer else ""
        is_hp = any(
            token in manufacturer_text
            for token in ("hp", "hewlett-packard", "hewlett packard")
        )
        if not is_hp and object_id.startswith("1.3.6.1.4.1.11"):
            manufacturer = MANUFACTURER
            is_hp = True

        return {
            "manufacturer": manufacturer,
            "model": model,
            "serial_number": serial_number,
            "firmware": firmware,
            "ip_address": self.host,
            "mac_address": mac_address,
            "name": system.get("name") or model or self.host,
            "location": system.get("location"),
            "description": description or model,
            "device_id": device_id_text,
            "is_hp": is_hp,
            "private_page_count": _value_to_int(hp_page_count),
        }

    async def async_get_status(self) -> dict[str, Any]:
        """Return normalized printer state data."""

        printer_status, error_state, page_count = await asyncio.gather(
            self._get_oid_value(OID_PRINTER_STATUS),
            self._get_oid_value(OID_PRINTER_ERROR_STATE),
            self._get_oid_value(OID_PAGE_COUNT),
        )

        status_code = _value_to_int(printer_status)
        error_state_raw = _value_to_octets(error_state)
        return {
            "state": PRINTER_STATUS_MAP.get(status_code, "unknown"),
            "state_code": status_code,
            "error_state_hex": _format_hex(error_state_raw),
            "error_state_raw": list(error_state_raw) if error_state_raw else [],
            "error_flags": _decode_error_state(error_state_raw),
            "page_count": _value_to_int(page_count),
        }

    async def async_get_supplies(self) -> list[dict[str, Any]]:
        """Return supply levels from the Printer MIB."""

        descriptions, colorant_indexes, supply_types, supply_classes, units, max_capacities, levels, colorants = await asyncio.gather(
            self._walk_oid_values(OID_MARKER_SUPPLIES_DESCRIPTION),
            self._walk_oid_values(OID_MARKER_SUPPLIES_COLORANT_INDEX),
            self._walk_oid_values(OID_MARKER_SUPPLIES_TYPE),
            self._walk_oid_values(OID_MARKER_SUPPLIES_CLASS),
            self._walk_oid_values(OID_MARKER_SUPPLIES_UNIT),
            self._walk_oid_values(OID_MARKER_SUPPLIES_MAX_CAPACITY),
            self._walk_oid_values(OID_MARKER_SUPPLIES_LEVEL),
            self.async_get_colorants(),
        )

        supplies: list[dict[str, Any]] = []
        for index in sorted(descriptions, key=_sort_numeric_index):
            raw_description = _value_to_text(descriptions.get(index))
            colorant_index = _value_to_int(colorant_indexes.get(index))
            supply_type_code = _value_to_int(supply_types.get(index))
            supply_class_code = _value_to_int(supply_classes.get(index))
            unit_code = _value_to_int(units.get(index))
            max_capacity = _value_to_int(max_capacities.get(index))
            level = _value_to_int(levels.get(index))
            supply_type = SUPPLY_TYPE_MAP.get(supply_type_code, "unknown")
            colorant = None if not colorant_index else colorants.get(str(colorant_index), {}).get("value")
            description, supply_type, normalized_colorant = _normalize_supply_metadata(
                raw_description or f"Supply {index}",
                supply_type,
                colorant,
            )
            supplies.append(
                {
                    "index": index,
                    "description": description,
                    "raw_description": raw_description,
                    "colorant": normalized_colorant,
                    "colorant_index": colorant_index,
                    "supply_type": supply_type,
                    "supply_class": SUPPLY_CLASS_MAP.get(supply_class_code, "unknown"),
                    "unit_code": unit_code,
                    "max_capacity": max_capacity if max_capacity is not None and max_capacity >= 0 else None,
                    "level": level if level is not None and level >= 0 else None,
                    "percentage": _safe_percentage(level, max_capacity),
                }
            )
        return supplies

    async def async_get_colorants(self) -> dict[str, dict[str, Any]]:
        """Return marker colorants keyed by colorant index."""

        marker_indexes, roles, values, tonalities = await asyncio.gather(
            self._walk_oid_values(OID_MARKER_COLORANT_MARKER_INDEX),
            self._walk_oid_values(OID_MARKER_COLORANT_ROLE),
            self._walk_oid_values(OID_MARKER_COLORANT_VALUE),
            self._walk_oid_values(OID_MARKER_COLORANT_TONALITY),
        )

        indexes = set(marker_indexes) | set(roles) | set(values) | set(tonalities)
        colorants: dict[str, dict[str, Any]] = {}
        for index in sorted(indexes, key=_sort_numeric_index):
            colorants[index] = {
                "index": index,
                "marker_index": _value_to_int(marker_indexes.get(index)),
                "role": _value_to_int(roles.get(index)),
                "value": _value_to_text(values.get(index)),
                "tonality": _value_to_int(tonalities.get(index)),
            }
        return colorants

    async def async_get_trays(self) -> list[dict[str, Any]]:
        """Return input tray levels from the Printer MIB."""

        descriptions, media_names, max_capacities, current_levels, statuses = await asyncio.gather(
            self._walk_oid_values(OID_INPUT_DESCRIPTION),
            self._walk_oid_values(OID_INPUT_MEDIA_NAME),
            self._walk_oid_values(OID_INPUT_MAX_CAPACITY),
            self._walk_oid_values(OID_INPUT_CURRENT_LEVEL),
            self._walk_oid_values(OID_INPUT_STATUS),
        )

        indexes = set(descriptions) | set(media_names) | set(max_capacities) | set(current_levels)
        trays: list[dict[str, Any]] = []
        for index in sorted(indexes, key=_sort_numeric_index):
            description = _value_to_text(descriptions.get(index)) or _value_to_text(media_names.get(index)) or f"Tray {index}"
            max_capacity = _value_to_int(max_capacities.get(index))
            current_level = _value_to_int(current_levels.get(index))
            trays.append(
                {
                    "index": index,
                    "description": description,
                    "max_capacity": max_capacity if max_capacity is not None and max_capacity >= 0 else None,
                    "current_level": current_level if current_level is not None and current_level >= 0 else None,
                    "status_code": _value_to_int(statuses.get(index)),
                    "percentage": _safe_percentage(current_level, max_capacity),
                }
            )
        return trays

    async def async_get_covers(self) -> list[dict[str, Any]]:
        """Return cover and interlock rows from the Printer MIB."""

        descriptions, statuses = await asyncio.gather(
            self._walk_oid_values(OID_COVER_DESCRIPTION),
            self._walk_oid_values(OID_COVER_STATUS),
        )

        indexes = set(descriptions) | set(statuses)
        covers: list[dict[str, Any]] = []
        for index in sorted(indexes, key=_sort_numeric_index):
            description = _format_label(
                _value_to_text(descriptions.get(index)),
                f"Cover {index}",
            )
            status_code = _value_to_int(statuses.get(index))
            status = COVER_STATUS_MAP.get(status_code, "unknown")
            covers.append(
                {
                    "index": index,
                    "description": description,
                    "status": status,
                    "status_code": status_code,
                    "is_open": status in {"cover_open", "interlock_open"},
                }
            )
        return covers

    async def async_get_alerts(self) -> list[dict[str, Any]]:
        """Return active alerts from the Printer MIB alert table."""

        severities, training_levels, groups, group_indexes, locations, codes, descriptions, times = await asyncio.gather(
            self._walk_oid_values(OID_ALERT_SEVERITY),
            self._walk_oid_values(OID_ALERT_TRAINING_LEVEL),
            self._walk_oid_values(OID_ALERT_GROUP),
            self._walk_oid_values(OID_ALERT_GROUP_INDEX),
            self._walk_oid_values(OID_ALERT_LOCATION),
            self._walk_oid_values(OID_ALERT_CODE),
            self._walk_oid_values(OID_ALERT_DESCRIPTION),
            self._walk_oid_values(OID_ALERT_TIME),
        )

        indexes = set(severities) | set(training_levels) | set(groups) | set(group_indexes) | set(locations) | set(codes) | set(descriptions) | set(times)
        alerts: list[dict[str, Any]] = []
        for index in sorted(indexes, key=_sort_numeric_index):
            severity_code = _value_to_int(severities.get(index))
            training_level_code = _value_to_int(training_levels.get(index))
            group_code = _value_to_int(groups.get(index))
            group_index = _value_to_int(group_indexes.get(index))
            location = _value_to_int(locations.get(index))
            code = _value_to_int(codes.get(index))
            description = _value_to_text(descriptions.get(index))

            severity = ALERT_SEVERITY_MAP.get(severity_code, "unknown")
            training_level = ALERT_TRAINING_LEVEL_MAP.get(training_level_code, "unknown")
            group = ALERT_GROUP_MAP.get(group_code, "unknown")
            code_label = ALERT_CODE_MAP.get(code, "alert")
            signature = _build_alert_signature(group_code, group_index, location, code, description)

            alerts.append(
                {
                    "index": index,
                    "signature": signature,
                    "severity": severity,
                    "severity_code": severity_code,
                    "training_level": training_level,
                    "training_level_code": training_level_code,
                    "group": group,
                    "group_code": group_code,
                    "group_index": group_index,
                    "location": location,
                    "code": code,
                    "code_label": code_label,
                    "description": description,
                    "time_ticks": _value_to_int(times.get(index)),
                }
            )

        label_counts: dict[str, int] = {}
        for alert in alerts:
            base_label = _build_alert_label(
                alert.get("description"),
                alert.get("code_label", "alert"),
                alert.get("group", "unknown"),
            )
            alert["label"] = base_label
            label_counts[base_label] = label_counts.get(base_label, 0) + 1

        for alert in alerts:
            base_label = alert.get("label", "Alert")
            alert["label"] = _build_alert_label(
                alert.get("description"),
                alert.get("code_label", "alert"),
                alert.get("group", "unknown"),
                location=alert.get("location"),
                group_index=alert.get("group_index"),
                duplicate=label_counts.get(base_label, 0) > 1,
                row_index=alert.get("index"),
            )
        return alerts

    async def async_probe(self) -> dict[str, Any]:
        """Probe the printer and return config flow metadata."""

        system = await self.async_get_system_info()
        identity = await self.async_get_identity(system)
        if not identity["is_hp"]:
            raise HPPrinterNotSupportedError("Target did not identify as an HP printer")

        return {
            "title": identity["model"] or system.get("name") or self.host,
            "unique_id": identity["serial_number"] or self.host,
            "identity": identity,
            "system": system,
        }

    async def async_fetch_data(self) -> dict[str, Any]:
        """Fetch the normalized printer payload."""

        system = await self.async_get_system_info()
        identity = await self.async_get_identity(system)
        if not identity["is_hp"]:
            raise HPPrinterNotSupportedError("Target did not identify as an HP printer")

        status, supplies, trays, covers, alerts = await asyncio.gather(
            self.async_get_status(),
            self.async_get_supplies(),
            self.async_get_trays(),
            self.async_get_covers(),
            self.async_get_alerts(),
        )
        if status["page_count"] is None:
            status["page_count"] = identity.get("private_page_count")
        status["uptime_seconds"] = system.get("uptime_seconds")

        return {
            "identity": identity,
            "status": status,
            "supplies": supplies,
            "trays": trays,
            "covers": covers,
            "alerts": alerts,
        }
