"""LOS's own menu without a real display. Needs python3-pygame and fonts-dejavu-core."""
import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

chroot = Path(__file__).parent.parent / "live/config/includes.chroot"
root = chroot / "usr/local"
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", OYUN_LIB=str(root / "lib/oyun-os"))
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("ekran", str(root / "bin/oyun-ekran"))
ekran = importlib.util.module_from_spec(importlib.util.spec_from_loader("ekran", loader))
loader.exec_module(ekran)
import durum  # noqa: E402
import menu  # noqa: E402
import oyunlar  # noqa: E402

SYSTEMS = chroot / "etc/skel/ES-DE/custom_systems/es_systems.xml"


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)

    def rom(self, name, text=""):
        path = self.path / "ROMs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def library(self):
        return oyunlar.Library(self.path / "ROMs", self.path / "kayit/oyunlar.json", SYSTEMS)


class Games(Folder):
    def test_finds_games_of_the_five_consoles_only(self):
        for name in ("snes/Uzay (Europe) [!].sfc", "nes/Kale.nes", "gba/alt/Orman.gba", "snes/oku.txt",
                     "snes/._Uzay.sfc", "wii/Baska.iso"):
            self.rom(name)
        self.assertEqual([(g.title, g.console) for g in self.library().games],
                         [("Kale", "NES"), ("Orman", "GBA"), ("Uzay", "SNES")])

    def test_a_game_with_several_files_is_shown_once(self):
        self.rom("psx/Yaris (Disc 1).cue", 'FILE "Yaris (Disc 1).bin" BINARY')
        self.rom("psx/Yaris (Disc 2).cue")
        self.rom("psx/Yaris.m3u", "Yaris (Disc 1).cue\nYaris (Disc 2).cue\n")
        self.rom("megadrive/Kule.cue", 'FILE "Kule.bin" BINARY')
        self.rom("megadrive/Kule.bin")
        self.assertEqual([g.path.name for g in self.library().games], ["Kule.cue", "Yaris.m3u"])

    def test_disc_numbers_stay_in_the_title(self):
        self.assertEqual(oyunlar.title_of("Yaris (Europe) (Disc 2)"), "Yaris (Disc 2)")
        self.assertEqual(oyunlar.title_of("(Demo)"), "(Demo)")

    def test_no_game_partition_means_no_games(self):
        self.assertEqual(self.library().games, [])

    def test_the_command_names_the_core_and_the_game(self):
        path = self.rom("snes/Uzay $(kapat); 100%.sfc")
        command = self.library().games[0].command
        self.assertEqual(command, ["retroarch", "-L", "/usr/lib/x86_64-linux-gnu/libretro/snes9x_libretro.so", str(path)])


class History(Folder):
    def test_play_time_and_favourites_survive_a_restart(self):
        self.rom("nes/Kale.nes")
        self.rom("nes/Orman.nes")
        library = self.library()
        library.played(library.games[1], 200)
        library.played(library.games[1], 100)
        library.toggle_favourite(library.games[0])
        library = self.library()
        self.assertEqual([g.title for g in library.recent()], ["Orman"])
        self.assertEqual(library.recent()[0].seconds, 300)
        self.assertEqual([g.title for g in library.favourites()], ["Kale"])

    def test_the_last_game_comes_first(self):
        for name in ("a", "b", "c"):
            self.rom(f"nes/{name}.nes")
        library = self.library()
        for number, game in enumerate(library.games):
            with mock.patch("oyunlar.time.time", return_value=1000 + number):
                library.played(game, 60)
        self.assertEqual([g.title for g in library.recent()], ["c", "b", "a"])

    def test_a_damaged_history_does_not_stop_the_menu(self):
        self.rom("nes/Kale.nes")
        for text in ("{yarım", "[]", '{"nes/Kale.nes": 5}', '{"nes/Kale.nes": {"son": "x"}}'):
            (self.path / "kayit").mkdir(exist_ok=True)
            (self.path / "kayit/oyunlar.json").write_text(text, encoding="utf-8")
            library = self.library()
            self.assertEqual((len(library.games), library.recent()), (1, []))
            library.played(library.games[0], 60)
            self.assertEqual(len(self.library().recent()), 1)

    def test_a_missing_game_keeps_its_history(self):
        path = self.rom("nes/Kale.nes")
        library = self.library()
        library.played(library.games[0], 60)
        path.unlink()
        library = self.library()
        self.assertEqual(library.recent(), [])
        library.save()
        self.assertIn("nes/Kale.nes", json.loads((self.path / "kayit/oyunlar.json").read_text(encoding="utf-8")))

    def test_times_are_readable(self):
        self.assertEqual([oyunlar.duration(s) for s in (20, 60, 3600, 12000)],
                         ["1 dakikadan az", "1 dk", "1 sa", "3 sa 20 dk"])
        now = time.mktime((2026, 12, 29, 1, 0, 0, 0, 0, -1))
        self.assertEqual([oyunlar.day(now - hours * 3600, now) for hours in (0, 2, 50, 24 * 30)],
                         ["Bugün", "Dün", "3 gün önce", "29.11.2026"])
        self.assertEqual(oyunlar.day(now + 90000, now), "Bugün")


