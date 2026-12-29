"""Sending games over the network, choosing the screen, and the installer's screens."""
import http.client
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent))
from test_ekran import ekran  # noqa: E402
import gonder  # noqa: E402
import kurulum  # noqa: E402

SYSTEMS = [("nes", {".nes", ".zip"}, "x"), ("psx", {".cue", ".chd"}, "x")]


class Receiving(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.games = Path(folder.name)
        patch = mock.patch("gonder.os.path.ismount", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.receiver = gonder.Receiver(self.games, SYSTEMS)
        self.server = gonder.Server(self.receiver, port=0, firewall=False)
        self.server.__enter__()
        self.addCleanup(self.server.__exit__)

    def ask(self, method, path, body=None, code=None):
        line = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=10)
        self.addCleanup(line.close)
        line.request(method, path, body, {"X-Kod": self.receiver.code if code is None else code})
        answer = line.getresponse()
        return answer.status, answer.read()

    def files(self):
        return sorted(p.relative_to(self.games).as_posix() for p in self.games.rglob("*") if p.is_file())

    def test_a_game_arrives_complete(self):
        data = os.urandom(3 * 1024 * 1024 + 5)
        self.assertEqual(self.ask("PUT", "/yukle/nes/" + quote("Şeker Oyunu (TR).nes"), data)[0], 201)
        self.assertEqual((self.games / "ROMs/nes/Şeker Oyunu (TR).nes").read_bytes(), data)
        self.assertEqual(self.receiver.done, ["Şeker Oyunu (TR).nes"])
        self.assertIsNone(self.receiver.current)

    def test_parts_of_a_disc_and_the_bios_find_their_folder(self):
        self.assertEqual(self.ask("PUT", "/yukle/psx/a.bin", b"1")[0], 201)
        self.assertEqual(self.ask("PUT", "/yukle/bios/scph5501.bin", b"1")[0], 201)
        self.assertEqual(self.files(), ["BIOS/scph5501.bin", "ROMs/psx/a.bin"])

    def test_nothing_is_written_without_the_code(self):
        self.assertEqual(self.ask("PUT", "/yukle/nes/a.nes", b"1", "yanlis")[0], 403)
        self.assertEqual(self.files(), [])

    def test_the_code_cannot_be_guessed(self):
        for _ in range(gonder.MOST_TRIES):
            self.assertEqual(self.ask("GET", "/kod", code="yanlis")[0], 403)
        self.assertEqual(self.ask("GET", "/kod")[0], 429)
        self.assertEqual(self.ask("PUT", "/yukle/nes/a.nes", b"1")[0], 429)

    def test_files_stay_inside_their_folder(self):
        for name in ("../../x.nes", "..\\..\\x.nes", "/etc/x.nes"):
            self.assertEqual(self.ask("PUT", "/yukle/nes/" + quote(name, safe=""), b"1")[0] in (201, 409), True)
        self.assertEqual(self.files(), ["ROMs/nes/x.nes"])
        for path in ("/yukle/nes/.x.nes", "/yukle/nes/", "/yukle/../a.nes", "/yukle/nes/a%00.nes", "/yukle/nes/a/b.nes"):
            self.assertEqual(self.ask("PUT", path, b"1")[0], 400, path)

    def test_other_files_are_refused(self):
        self.assertEqual(self.ask("PUT", "/yukle/nes/a.sh", b"1")[0], 415)
        self.assertEqual(self.ask("PUT", "/yukle/bios/a.sh", b"1")[0], 415)

    def test_a_game_is_never_replaced(self):
        self.ask("PUT", "/yukle/nes/a.nes", b"eski")
        self.assertEqual(self.ask("PUT", "/yukle/nes/a.nes", b"yeni")[0], 409)
        self.assertEqual((self.games / "ROMs/nes/a.nes").read_bytes(), b"eski")

    def test_a_broken_transfer_leaves_nothing(self):
        with self.assertRaises(gonder.Refused):
            self.receiver.receive("nes", "a.nes", 10, io.BytesIO(b"123"))
        self.assertEqual(self.files(), [])

    def test_a_full_console_and_a_missing_partition_are_reported(self):
        with self.assertRaises(gonder.Refused) as problem:
            self.receiver.receive("nes", "a.nes", 10 ** 18, io.BytesIO())
        self.assertEqual(problem.exception.status, 507)
        with mock.patch("gonder.os.path.ismount", return_value=False), self.assertRaises(gonder.Refused) as problem:
            self.receiver.receive("nes", "a.nes", 1, io.BytesIO(b"1"))
        self.assertEqual(problem.exception.status, 503)

    def test_the_page_opens_without_a_code_and_never_shows_it(self):
        status, page = self.ask("GET", "/", code="")
        self.assertEqual(status, 200)
        self.assertNotIn(self.receiver.code.encode(), page)


class Installer(unittest.TestCase):
    DISK = {"yol": "/dev/sda", "ad": "Disk", "boyut": 500 * 10 ** 9, "windows": True, "los": False, "kimlik": "k"}

    def setUp(self):
        self.screen = ekran.Screen()
        self.screen.wait = lambda _title, work: work()
        self.started = []

    def install(self, state, *actions):
        steps = iter(actions)
        self.screen.actions = lambda: [next(steps, "back")]
        job = mock.Mock(percent=100, text="", warning="", problem=None, running=lambda: False)
        with mock.patch.object(kurulum, "state", lambda: state), mock.patch("subprocess.run") as run, \
                mock.patch.object(kurulum, "Job", lambda action, disk: self.started.append((action, disk["yol"])) or job), \
                mock.patch.object(kurulum.random, "choice", lambda ways: ways[0]):
            ekran.install_page(self.screen)
        return run

    def state(self, usb=True, plugged=True, **disk):
        return {"usb": usb, "fis": plugged, "diskler": [{**self.DISK, **disk}]}

    def test_a_disk_is_erased_only_after_all_five_directions(self):
        ways = ("up", "down", "up", "down", "up")
        self.install(self.state(), "ok", *ways[:4])
        self.install(self.state(), "ok", "ok", "ok", "ok", "ok", "ok", "ok")
        self.install(self.state(), "ok", "up", "up", "down", "down", "up")
        self.assertEqual(self.started, [])
        self.install(self.state(), "ok", *ways, "ok")
        self.assertEqual(self.started, [("kur", "/dev/sda")])

    def test_nothing_starts_from_the_internal_disk_or_on_battery(self):
        self.install(self.state(usb=False), "ok", "ok")
        self.install(self.state(plugged=False), "ok", "ok")
        self.install(None, "ok", "ok")
        self.assertEqual(self.started, [])

    def test_an_installed_los_is_updated_without_erasing(self):
        run = self.install(self.state(los=True), "ok", "ok", "ok")
        self.assertEqual(self.started, [("guncelle", "/dev/sda")])
        run.assert_called_once_with(["systemctl", "poweroff"], check=False)

    def test_the_directions_are_random_and_never_repeat(self):
        for _ in range(50):
            wanted = kurulum.Confirmation().wanted
            self.assertEqual(len(wanted), 5)
            self.assertTrue(all(a != b for a, b in zip(wanted, wanted[1:])))

    def test_a_failed_tool_tells_why(self):
        process = mock.Mock(stdout=io.StringIO("ILERLE 5 Sistem kopyalanıyor\nHATA Disk değişti.\n"), wait=lambda: 1)
        with mock.patch("subprocess.Popen", return_value=process):
            job = kurulum.Job("kur", self.DISK)
            job.thread.join()
        self.assertEqual((job.percent, job.text, job.problem), (5, "Sistem kopyalanıyor", "Disk değişti."))


class DisplayChoice(unittest.TestCase):
    def test_a_choice_nobody_confirms_is_taken_back(self):
        screen = ekran.Screen()
        screen.wait = lambda _title, work: work()
        for answer, wanted in (("ok", ["720p"]), ("back", ["720p", "otomatik"])):
            steps, wishes = iter(["down", "ok", answer]), []
            screen.actions = lambda steps=steps: [next(steps)]
            with mock.patch.object(ekran, "set_wish", wishes.append), mock.patch.object(ekran, "WISH_FILE", "/yok"), \
                    mock.patch("subprocess.run", return_value=mock.Mock(stdout="HDMI-1 connected 1920x1080+0+0\n")):
                ekran.display_page(screen)
            self.assertEqual(wishes, wanted)

    def test_the_menu_follows_the_size_of_the_screen(self):
        screen = ekran.Screen()
        ekran.pygame.display.set_mode((1280, 720))
        ekran.pygame.event.clear()
        ekran.pygame.event.post(ekran.pygame.event.Event(ekran.pygame.WINDOWSIZECHANGED))
        screen.exposed = False
        screen.actions()
        self.assertEqual((screen.width, screen.height, screen.exposed), (1280, 720, True))
        self.assertEqual(screen.background.get_size(), (1280, 720))


class Sending(unittest.TestCase):
    def test_the_screen_shows_with_and_without_a_qr_code(self):
        for code in ([], [[True, False], [False, True]]):
            screen, steps = ekran.Screen(), iter(["up", "back"])
            screen.actions = lambda steps=steps: [next(steps)]
            server = mock.MagicMock()
            with mock.patch.multiple(gonder, address=lambda: "192.168.0.5", qr=lambda _t, code=code: code,
                                     Server=lambda _r, server=server: server), \
                    mock.patch.object(ekran.oyunlar.Library, "read_systems", lambda _p: SYSTEMS):
                server.__enter__.return_value = server
                ekran.send_page(screen)
            server.__exit__.assert_called_once()

    def test_the_address_is_read_from_the_network(self):
        found = mock.Mock(stdout=json.dumps([{"addr_info": [{"local": "192.168.0.7"}]}]))
        with mock.patch("subprocess.run", return_value=found):
            self.assertEqual(gonder.address(), "192.168.0.7")
        with mock.patch("subprocess.run", return_value=mock.Mock(stdout="")):
            self.assertIsNone(gonder.address())


if __name__ == "__main__":
    unittest.main()
