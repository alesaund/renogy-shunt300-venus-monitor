#!/usr/bin/env python3
"""Read-only Venus OS monitor for a Renogy Smart Shunt 300."""

import argparse
import datetime
import sys
import time

sys.path.insert(0, "/opt/victronenergy/dbus-systemcalc-py/ext/velib_python")

from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
from vedbus import VeDbusService

from renogy_shunt.alarms import AlarmDebouncer, high_temperature_alarm, low_temperature_alarm
from renogy_shunt.bluez import BluezShuntClient
from renogy_shunt.parser import FrameAssembler, parse_live_frame
from renogy_shunt.temperature import TemperatureFilter


def log(message):
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    print(f"{stamp} {message}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--address", required=True, help="BLE MAC address of the Smart Shunt")
    parser.add_argument("--name", default="Renogy Smart Shunt 300")
    parser.add_argument("--stale-seconds", type=float, default=15.0)
    parser.add_argument("--retry-seconds", type=float, default=10.0)
    parser.add_argument("--low-temperature-warning", type=float, default=8.0)
    parser.add_argument("--low-temperature-alarm", type=float, default=3.0)
    parser.add_argument("--high-temperature-warning", type=float, default=45.0)
    parser.add_argument("--high-temperature-alarm", type=float, default=50.0)
    parser.add_argument("--temperature-hysteresis", type=float, default=2.0)
    parser.add_argument("--temperature-confirm-samples", type=int, default=3)
    parser.add_argument("--temperature-jump-threshold", type=float, default=5.0)
    parser.add_argument("--temperature-candidate-tolerance", type=float, default=2.0)
    parser.add_argument("--alarm-confirm-samples", type=int, default=3)
    args = parser.parse_args()

    DBusGMainLoop(set_as_default=True)
    service = VeDbusService("com.victronenergy.battery.renogy_shunt", register=False)
    for path, value in {
        "/Mgmt/ProcessName": __file__,
        "/Mgmt/ProcessVersion": "1.2.1",
        "/Mgmt/Connection": "BLE Renogy Smart Shunt 300",
        "/DeviceInstance": 290,
        "/ProductId": 0xFFFF,
        "/ProductName": args.name,
        "/CustomName": args.name,
        "/Connected": 0,
        "/Voltage": None,
        "/Current": None,
        "/Soc": None,
        "/Temperature": None,
        "/Dc/0/Voltage": None,
        "/Dc/0/Current": None,
        "/Dc/0/Power": None,
        "/Dc/0/Temperature": None,
        "/Settings/HasTemperature": 1,
        "/Alarms/LowTemperature": 0,
        "/Alarms/HighTemperature": 0,
    }.items():
        service.add_path(path, value)
    service.register()

    frames = FrameAssembler()
    client = None
    last_valid_frame = None
    last_connect_attempt = 0.0
    last_telemetry_log = 0.0
    temperature_filter = TemperatureFilter(
        confirmation_samples=args.temperature_confirm_samples,
        jump_threshold=args.temperature_jump_threshold,
        candidate_tolerance=args.temperature_candidate_tolerance,
    )
    low_alarm_debouncer = AlarmDebouncer(args.alarm_confirm_samples)
    high_alarm_debouncer = AlarmDebouncer(args.alarm_confirm_samples)

    def invalidate(reason):
        nonlocal client, last_valid_frame
        service["/Connected"] = 0
        for path in (
            "/Voltage",
            "/Current",
            "/Soc",
            "/Temperature",
            "/Dc/0/Voltage",
            "/Dc/0/Current",
            "/Dc/0/Power",
            "/Dc/0/Temperature",
        ):
            service[path] = None
        service["/Alarms/LowTemperature"] = 0
        service["/Alarms/HighTemperature"] = 0
        temperature_filter.reset()
        low_alarm_debouncer.reset()
        high_alarm_debouncer.reset()
        log(reason)
        if client is not None:
            client.close()
            client = None
        last_valid_frame = None

    def received(chunk):
        nonlocal last_valid_frame, last_telemetry_log
        for frame in frames.feed(chunk):
            data = parse_live_frame(frame)
            if not data:
                continue
            last_valid_frame = time.monotonic()
            service["/Voltage"] = service["/Dc/0/Voltage"] = data["voltage"]
            service["/Current"] = service["/Dc/0/Current"] = data["current"]
            service["/Dc/0/Power"] = data["power"]
            service["/Soc"] = data["soc"]
            temperature, temperature_event = temperature_filter.update(data["temperature"])
            if temperature_event:
                log(temperature_event)
            service["/Temperature"] = service["/Dc/0/Temperature"] = temperature
            if temperature is None:
                service["/Alarms/LowTemperature"] = 0
                service["/Alarms/HighTemperature"] = 0
                low_alarm_debouncer.reset()
                high_alarm_debouncer.reset()
            else:
                requested_low_alarm = low_temperature_alarm(
                    temperature,
                    low_alarm_debouncer.state,
                    warning=args.low_temperature_warning,
                    alarm=args.low_temperature_alarm,
                    hysteresis=args.temperature_hysteresis,
                )
                requested_high_alarm = high_temperature_alarm(
                    temperature,
                    high_alarm_debouncer.state,
                    warning=args.high_temperature_warning,
                    alarm=args.high_temperature_alarm,
                    hysteresis=args.temperature_hysteresis,
                )
                service["/Alarms/LowTemperature"] = low_alarm_debouncer.update(
                    requested_low_alarm
                )
                service["/Alarms/HighTemperature"] = high_alarm_debouncer.update(
                    requested_high_alarm
                )
            if not service["/Connected"]:
                service["/Connected"] = 1
                log("receiving valid BLE telemetry")
            if last_valid_frame - last_telemetry_log >= 60.0:
                log(
                    "telemetry voltage={voltage:.3f}V current={current:.3f}A "
                    "power={power:.2f}W soc={soc} temperature={temperature}".format(
                        **data
                    )
                )
                last_telemetry_log = last_valid_frame

    def maintain_connection():
        nonlocal client, last_connect_attempt, last_valid_frame
        now = time.monotonic()
        if last_valid_frame is not None and now - last_valid_frame > args.stale_seconds:
            invalidate(
                f"BLE telemetry stale for {now - last_valid_frame:.1f}s; reconnecting"
            )
        if client is None and now - last_connect_attempt >= args.retry_seconds:
            last_connect_attempt = now
            try:
                log(f"connecting to {args.address}")
                client = BluezShuntClient(args.address, received)
                client.connect_and_subscribe()
                last_valid_frame = time.monotonic()
                log("BLE notification subscription active; waiting for telemetry")
            except Exception as exc:
                log(f"BLE connection failed: {type(exc).__name__}: {exc}")
                if client is not None:
                    client.close()
                    client = None
        return True

    GLib.timeout_add_seconds(2, maintain_connection)
    maintain_connection()
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