class Status(Folder):
    def file(self, name, text):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_battery(self):
        self.assertIsNone(durum.battery(self.path))
        self.file("class/power_supply/AC/type", "Mains\n")
        self.file("class/power_supply/hidpad/type", "Battery\n")
        self.file("class/power_supply/hidpad/scope", "Device\n")
        self.file("class/power_supply/hidpad/capacity", "5\n")
        self.assertIsNone(durum.battery(self.path))
        self.file("class/power_supply/BAT0/type", "Battery\n")
        self.file("class/power_supply/BAT0/capacity", "82\n")
        self.file("class/power_supply/BAT0/status", "Charging\n")
        self.assertEqual(durum.battery(self.path), (82, True))

    def test_wifi(self):
        self.assertIsNone(durum.wifi(self.path))
        self.file("class/net/wlan0/wireless/x", "")
        self.file("class/net/wlan0/operstate", "down\n")
        self.assertFalse(durum.wifi(self.path))
        self.file("class/net/wlan0/operstate", "up\n")
        self.assertTrue(durum.wifi(self.path))

    def test_brightness_never_goes_dark(self):
        self.assertIsNone(durum.brightness(self.path))
        self.file("class/backlight/intel/brightness", "550\n")
        self.file("class/backlight/intel/max_brightness", "1000\n")
        self.assertEqual(durum.brightness(self.path), 55)
        with mock.patch("durum.subprocess.run") as run:
            self.assertEqual(durum.set_brightness(0, self.path), 5)
        self.assertEqual(run.call_args.kwargs["input"], "50")


class HeldDirection(unittest.TestCase):
    def test_a_held_direction_repeats_until_it_is_released(self):
        screen = ekran.Screen()
        screen.hold("right", 10.0)
        self.assertIsNone(screen.repeat(10.2))
        self.assertEqual(screen.repeat(10.5), "right")
        self.assertIsNone(screen.repeat(10.52))
        self.assertEqual(screen.repeat(10.65), "right")
        screen.release("right")
        self.assertIsNone(screen.repeat(12))


class Stop(Exception):
    pass


