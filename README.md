# Renogy Smart Shunt 300 monitor for Venus OS

Read-only Bluetooth LE monitor for a Renogy Smart Shunt 300 on a Victron GX
device running Venus OS. It uses BlueZ D-Bus and Venus OS built-ins only.

It publishes voltage, current, DC power, SOC and temperature as a Venus D-Bus
battery monitor. It does not publish BMS control paths or charge/discharge
limits, and must never be selected as the DVCC-controlling BMS.

## Tested environment

- Cerbo GX, Venus OS 3.63
- Renogy Smart Shunt 300 advertised as `RTMShunt300…`
- GATT notification characteristic: `0000c411-0000-1000-8000-00805f9b34fb`
- 110-byte live frame with header `42 57 01 19`

## Run

Disable Venus OS's regular Bluetooth scanner first to avoid a competing BLE
connection. Then run:

```sh
python3 renogy_venus_monitor.py --address AA:BB:CC:DD:EE:FF
```

The service should appear as `com.victronenergy.battery.renogy_shunt`.

## Safety

This is a monitor, not a BMS. The shunt cannot provide cell voltages, FET
states, or safe charge and discharge limits. Do not use it for DVCC control.

## Validation

The parser tests can run without Bluetooth:

```sh
python3 -m unittest -v test_parser.py
```

## License

Apache-2.0. See `LICENSE`.
