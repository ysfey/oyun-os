"""Finds, pairs and connects Bluetooth gamepads. Only gamepads, never other devices.

Pairing is possible only while a Pairing object is active.
"""
import subprocess

import dbus
import dbus.service

BLUEZ = "org.bluez"
ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
AGENT = "org.bluez.Agent1"
PROPERTIES = "org.freedesktop.DBus.Properties"
OBJECTS = "org.freedesktop.DBus.ObjectManager"
AGENT_PATH = "/org/oyunos/agent"


def is_gamepad(device):
    """True when the device says it is a gamepad or joystick."""
    if device.get("Icon") == "input-gaming":
        return True
    if int(device.get("Appearance", 0)) in (0x03C3, 0x03C4):
        return True
    kind = int(device.get("Class", 0))
    # Major class "peripheral", minor class joystick (1) or gamepad (2).
    return (kind >> 8) & 0x1F == 5 and (kind >> 2) & 0x0F in (1, 2)


def unblock():
    """Some laptops start with Bluetooth switched off, and BlueZ cannot change that."""
    try:
        subprocess.run(["sudo", "-n", "rfkill", "unblock", "bluetooth"], check=False, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as error:
        print("bluetooth:", error, flush=True)


class Rejected(dbus.DBusException):
    _dbus_error_name = "org.bluez.Error.Rejected"


class Agent(dbus.service.Object):
    """Answers BlueZ's questions: yes for the gamepad being paired, else no."""

    def __init__(self, bus, allowed):
        super().__init__(bus, AGENT_PATH)
        self.allowed = allowed

    def check(self, device):
        if not self.allowed(str(device)):
            raise Rejected("not a gamepad that is being added")

    @dbus.service.method(AGENT, in_signature="", out_signature="")
    def Release(self):
        pass

    @dbus.service.method(AGENT, in_signature="", out_signature="")
    def Cancel(self):
        pass

    @dbus.service.method(AGENT, in_signature="o", out_signature="")
    def RequestAuthorization(self, device):
        self.check(device)

    @dbus.service.method(AGENT, in_signature="ou", out_signature="")
    def RequestConfirmation(self, device, _passkey):
        self.check(device)

    @dbus.service.method(AGENT, in_signature="os", out_signature="")
    def AuthorizeService(self, device, _uuid):
        self.check(device)

    @dbus.service.method(AGENT, in_signature="o", out_signature="s")
    def RequestPinCode(self, device):
        self.check(device)
        return "0000"


class Pairing:
    """Call step() often. `state` is one of:

    yok (no adapter), ariyor, baglaniyor, baglandi, hata
    """

    def __init__(self, bus):
        self.bus = bus
        self.state = "yok"
        self.name = ""
        self.adapter = None
        self.agent = None
        self.current = None
        self.failed = {}
        self.busy = False

    # --- BlueZ helpers -------------------------------------------------------
    def objects(self):
        root = dbus.Interface(self.bus.get_object(BLUEZ, "/"), OBJECTS)
        return root.GetManagedObjects()

    def set(self, path, interface, name, value):
        dbus.Interface(self.bus.get_object(BLUEZ, path), PROPERTIES).Set(interface, name, value)

    def start(self):
        try:
            self.adapter = next((p for p, i in self.objects().items() if ADAPTER in i), None)
            if self.adapter is None:
                return
            unblock()
            self.set(self.adapter, ADAPTER, "Powered", dbus.Boolean(True))
            if self.agent is None:
                self.agent = Agent(self.bus, lambda path: path == self.current)
            manager = dbus.Interface(self.bus.get_object(BLUEZ, "/org/bluez"), "org.bluez.AgentManager1")
            manager.RegisterAgent(AGENT_PATH, "NoInputNoOutput")
            manager.RequestDefaultAgent(AGENT_PATH)
            self.set(self.adapter, ADAPTER, "Pairable", dbus.Boolean(True))
            self.discover(True)
            self.state = "ariyor"
        except dbus.DBusException as error:
            print("bluetooth:", error, flush=True)
            self.adapter = None
            self.state = "yok"

    def discover(self, on):
        adapter = dbus.Interface(self.bus.get_object(BLUEZ, self.adapter), ADAPTER)
        try:
            adapter.StartDiscovery() if on else adapter.StopDiscovery()
        except dbus.DBusException as error:
            print("bluetooth:", error, flush=True)

    def stop(self):
        """Ends the search. Nothing can pair with the console afterwards."""
        if self.adapter is None:
            return
        self.discover(False)
        try:
            self.set(self.adapter, ADAPTER, "Pairable", dbus.Boolean(False))
            manager = dbus.Interface(self.bus.get_object(BLUEZ, "/org/bluez"), "org.bluez.AgentManager1")
            manager.UnregisterAgent(AGENT_PATH)
        except dbus.DBusException as error:
            print("bluetooth:", error, flush=True)
        if self.agent is not None:
            self.agent.remove_from_connection()
            self.agent = None
        self.adapter = None
        self.state = "yok"

    # --- Search --------------------------------------------------------------
    def step(self, now):
        """Looks for a gamepad and starts connecting it. `now` is in seconds."""
        if not self.bus.name_has_owner(BLUEZ):
            # Calling it would try to start it, which blocks the screen for 25 s
            # on a computer without Bluetooth.
            self.adapter = None
            self.state = "yok"
            return
        if self.adapter is None:
            self.start()
            return
        if self.busy:
            return
        try:
            objects = self.objects()
        except dbus.DBusException:
            self.adapter = None
            self.state = "yok"
            return
        for path, interfaces in objects.items():
            device = interfaces.get(DEVICE)
            if device is None or not is_gamepad(device):
                continue
            if device.get("Connected") and device.get("Paired"):
                continue
            # Known devices that are out of range have no signal strength.
            if "RSSI" not in device or now < self.failed.get(path, 0):
                continue
            self.connect(path, device, now)
            return

    def connect(self, path, device, now):
        self.busy = True
        self.current = str(path)
        self.name = str(device.get("Alias", "Gamepad"))
        self.state = "baglaniyor"
        # Many adapters connect badly while they still search.
        self.discover(False)
        remote = dbus.Interface(self.bus.get_object(BLUEZ, path), DEVICE)

        def failed(error):
            print("bluetooth:", self.name, error, flush=True)
            self.failed[path] = now + 30
            self.state = "hata"
            self.finish()

        def connected():
            self.state = "baglandi"
            self.finish()

        def paired():
            try:
                # Trusted gamepads may connect by themselves from now on.
                self.set(path, DEVICE, "Trusted", dbus.Boolean(True))
            except dbus.DBusException as error:
                failed(error)
                return
            remote.Connect(reply_handler=connected, error_handler=failed, timeout=30)

        if device.get("Paired"):
            paired()
        else:
            remote.Pair(reply_handler=paired, error_handler=failed, timeout=40)

    def finish(self):
        self.current = None
        self.busy = False
        if self.adapter is not None:
            self.discover(True)
