#!/usr/bin/env python3
"""Read-only Venus OS monitor for a Renogy Smart Shunt 300."""
import argparse
import sys

sys.path.insert(0, "/opt/victronenergy/dbus-systemcalc-py/ext/velib_python")

from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

from vedbus import VeDbusService
from renogy_shunt.bluez import BluezShuntClient
from renogy_shunt.parser import FrameAssembler, parse_live_frame


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--address", required=True, help="BLE MAC address of the Smart Shunt")
    parser.add_argument("--name", default="Renogy Smart Shunt 300")
    args = parser.parse_args()

    DBusGMainLoop(set_as_default=True)
    service = VeDbusService("com.victronenergy.battery.renogy_shunt", register=False)
    for path, value in {
        "/Mgmt/ProcessName": __file__, "/Mgmt/ProcessVersion": "1.0",
        "/Mgmt/Connection": "BLE Renogy Smart Shunt 300", "/DeviceInstance": 290,
        "/ProductId": 0xFFFF, "/ProductName": args.name, "/CustomName": args.name,
        "/Connected": 1, "/Voltage": None, "/Current": None, "/Soc": None,
        "/Temperature": None, "/Dc/0/Voltage": None, "/Dc/0/Current": None,
        "/Dc/0/Power": None,
    }.items():
        service.add_path(path, value)
    service.register()

    frames = FrameAssembler()
    def received(chunk):
        for frame in frames.feed(chunk):
            data = parse_live_frame(frame)
            if data:
                service["/Voltage"] = service["/Dc/0/Voltage"] = data["voltage"]
                service["/Current"] = service["/Dc/0/Current"] = data["current"]
                service["/Dc/0/Power"] = data["power"]
                service["/Soc"] = data["soc"]
                service["/Temperature"] = data["temperature"]

    BluezShuntClient(args.address, received).connect_and_subscribe()
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
