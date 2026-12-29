"""Pairs simulated Bluetooth devices. Needs python3-dbusmock."""
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

import dbus
import dbus.mainloop.glib
import dbusmock
from gi.repository import GLib

sys.path.insert(0, str(Path(__file__).parent.parent / "live/config/includes.chroot/usr/local/lib/oyun-os"))
import gamepad_bt  # noqa: E402

dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
MOCK = "org.bluez.Mock"


class GamepadKind(unittest.TestCase):
    def test_a_switched_off_bluetooth_is_switched_on_first(self):
        with mock.patch("gamepad_bt.subprocess.run") as run:
            gamepad_bt.unblock()
        self.assertEqual(run.call_args[0][0][-3:], ["rfkill", "unblock", "bluetooth"])
        with mock.patch("gamepad_bt.subprocess.run", side_effect=OSError):
            gamepad_bt.unblock()

    def test_only_gamepads_and_joysticks_count(self):
        self.assertTrue(gamepad_bt.is_gamepad({"Icon": "input-gaming"}))
        self.assertTrue(gamepad_bt.is_gamepad({"Class": 0x002508}))
        self.assertTrue(gamepad_bt.is_gamepad({"Appearance": 0x03C4}))
        for other in ({}, {"Icon": "phone"}, {"Class": 0x002540}, {"Class": 0x5A020C}, {"Appearance": 0x03C1}):
            self.assertFalse(gamepad_bt.is_gamepad(other), other)


class NoBluetoothService(unittest.TestCase):
    def test_never_waits_for_a_service_that_does_not_run(self):
        # Asking for org.bluez would start it, which blocks for 25 seconds without an adapter.
        class Bus:
            def name_has_owner(self, _name):
                return False

            def get_object(self, *_names):
                raise AssertionError("waited for BlueZ")
        pairing = gamepad_bt.Pairing(Bus())
        pairing.step(0)
        self.assertEqual(pairing.state, "yok")
        pairing.stop()


class PairingTest(dbusmock.DBusTestCase):
    @classmethod
    def setUpClass(cls):
        cls.start_system_bus()

    def setUp(self):
        self.bus = self.get_dbus(system_bus=True)
        self.server, self.bluez = self.spawn_server_template("bluez5", {})
        self.mock = dbus.Interface(self.bluez, MOCK)

    def tearDown(self):
        self.server.terminate()
        self.server.wait()

    def adapter(self):
        self.mock.AddAdapter("hci0", "los")

    def device(self, address, name, icon):
        path = self.mock.AddDevice("hci0", address, name)
        remote = self.bus.get_object("org.bluez", path)
        remote.UpdateProperties("org.bluez.Device1", {
            "Icon": dbus.String(icon), "RSSI": dbus.Int16(-50)}, dbus_interface=dbusmock.MOCK_IFACE)
        return path

    def get(self, path, interface, name):
        remote = self.bus.get_object("org.bluez", path)
        return remote.Get(interface, name, dbus_interface=gamepad_bt.PROPERTIES)

    def run_until(self, pairing, state, seconds=8):
        end = time.time() + seconds
        while time.time() < end and pairing.state != state:
            pairing.step(time.time())
            while GLib.MainContext.default().iteration(False):
                pass
            time.sleep(0.05)
        self.assertEqual(pairing.state, state)

    def test_says_when_there_is_no_adapter(self):
        pairing = gamepad_bt.Pairing(self.bus)
        pairing.step(0)
        self.assertEqual(pairing.state, "yok")

    def test_connects_a_gamepad_without_any_input(self):
        self.adapter()
        pad = self.device("11:22:33:44:55:66", "Deneme Pad", "input-gaming")
        # The simulated Connect only sends a signal and leaves the property as it was.
        connected = []
        self.bus.add_signal_receiver(
            lambda _i, changed, _old, path: connected.append(path) if changed.get("Connected") else None,
            "PropertiesChanged", gamepad_bt.PROPERTIES, path_keyword="path")
        pairing = gamepad_bt.Pairing(self.bus)
        self.run_until(pairing, "baglandi")
        self.assertEqual(pairing.name, "Deneme Pad")
        self.assertEqual(connected, [pad])
        for name in ("Paired", "Trusted"):
            self.assertTrue(self.get(pad, gamepad_bt.DEVICE, name), name)
        pairing.stop()

    def test_never_pairs_other_devices(self):
        self.adapter()
        phone = self.device("AA:BB:CC:DD:EE:FF", "Telefon", "phone")
        pairing = gamepad_bt.Pairing(self.bus)
        self.run_until(pairing, "ariyor")
        for _ in range(5):
            pairing.step(time.time())
        self.assertFalse(self.get(phone, gamepad_bt.DEVICE, "Paired"))
        with self.assertRaises(gamepad_bt.Rejected):
            pairing.agent.check(phone)
        pairing.stop()

    def test_pairing_is_possible_only_while_searching(self):
        self.adapter()
        adapter = "/org/bluez/hci0"
        pairing = gamepad_bt.Pairing(self.bus)
        self.run_until(pairing, "ariyor")
        self.assertTrue(self.get(adapter, gamepad_bt.ADAPTER, "Pairable"))
        pairing.stop()
        self.assertFalse(self.get(adapter, gamepad_bt.ADAPTER, "Pairable"))


if __name__ == "__main__":
    unittest.main()
