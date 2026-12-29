"""The big screens without a real display. Needs python3-pygame and fonts-dejavu-core."""
import importlib.machinery
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

root = Path(__file__).parent.parent / "live/config/includes.chroot/usr/local"
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", OYUN_LIB=str(root / "lib/oyun-os"))
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("ekran", str(root / "bin/oyun-ekran"))
ekran = importlib.util.module_from_spec(importlib.util.spec_from_loader("ekran", loader))
loader.exec_module(ekran)
import wifi  # noqa: E402


class WifiList(unittest.TestCase):
    def test_reads_names_with_colons_and_keeps_the_best_signal(self):
        found = wifi.parse(" :40:WPA2:Ev\n :80:WPA2:Ev\n*:55:WPA2:Kafe\\: 2\n :90::Acik\n :70:WPA2:\n")
        self.assertEqual([n["name"] for n in found], ["Kafe: 2", "Acik", "Ev"])
        self.assertEqual([n["signal"] for n in found], [55, 90, 80])
        self.assertEqual([n["locked"] for n in found], [True, False, True])

    def test_password_never_appears_in_the_command(self):
        calls = []

        def run(command, **options):
            calls.append((command, options["input"]))
            return mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch("wifi.subprocess.run", run):
            self.assertEqual(wifi.connect("Ev", "gizli123"), "")
        self.assertFalse(any("gizli123" in " ".join(command) for command, _ in calls))
        self.assertIn("802-11-wireless-security.psk:gizli123\n", [text for _, text in calls])

    def test_a_password_that_is_too_short_is_refused_at_once(self):
        with mock.patch("wifi.subprocess.run") as run:
            self.assertEqual(wifi.connect("Ev", "kisa"), "Parola en az 8 karakter olmalı.")
        run.assert_not_called()


class OnScreenKeyboard(unittest.TestCase):
    def test_types_moves_and_finishes(self):
        board = ekran.Keyboard()
        board.press()
        board.move("right")
        board.press()
        self.assertEqual(board.text, "qw")
        for _ in range(3):
            board.move("down")
        self.assertEqual((board.row, board.column), (4, 0))
        board.press()
        self.assertEqual(board.page, "ABC")
        board.move("left")
        self.assertTrue(board.press())

    def test_every_page_has_four_rows_of_ten(self):
        for rows in ekran.KEYS.values():
            self.assertEqual([len(row) for row in rows], [10] * 4)

    def test_every_ascii_character_can_be_typed(self):
        keys = "".join("".join(rows) for rows in ekran.KEYS.values()) + " "
        self.assertEqual([chr(c) for c in range(32, 127) if chr(c) not in keys], [])


class Pages(unittest.TestCase):
    def setUp(self):
        self.screen = ekran.Screen()

    def play(self, *actions):
        steps = iter(actions)
        self.screen.actions = lambda: [next(steps)]

    def test_choose_and_back(self):
        self.play("down", "ok")
        self.assertEqual(self.screen.choose("Seç", ["a", "b"]), 1)
        self.play("back")
        self.assertIsNone(self.screen.choose("Seç", ["a", "b"]))

    def test_wifi_is_connected_with_the_gamepad_only(self):
        used = []
        network = {"name": "Ev", "signal": 80, "locked": True, "wpa3": False, "connected": False}
        self.play("ok", "ok", "right", "ok", "start", "ok")
        self.screen.wait = lambda _title, work: work()
        with mock.patch.multiple(wifi, has_card=lambda: True, scan=lambda: [network], saved=lambda _n: False,
                                 connect=lambda name, password, _wpa3: used.append((name, password)) or ""):
            ekran.wifi_page(self.screen)
        self.assertEqual(used, [("Ev", "qw")])

    def test_first_screen_is_skipped_when_a_gamepad_is_connected(self):
        self.screen.pads = {0: object()}
        self.screen.actions = lambda: self.fail("the screen was shown")
        ekran.gamepad(self.screen, True)

    def test_the_volume_follows_the_gamepad_and_stays_in_range(self):
        for start, keys, wanted in ((95, ["right", "right", "ok"], ["100%"]), (50, ["left", "back"], ["45%"]),
                                    (0, ["left", "ok"], [])):
            self.play(*keys)
            calls = []

            def run(command, **_options):
                calls.append(command)
                return mock.Mock(returncode=0, stdout=f"Volume: front-left: 1 / {start}% / 0 dB")
            with mock.patch("subprocess.run", run):
                ekran.sound_page(self.screen)
            self.assertEqual([c[-1] for c in calls if "set-sink-volume" in c], wanted)

    def test_pairing_help_names_no_brand(self):
        shown = " ".join(ekran.PAIRING_HELP)
        self.assertIn("alıcı", shown)
        self.assertNotRegex(shown, "Xbox|PlayStation")

    def test_power_off_can_be_cancelled(self):
        self.play("down", "down", "ok")
        with mock.patch("subprocess.run") as run:
            ekran.power_page(self.screen)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