class HomeScreen(Folder):
    def setUp(self):
        super().setUp()
        self.screen = ekran.Screen()
        self.screen.pads = {0: object()}
        self.opened = []
        self.started = []

    def pages(self):
        return {name: (lambda _screen, name=name: self.opened.append(name)) for name in
                ("gamepad", "wifi", "ses", "oyun", "kapat")}

    def play(self, *actions, status=0, seconds=60):
        """Runs the menu with these presses and returns it."""
        steps = iter(actions)

        def press():
            try:
                return [next(steps)]
            except StopIteration:
                raise Stop from None
        self.screen.actions = press
        home = menu.Menu(self.screen, self.library(), self.pages())
        home.start = lambda command: self.started.append(command[-1].replace("\\", "/").split("/")[-1]) or (status, seconds)
        with mock.patch.multiple(durum, volume=lambda: 50, set_volume=lambda v: v, brightness=lambda: None,
                                 battery=lambda: (82, False), wifi=lambda: True), self.assertRaises(Stop):
            home.run()
        return home

    def some_games(self):
        for name in ("nes/Ada.nes", "nes/Bora.nes", "snes/Cem.sfc"):
            self.rom(name)

    def test_a_game_starts_and_comes_first_afterwards(self):
        self.some_games()
        home = self.play("right", "ok", "ok")
        self.assertEqual(self.started, ["Bora.nes", "Bora.nes"])
        self.assertEqual((home.tab, home.library.recent()[0].seconds), ("Son oynananlar", 120))

    def test_a_game_that_fails_at_once_is_reported_and_not_counted(self):
        self.some_games()
        with mock.patch.object(self.screen, "message") as message:
            home = self.play("ok", status=1, seconds=1)
        self.assertIn("açılamadı", message.call_args.args[1][0])
        self.assertEqual(home.library.recent(), [])

    def test_consoles_filter_the_games(self):
        self.some_games()
        home = self.play("rb", "rb", "ok")
        self.assertEqual((home.tab, self.started), ("SNES", ["Cem.sfc"]))

    def test_tabs_can_be_reached_with_the_directions(self):
        self.some_games()
        home = self.play("down", "right", "up", "ok")
        self.assertEqual((home.tab, self.started), ("NES", ["Ada.nes"]))

    def test_the_left_menu_opens_every_page(self):
        self.some_games()
        downs = {"oyun": 3, "gamepad": 4, "wifi": 5, "kapat": 7}
        for name, count in downs.items():
            self.opened.clear()
            self.play("start", *["down"] * count, "ok")
            self.assertEqual(self.opened, [name])

    def test_films_open_from_the_left_menu(self):
        self.some_games()
        films = ("start", "down", "down", "ok")
        with mock.patch("menu.gonder.address", return_value="192.168.1.5"):
            home = self.play(*films)
        self.assertEqual((self.started, home.library.recent()), (["oyun-izle"], []))
        for address, status, text in ((None, 0, "bağlı değil"), ("192.168.1.5", 1, "kapandı")):
            self.started.clear()
            with mock.patch("menu.gonder.address", return_value=address), \
                    mock.patch.object(self.screen, "message") as message:
                self.play(*films, status=status)
            self.assertIn(text, message.call_args.args[1][0])
            self.assertEqual(self.started, [] if address is None else ["oyun-izle"])

    def test_the_library_shows_all_games_in_a_grid(self):
        self.some_games()
        home = self.play("start", "down", "ok", "right", "right", "ok")
        self.assertTrue(home.grid)
        self.assertEqual(self.started, ["Cem.sfc"])
        self.assertFalse(self.play("start", "down", "ok", "back").grid)

    def test_quick_settings_change_the_volume(self):
        self.some_games()
        with mock.patch.object(menu.Menu, "sound", autospec=True) as sound:
            self.play("select", "right", "left", "back", "ok")
        self.assertEqual([call.args[1] for call in sound.call_args_list], [5, -5])
        self.assertEqual(self.started, ["Ada.nes"])

    def test_an_open_panel_dims_the_games_but_does_not_hide_them(self):
        self.some_games()
        self.screen.resize(ekran.pygame.Surface((1920, 1080)))
        self.play("right")
        before = sum(sum(self.screen.window.get_at((x, 500))[:3]) for x in range(700, 1200))
        self.play("select")
        after = sum(sum(self.screen.window.get_at((x, 500))[:3]) for x in range(700, 1200))
        self.assertGreater(after, 0)
        self.assertLess(after, before)

    def test_a_press_and_release_read_together_do_not_scroll_for_ever(self):
        pygame = ekran.pygame
        screen = ekran.Screen()
        pygame.event.clear()
        for kind in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP):
            pygame.event.post(pygame.event.Event(kind, button=12, instance_id=0))
        self.assertEqual(screen.actions(), ["down"])
        with mock.patch.object(ekran.time, "monotonic", lambda: time.time() + 1e6):
            self.assertEqual(screen.actions(), [])

    def test_favourites_get_their_own_tab(self):
        self.some_games()
        home = self.play("right", "y")
        self.assertIn("Favoriler", home.tabs())
        home = self.play("lb")
        self.assertEqual([g.title for g in home.shown()], ["Bora"])

    def test_without_games_it_explains_how_to_add_them(self):
        self.play("left", "right", "up", "down", "y", "rb", "ok")
        self.assertEqual((self.opened, self.started), (["oyun"], []))

    def test_every_view_draws_on_small_and_large_screens(self):
        self.some_games()
        self.rom("nes/" + "Çok uzun bir oyun adı " * 8 + ".nes")
        for size in ((1024, 768), (1366, 768), (1920, 1080), (3840, 2160)):
            self.screen.resize(ekran.pygame.Surface(size))
            self.play("right", "down", "up", "start", "down", "back", "select", "down", "back", "start", "down", "ok", "down")

    def test_the_screen_goes_dark_when_nobody_plays_and_one_press_only_wakes_it(self):
        self.some_games()
        now = [0]

        def later():
            now[0] += menu.IDLE + 1
            return []
        steps = iter([later, lambda: [], lambda: ["ok"], lambda: ["ok"]])
        home = menu.Menu(self.screen, self.library(), self.pages())
        home.start = lambda command: self.started.append(command[-1]) or (0, 60)

        def press():
            try:
                return next(steps)()
            except StopIteration:
                raise Stop from None
        self.screen.actions = press
        with mock.patch("menu.time.monotonic", lambda: now[0]), self.assertRaises(Stop):
            home.run()
        self.assertEqual(len(self.started), 1)


if __name__ == "__main__":
    unittest.main()
