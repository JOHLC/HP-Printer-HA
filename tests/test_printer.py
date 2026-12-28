"""Exercise printer metadata and SNMP conversions without network access."""

import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch


def load_modules():
    package = ModuleType("printer")
    package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/hp_printer")]
    modules = {"printer": package}
    for name in ("homeassistant", "homeassistant.util", "homeassistant.const",
                 "homeassistant.config_entries", "homeassistant.helpers",
                 "homeassistant.helpers.entity", "homeassistant.helpers.update_coordinator",
                 "printer.coordinator"):
        modules[name] = MagicMock()
    modules["homeassistant.helpers.entity"].DeviceInfo = SimpleNamespace
    modules["homeassistant.helpers"].device_registry.CONNECTION_NETWORK_MAC = "mac"
    modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = dict
    with patch.dict(sys.modules, modules):
        return importlib.import_module("printer.entity"), importlib.import_module("printer.snmp_client")


entity, client = load_modules()


class PrinterTests(unittest.TestCase):
    def test_device_connections(self):
        entry = SimpleNamespace(unique_id="test", title="Printer", options={}, data={"host": "192.0.2.1"})
        coordinator = SimpleNamespace(config_entry=entry, data={})
        item = SimpleNamespace(coordinator=coordinator)
        info = entity.HPPrinterCoordinatorEntity.device_info.fget
        self.assertFalse(hasattr(info(item), "connections"))
        mac = "02:00:00:00:00:01"
        coordinator.data = {"identity": {"mac_address": mac}}
        self.assertEqual(info(item).connections, {("mac", mac)})

    def test_supply_levels(self):
        self.assertIsNone(client._safe_percentage(-1, 100))
        self.assertIsNone(client._safe_percentage(1, 0))
        self.assertEqual(client._safe_percentage(13, 10), 100)
        self.assertEqual(client._safe_percentage(1, 4), 25)

    def test_error_bits(self):
        self.assertEqual(client._decode_error_state(bytes([4, 4])), ["jammed", "input_tray_empty"])
        self.assertEqual(client._decode_error_state(None), [])
