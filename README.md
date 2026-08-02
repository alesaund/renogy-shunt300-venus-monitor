# Renogy Smart Shunt 300 monitor for Venus OS

Read-only Bluetooth LE monitor for a Renogy Smart Shunt 300 on a Victron GX
device running Venus OS. It uses BlueZ D-Bus and Venus OS built-ins only.

It publishes voltage, current, DC power, SOC and temperature as a Venus D-Bus
battery monitor. It does not publish BMS control paths or charge/discharge
limits, and must never be selected as the DVCC-controlling BMS.

The monitor marks telemetry invalid after 15 seconds without a valid BLE frame,
sets `/Connected` to `0`, and reconnects automatically. It never keeps stale
SOC, current or power values visible as live data.

Battery temperature is published on `/Dc/0/Temperature`. Conservative default
alarms are included for LiFePO4 batteries: low-temperature warning/alarm at
8/3 °C and high-temperature warning/alarm at 45/50 °C, with 2 °C hysteresis.
The thresholds are configurable in `config`.

Temperature telemetry is protected against isolated BLE errors. Normal changes
of up to 5 °C are accepted immediately; a larger jump must appear in three
consistent samples before it is published. Alarm state changes also require
three consecutive samples. These defaults are configurable in `config`.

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

## Persistent Venus OS service

Copy the repository to:

```text
/data/apps/renogy-shunt300-venus-monitor
```

Create the local configuration and set the shunt's BLE address:

```sh
cd /data/apps/renogy-shunt300-venus-monitor
cp config.example config
vi config
```

Then install and start the supervised service:

```sh
chmod +x install-service.sh service/run service/log/run
./install-service.sh
```

The installer creates `/service/renogy-shunt-monitor` and adds an idempotent
entry to `/data/rc.local`, so Venus OS recreates the service after a reboot.
Logs are written to `/var/log/renogy-shunt-monitor/current`.

Check the service and its D-Bus values with:

```sh
svstat /service/renogy-shunt-monitor
dbus -y com.victronenergy.battery.renogy_shunt /Connected GetValue
dbus -y com.victronenergy.battery.renogy_shunt /Soc GetValue
dbus -y com.victronenergy.battery.renogy_shunt /Dc/0/Temperature GetValue
dbus -y com.victronenergy.battery.renogy_shunt /Alarms/LowTemperature GetValue
dbus -y com.victronenergy.battery.renogy_shunt /Alarms/HighTemperature GetValue
```

## Safety

This is a monitor, not a BMS. The shunt cannot provide cell voltages, FET
states, or safe charge and discharge limits. Do not use it for DVCC control.

## Validation

The parser tests can run without Bluetooth:

```sh
python3 -m unittest -v
```

## License

Apache-2.0. See `LICENSE`.
