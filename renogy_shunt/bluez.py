"""Small synchronous BlueZ GATT client built from Venus OS built-ins only."""

from __future__ import annotations

import dbus
import dbus.mainloop.glib
import time
from gi.repository import GLib

BLUEZ = "org.bluez"
DEVICE_INTERFACE = "org.bluez.Device1"
ADAPTER_INTERFACE = "org.bluez.Adapter1"
GATT_CHARACTERISTIC = "org.bluez.GattCharacteristic1"
PROPERTIES = "org.freedesktop.DBus.Properties"
OBJECT_MANAGER = "org.freedesktop.DBus.ObjectManager"
NOTIFY_UUID = "0000c411-0000-1000-8000-00805f9b34fb"


def device_path(address: str, adapter: str = "hci0") -> str:
    return f"/org/bluez/{adapter}/dev_{address.upper().replace(':', '_')}"


class BluezShuntClient:
    """Connect to one shunt and deliver every C411 notification to a callback."""

    def __init__(self, address: str, callback, adapter: str = "hci0"):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SystemBus()
        self.address = address
        self.callback = callback
        self.path = device_path(address, adapter)
        self._characteristic_path: str | None = None
        self._signal = None

    def _find_notify_characteristic(self) -> str:
        objects = self.bus.get_object(BLUEZ, "/").GetManagedObjects(
            dbus_interface="org.freedesktop.DBus.ObjectManager"
        )
        for path, interfaces in objects.items():
            props = interfaces.get(GATT_CHARACTERISTIC)
            if props and str(props.get("UUID", "")).lower() == NOTIFY_UUID:
                # Limit the match to this connected device hierarchy.
                if str(path).startswith(self.path + "/"):
                    return str(path)
        raise RuntimeError(f"{NOTIFY_UUID} not discovered below {self.path}")

    def _device_is_known(self) -> bool:
        objects = self.bus.get_object(BLUEZ, "/").GetManagedObjects(
            dbus_interface=OBJECT_MANAGER
        )
        return dbus.ObjectPath(self.path) in objects and DEVICE_INTERFACE in objects[
            dbus.ObjectPath(self.path)
        ]

    def discover_device(self, timeout_seconds: int = 12) -> None:
        """Ask BlueZ to create/refresh the device object before connecting."""
        if self._device_is_known():
            return
        adapter_path = self.path.rsplit("/dev_", 1)[0]
        adapter = self.bus.get_object(BLUEZ, adapter_path)
        adapter.StartDiscovery(dbus_interface=ADAPTER_INTERFACE)
        loop = GLib.MainLoop()

        def appeared(path, interfaces):
            if str(path) == self.path and DEVICE_INTERFACE in interfaces:
                loop.quit()

        receiver = self.bus.add_signal_receiver(
            appeared,
            dbus_interface=OBJECT_MANAGER,
            signal_name="InterfacesAdded",
        )
        GLib.timeout_add_seconds(timeout_seconds, loop.quit)
        try:
            loop.run()
        finally:
            receiver.remove()
            try:
                adapter.StopDiscovery(dbus_interface=ADAPTER_INTERFACE)
            except dbus.DBusException:
                pass
        if not self._device_is_known():
            raise RuntimeError(
                f"Bluetooth device {self.address} was not discovered within "
                f"{timeout_seconds}s; confirm it is powered and nearby."
            )

    def wait_for_services(self, timeout_seconds: float = 15.0) -> None:
        """Wait for BlueZ to complete GATT service discovery after Connect."""
        device = self.bus.get_object(BLUEZ, self.path)
        properties = dbus.Interface(device, PROPERTIES)
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            try:
                if bool(properties.Get(DEVICE_INTERFACE, "ServicesResolved")):
                    return
            except dbus.DBusException:
                pass
            time.sleep(0.25)
        raise RuntimeError(
            f"GATT services for {self.address} were not resolved within "
            f"{timeout_seconds}s"
        )

    def connect_and_subscribe(self) -> None:
        self.discover_device()
        device = self.bus.get_object(BLUEZ, self.path)
        device.Connect(dbus_interface=DEVICE_INTERFACE)
        self.wait_for_services()
        self._characteristic_path = self._find_notify_characteristic()
        characteristic = self.bus.get_object(BLUEZ, self._characteristic_path)
        self._signal = self.bus.add_signal_receiver(
            self._properties_changed,
            dbus_interface=PROPERTIES,
            signal_name="PropertiesChanged",
            path=self._characteristic_path,
        )
        characteristic.StartNotify(dbus_interface=GATT_CHARACTERISTIC)

    def _properties_changed(self, interface, changed, _invalidated) -> None:
        if interface != GATT_CHARACTERISTIC or "Value" not in changed:
            return
        self.callback(bytes(changed["Value"]))

    def close(self) -> None:
        if self._characteristic_path:
            try:
                self.bus.get_object(BLUEZ, self._characteristic_path).StopNotify(
                    dbus_interface=GATT_CHARACTERISTIC
                )
            except dbus.DBusException:
                pass
        if self._signal is not None:
            try:
                self._signal.remove()
            except Exception:
                pass
            self._signal = None
        self._characteristic_path = None
        try:
            self.bus.get_object(BLUEZ, self.path).Disconnect(dbus_interface=DEVICE_INTERFACE)
        except dbus.DBusException:
            pass

    @staticmethod
    def run(seconds: float | None = None) -> GLib.MainLoop:
        loop = GLib.MainLoop()
        if seconds is not None:
            GLib.timeout_add(int(seconds * 1000), loop.quit)
        return loop
