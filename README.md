# HP Printer for Home Assistant

A local SNMP integration for HP network printers. It reports identity, page count, status, trays, supplies and alerts where the printer exposes those values. Available readings depend on the printer and its firmware.

## Install or upgrade

1. Back up the existing integration and Home Assistant configuration.
2. Copy `custom_components/hp_printer` into the Home Assistant `config/custom_components` directory. Keep the folder name and existing config entries.
3. Check the configuration and restart Home Assistant.
4. For a new printer, open **Settings > Devices & services > Add integration > HP Printer**. Enter the host, SNMP version and credentials. Existing entries should load automatically.

The default port is UDP 161. The default polling interval is 60 seconds and the supported range is 15 to 3600 seconds. Use read-only credentials. SNMP versions 1, 2c and 3 are supported. Keep credentials, device diagnostics and configuration exports out of source control.

## Maintenance

Run `python -m unittest discover -s tests` with Python 3.14 and the manifest's pysnmp dependency installed. The tests use synthetic data and do not connect to a printer.

The initial snapshot comes from the locally installed integration. Original authorship has not been established. This private repository excludes device settings, cached responses and third-party logo files.
