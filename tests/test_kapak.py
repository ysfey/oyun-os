"""Cover art lookup, safe downloading, menu drawing and screen flow without touching the network."""
import io
import ssl
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
from test_ekran import ekran  # noqa: E402
import gonder  # noqa: E402
import kapak  # noqa: E402
import kurulum  # noqa: E402
import menu  # noqa: E402
import oyunlar  # noqa: E402

SYSTEMS = Path(__file__).parent.parent / "live/config/includes.chroot/etc/skel/ES-DE/custom_systems/es_systems.xml"


def make_png(width=40, height=60, color=(30, 200, 90)):
    """Creates a real PNG in memory using pygame."""
    surface = ekran.pygame.Surface((width, height))
    surface.fill(color)
    buf = io.BytesIO()
    ekran.pygame.image.save(surface, buf, "a.png")
    return buf.getvalue()


def make_jpeg(width=40, height=60, color=(200, 90, 30)):
    surface = ekran.pygame.Surface((width, height))
    surface.fill(color)
    buf = io.BytesIO()
    ekran.pygame.image.save(surface, buf, "a.jpg")
    return buf.getvalue()


class FakeResponse:
    def __init__(self, body, url=None, headers=None, on_read=None):
        self._body = io.BytesIO(body)
        self._url = url
        self.headers = headers or {}
        self._on_read = on_read

    def geturl(self):
        return self._url

    def read(self, size=-1):
        if self._on_read:
            self._on_read()
        return self._body.read(size)

    def close(self):
        self._body.close()


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)

    def rom(self, name):
        path = self.path / "ROMs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        return path

    def library(self):
        return oyunlar.Library(self.path / "ROMs", self.path / "kayit/oyunlar.json", SYSTEMS)


class MappingAndLookup(Folder):
    def test_system_and_name_mapping(self):
        cases = [
            ("nes/Super Mario Bros. (World).nes",
             "https://thumbnails.libretro.com/Nintendo%20-%20Nintendo%20Entertainment%20System/"
             "Named_Boxarts/Super%20Mario%20Bros.%20%28World%29.png"),
            ("snes/Chrono Trigger (USA).sfc",
             "https://thumbnails.libretro.com/Nintendo%20-%20Super%20Nintendo%20Entertainment%20System/"
             "Named_Boxarts/Chrono%20Trigger%20%28USA%29.png"),
            ("psx/Metal Gear Solid (USA) (Disc 1).chd",
             "https://thumbnails.libretro.com/Sony%20-%20PlayStation/"
             "Named_Boxarts/Metal%20Gear%20Solid%20%28USA%29%20%28Disc%201%29.png"),
            ("gba/Metroid Fusion (USA).gba",
             "https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy%20Advance/"
             "Named_Boxarts/Metroid%20Fusion%20%28USA%29.png"),
            ("gba/Tetris (World).GB",
             "https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy/"
             "Named_Boxarts/Tetris%20%28World%29.png"),
            ("gba/Pokemon Crystal (USA).gbc",
             "https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy%20Color/"
             "Named_Boxarts/Pokemon%20Crystal%20%28USA%29.png"),
            ("gba/Archive (USA).zip",
             "https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy%20Advance/"
             "Named_Boxarts/Archive%20%28USA%29.png"),
            ("gba/Archive2 (USA).7z",
             "https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy%20Advance/"
             "Named_Boxarts/Archive2%20%28USA%29.png"),
            ("megadrive/Alex Kidd (World).sms",
             "https://thumbnails.libretro.com/Sega%20-%20Master%20System%20-%20Mark%20III/"
             "Named_Boxarts/Alex%20Kidd%20%28World%29.png"),
            ("megadrive/Columns (World).GG",
             "https://thumbnails.libretro.com/Sega%20-%20Game%20Gear/"
             "Named_Boxarts/Columns%20%28World%29.png"),
            ("megadrive/Sonic (World).md",
             "https://thumbnails.libretro.com/Sega%20-%20Mega%20Drive%20-%20Genesis/"
             "Named_Boxarts/Sonic%20%28World%29.png"),
            ("megadrive/Packed (World).zip",
             "https://thumbnails.libretro.com/Sega%20-%20Mega%20Drive%20-%20Genesis/"
             "Named_Boxarts/Packed%20%28World%29.png"),
        ]
        for rom, wanted in cases:
            path = self.rom(rom)
            game = oyunlar.Game(path, rom, rom.split("/")[0], "core")
            self.assertEqual(kapak.url_of(game), wanted, rom)

    def test_special_characters_become_underscore_before_encoding(self):
        # Test all characters specified by Libretro naming rules: &*/:`<>?\|"
        game = mock.Mock(key="nes/x.nes", path=mock.Mock(stem='A&B*C/D:E`F<G>H?I\\J|K"L #1', suffix=".nes"))
        url = kapak.url_of(game)
        self.assertTrue(url.endswith("/Named_Boxarts/A_B_C_D_E_F_G_H_I_J_K_L%20%231.png"), url)

    def test_find_supports_formats_uppercase_extensions_and_subfolders(self):
        covers = self.path / "KAPAKLAR"
        for rom, cover in (
            ("nes/Ada.nes", "nes/Ada.PNG"),
            ("snes/Bora.sfc", "snes/Bora.JPG"),
            ("psx/Cem.chd", "psx/Cem.jpeg"),
            ("gba/alt/Deniz.gba", "gba/Deniz.WEBP"),
        ):
            path = self.rom(rom)
            target = covers / cover
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"x")
            game = oyunlar.Game(path, rom, rom.split("/")[0], "core")
            self.assertEqual(kapak.find(game, covers), target)
        missing = oyunlar.Game(self.rom("nes/Yok.nes"), "nes/Yok.nes", "nes", "core")
        self.assertIsNone(kapak.find(missing, covers))
        self.assertIsNone(kapak.find(missing, self.path / "OLMAYAN"))

    def test_image_size_reads_png_jpeg_and_webp_and_rejects_bombs(self):
        png_path = self.path / "ok.png"
        png_path.write_bytes(make_png(32, 48))
        self.assertEqual(kapak.image_size(png_path), (32, 48))
        self.assertTrue(kapak.image_ok(png_path))

        jpg_path = self.path / "ok.jpg"
        jpg_path.write_bytes(make_jpeg(64, 40))
        self.assertEqual(kapak.image_size(jpg_path), (64, 40))
        self.assertTrue(kapak.image_ok(jpg_path))

        # Minimal VP8X WebP header (30 bytes) for 300x200.
        webp_path = self.path / "ok.webp"
        webp_path.write_bytes(
            b"RIFF" + struct.pack("<I", 22) + b"WEBPVP8X" + struct.pack("<I", 10) + b"\x00" * 4
            + (299).to_bytes(3, "little") + (199).to_bytes(3, "little")
        )
        self.assertEqual(kapak.image_size(webp_path), (300, 200))
        self.assertTrue(kapak.image_ok(webp_path))

        # Decompression bomb: tiny file claiming 20000x20000 pixels.
        bomb = self.path / "bomb.png"
        ihdr = struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 20000, 20000) + b"\x00" * 5
        bomb.write_bytes(kapak.PNG_MAGIC + ihdr)
        self.assertEqual(kapak.image_size(bomb), (20000, 20000))
        self.assertFalse(kapak.image_ok(bomb))

        # File larger than MAX_BYTES is rejected.
        huge = self.path / "huge.png"
        huge.write_bytes(make_png(10, 10) + b"\x00" * kapak.MAX_BYTES)
        self.assertFalse(kapak.image_ok(huge))


class Downloading(Folder):
    def setUp(self):
        super().setUp()
        patch = mock.patch("kapak.os.path.ismount", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.png = make_png()

    def run_job(self, games, opener):
        job = kapak.Job(games, self.path, open_url=opener)
        job.thread.join(timeout=5)
        self.assertFalse(job.running())
        return job

    def test_downloads_valid_png_with_generic_user_agent_and_timeout(self):
        self.rom("nes/Ada.nes")
        seen = []

        def opener(request, timeout):
            seen.append((request.full_url, request.get_header("User-agent"), timeout))
            return FakeResponse(self.png, request.full_url)

        job = self.run_job(self.library().games, opener)
        self.assertEqual((job.downloaded, job.missing, job.existing, job.problem), (1, 0, 0, None))
        self.assertEqual(seen, [(kapak.url_of(self.library().games[0]), "LOS", 15)])
        saved = self.path / "KAPAKLAR/nes/Ada.png"
        self.assertEqual(saved.read_bytes(), self.png)
        # No stray temporary files left behind.
        self.assertEqual([p.name for p in saved.parent.iterdir()], ["Ada.png"])

    def test_404_is_counted_as_missing_and_continues(self):
        for name in ("nes/Ada.nes", "nes/Bora.nes"):
            self.rom(name)

        def opener(request, _timeout):
            if "Ada" in request.full_url:
                raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
            return FakeResponse(self.png, request.full_url)

        job = self.run_job(self.library().games, opener)
        self.assertEqual((job.downloaded, job.missing, job.existing, job.problem), (1, 1, 0, None))
        self.assertFalse((self.path / "KAPAKLAR/nes/Ada.png").exists())
        self.assertTrue((self.path / "KAPAKLAR/nes/Bora.png").exists())

    def test_a_404_is_checked_once_more_past_the_cache_of_the_server(self):
        self.rom("nes/Ada.nes")
        self.rom("nes/Yok.nes")
        tried = []

        def opener(request, _timeout):
            tried.append(request.full_url.rsplit("/", 1)[1])
            if tried[-1] == "Ada.png?yeniden=1":
                return FakeResponse(self.png, request.full_url)
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)

        job = self.run_job(self.library().games, opener)
        self.assertEqual(tried, ["Ada.png", "Ada.png?yeniden=1", "Yok.png", "Yok.png?yeniden=1"])
        self.assertEqual((job.downloaded, job.missing, job.problem), (1, 1, None))
        self.assertEqual((self.path / "KAPAKLAR/nes/Ada.png").read_bytes(), self.png)

    def test_other_errors_are_not_asked_again(self):
        self.rom("nes/Ada.nes")
        tried = []

        def opener(request, _timeout):
            tried.append(request.full_url)
            raise urllib.error.HTTPError(request.full_url, 503, "Unavailable", {}, None)

        job = self.run_job(self.library().games, opener)
        self.assertEqual((len(tried), job.failed, job.missing), (1, 1, 0))

    def test_stops_after_three_consecutive_network_errors(self):
        for name in ("nes/A.nes", "nes/B.nes", "nes/C.nes", "nes/D.nes", "nes/E.nes"):
            self.rom(name)
        tried = []

        def opener(request, _timeout):
            tried.append(request.full_url)
            raise urllib.error.URLError("down")

        job = self.run_job(self.library().games, opener)
        self.assertEqual(len(tried), 3)
        self.assertIsNotNone(job.problem)
        self.assertEqual((job.downloaded, job.missing, job.existing), (0, 0, 0))

    def test_two_errors_then_404_resets_error_streak(self):
        for name in ("nes/A.nes", "nes/B.nes", "nes/C.nes", "nes/D.nes", "nes/E.nes"):
            self.rom(name)
        calls = 0

        def opener(request, _timeout):
            nonlocal calls
            calls += 1
            if "/C.png" not in request.full_url:
                raise urllib.error.URLError("blip")
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)

        job = self.run_job(self.library().games, opener)
        self.assertEqual(calls, 6)
        self.assertEqual((job.missing, job.failed), (1, 4))

    def test_a_single_network_error_is_reported_too(self):
        self.rom("nes/A.nes")

        def opener(_request, _timeout):
            raise urllib.error.URLError("down")

        job = self.run_job(self.library().games, opener)
        self.assertIn("1 kapak indirilemedi", job.problem)

    def test_rejects_wrong_signature(self):
        self.rom("nes/Ada.nes")

        def opener(request, _timeout):
            return FakeResponse(b"<html>not a png</html>", request.full_url)

        job = self.run_job(self.library().games, opener)
        self.assertEqual((job.downloaded, job.missing, job.problem), (0, 1, None))
        self.assertFalse((self.path / "KAPAKLAR/nes/Ada.png").exists())

    def test_rejects_oversized_files_by_header_or_stream(self):
        self.rom("nes/Ada.nes")
        self.rom("nes/Bora.nes")

        def opener(request, _timeout):
            if "Ada" in request.full_url:
                return FakeResponse(self.png, request.full_url, {"Content-Length": str(kapak.MAX_BYTES + 1)})
            return FakeResponse(kapak.PNG_MAGIC + b"\x00" * (kapak.MAX_BYTES + 100), request.full_url)

        job = self.run_job(self.library().games, opener)
        self.assertEqual((job.downloaded, job.missing, job.problem), (0, 2, None))
        self.assertFalse((self.path / "KAPAKLAR/nes/Ada.png").exists())
        self.assertFalse((self.path / "KAPAKLAR/nes/Bora.png").exists())

    def test_refuses_redirects_to_another_host_or_http(self):
        handler = kapak.SafeRedirect()
        req = urllib.request.Request("https://thumbnails.libretro.com/a.png", headers={"User-Agent": "LOS"})
        for bad in (
            "https://evil.example/a.png",
            "http://thumbnails.libretro.com/a.png",
            "https://thumbnails.libretro.com.evil.example/a.png",
            "https://thumbnails.libretro.com:8443/a.png",
        ):
            with self.assertRaises(urllib.error.URLError):
                handler.redirect_request(req, None, 302, "Found", {}, bad)
        # Same-host HTTPS redirect is allowed.
        redirected = handler.redirect_request(req, None, 302, "Found", {}, "/b.png")
        self.assertEqual(redirected.full_url, "https://thumbnails.libretro.com/b.png")

        # Also refused if an opener returns a response whose final URL is outside the host.
        self.rom("nes/Ada.nes")
        job = self.run_job(self.library().games, lambda _r, _t: FakeResponse(self.png, "https://evil.example/Ada.png"))
        self.assertEqual(job.downloaded, 0)
        self.assertFalse((self.path / "KAPAKLAR/nes/Ada.png").exists())

    def test_default_opener_verifies_tls(self):
        opener = kapak.make_opener()
        https = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        self.assertEqual(len(https), 1)
        context = https[0]._context
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)

    def test_never_overwrites_existing_cover(self):
        self.rom("nes/Ada.nes")
        self.rom("nes/Bora.nes")
        existing_png = self.path / "KAPAKLAR/nes/Ada.png"
        existing_jpg = self.path / "KAPAKLAR/nes/Bora.JPG"
        existing_png.parent.mkdir(parents=True, exist_ok=True)
        existing_png.write_bytes(b"eski-png")
        existing_jpg.write_bytes(b"eski-jpg")
        called = []

        def opener(request, _timeout):
            called.append(request.full_url)
            return FakeResponse(self.png, request.full_url)

        job = self.run_job(self.library().games, opener)
        self.assertEqual(called, [])
        self.assertEqual((job.downloaded, job.missing, job.existing), (0, 0, 2))
        self.assertEqual(existing_png.read_bytes(), b"eski-png")
        self.assertEqual(existing_jpg.read_bytes(), b"eski-jpg")

    def test_refuses_to_write_when_partition_is_not_mounted(self):
        self.rom("nes/Ada.nes")
        called = []
        with mock.patch("kapak.os.path.ismount", return_value=False):
            job = self.run_job(
                self.library().games,
                lambda req, _t: called.append(req) or FakeResponse(self.png, req.full_url),
            )
        self.assertEqual(called, [])
        self.assertIsNotNone(job.problem)
        self.assertFalse((self.path / "KAPAKLAR/nes/Ada.png").exists())

    def test_can_be_stopped_midway(self):
        for name in ("nes/A.nes", "nes/B.nes", "nes/C.nes"):
            self.rom(name)
        first_started = threading.Event()
        release = threading.Event()
        calls = []

        def opener(request, _timeout):
            calls.append(request.full_url)
            if len(calls) == 1:
                first_started.set()
                release.wait(timeout=5)
            return FakeResponse(self.png, request.full_url)

        job = kapak.Job(self.library().games, self.path, open_url=opener)
        self.assertTrue(first_started.wait(timeout=5))
        job.stop()
        release.set()
        job.thread.join(timeout=5)
        self.assertTrue(job.cancelled)
        self.assertEqual(len(calls), 1)
        self.assertFalse((self.path / "KAPAKLAR/nes/A.png").exists())


class DrawingAndScreen(Folder):
    def setUp(self):
        super().setUp()
        self.screen = ekran.Screen()
        self.screen.pads = {0: object()}

    def cover_file(self, relative, data):
        path = self.path / "KAPAKLAR" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_wide_and_small_cards_draw_real_covers_properly(self):
        self.rom("nes/" + "Çok Uzun Bir Oyun Adı " * 4 + ".nes")
        self.rom("nes/Kisa.nes")
        green = (20, 210, 60)
        png = make_png(120, 160, green)
        library = self.library()
        for game in library.games:
            self.cover_file(f"nes/{game.path.stem}.png", png)

        self.screen.resize(ekran.pygame.Surface((1920, 1080)))
        home = menu.Menu(self.screen, library, {})
        long_game = next(g for g in library.games if g.title.startswith("Çok"))

        # Wide card: cover appears on the right, background stays on the left, corners stay transparent.
        wide = home.make_cover(long_game, 930, 435)
        self.assertEqual(wide.get_at((0, 0))[3], 0)
        self.assertEqual(wide.get_at((930 - 100, 217))[:3], green)
        self.assertNotEqual(wide.get_at((100, 100))[:3], green)
        # Title sits on the left and must not draw over the cover image on the right.
        for x in range(930 - 24 - 280, 930 - 24 - 10, 10):
            self.assertEqual(wide.get_at((x, 435 - 56))[:3], green)

        # Small card: cover fills the upper area, dark title strip remains at the bottom, rounded corners stay.
        small = home.make_cover(long_game, 290, 435)
        self.assertEqual(small.get_at((0, 0))[3], 0)
        self.assertEqual(small.get_at((145, 100))[:3], green)
        self.assertNotEqual(small.get_at((20, 435 - 20))[:3], green)

    def test_corrupt_or_huge_cover_falls_back_to_drawn_cover(self):
        self.rom("nes/Ada.nes")
        self.screen.resize(ekran.pygame.Surface((1920, 1080)))
        library = self.library()
        game = library.games[0]
        home = menu.Menu(self.screen, library, {})
        drawn_wide = ekran.pygame.image.tostring(home.make_cover(game, 930, 435), "RGBA")
        drawn_small = ekran.pygame.image.tostring(home.make_cover(game, 290, 435), "RGBA")

        bomb = kapak.PNG_MAGIC + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 20000, 20000) + b"\x00" * 5
        for bad in (b"not an image", kapak.PNG_MAGIC + b"\x00" * 40, bomb):
            self.cover_file("nes/Ada.png", bad)
            self.assertEqual(ekran.pygame.image.tostring(home.make_cover(game, 930, 435), "RGBA"), drawn_wide)
            self.assertEqual(ekran.pygame.image.tostring(home.make_cover(game, 290, 435), "RGBA"), drawn_small)

    def test_covers_draw_on_all_screen_sizes_and_are_cached(self):
        self.rom("nes/Ada.nes")
        self.rom("snes/Bora.sfc")
        self.cover_file("nes/Ada.png", make_png(200, 280, (220, 60, 40)))
        self.cover_file("snes/Bora.JPG", make_jpeg(300, 200, (40, 120, 220)))
        library = self.library()
        home = menu.Menu(self.screen, library, {})

        for size in ((1024, 768), (1366, 768), (1920, 1080), (3840, 2160)):
            self.screen.resize(ekran.pygame.Surface(size))
            home.grid = False
            home.draw()
            home.grid = True
            home.draw()

        # Repeated draws at the same size must not re-read cover files from disk.
        home.cache.clear()
        home.grid = False
        with mock.patch("kapak.find", wraps=kapak.find) as finder:
            home.draw()
            first_calls = finder.call_count
            home.draw()
            home.draw()
            self.assertEqual(finder.call_count, first_calls)

    def test_settings_lists_covers_before_about_and_clears_cache(self):
        self.rom("nes/Ada.nes")
        library = self.library()
        opened, seen_rows = [], []

        def fake_choose(_title, choices, _hint=""):
            seen_rows.append(list(choices))
            return choices.index("Kapak resimleri") if len(seen_rows) == 1 else None

        self.screen.choose = fake_choose
        home = menu.Menu(self.screen, library, {"kapak": lambda _s: opened.append("kapak")})
        home.cache[("cover", "nes/Ada.nes", 930, 435, 1920, 1080)] = object()
        with mock.patch.object(kurulum, "state", lambda: None):
            home.settings()
        self.assertEqual(seen_rows[0][-2:], ["Kapak resimleri", "LOS hakkında"])
        self.assertEqual(opened, ["kapak"])
        self.assertEqual(home.cache, {})

    def test_cover_page_checks_network_asks_first_and_downloads(self):
        self.assertIn("kapak", ekran.PAGES)
        self.assertIn("kapak", ekran.__doc__)
        self.rom("nes/Ada.nes")
        self.rom("nes/Bora.nes")
        png = make_png()

        # Without internet, nothing is requested.
        messages, called = [], []
        self.screen.message = lambda title, lines, *_a: messages.append((title, lines))
        with mock.patch.object(gonder, "address", lambda: None):
            ekran.cover_page(self.screen, str(self.path), SYSTEMS, open_url=lambda r, _t: called.append(r))
        self.assertEqual(called, [])
        self.assertTrue(any("İnternet" in line for _, lines in messages for line in lines))

        # Choosing "Vazgeç" makes no request.
        steps = iter(["down", "ok"])
        self.screen.actions = lambda: [next(steps, "back")]
        with mock.patch.object(gonder, "address", lambda: "192.168.1.5"), \
                mock.patch("kapak.os.path.ismount", return_value=True):
            ekran.cover_page(self.screen, str(self.path), SYSTEMS, open_url=lambda r, _t: called.append(r))
        self.assertEqual(called, [])

        # Choosing "İndir" downloads and reports counts.
        messages.clear()
        actions = iter(["ok"])

        def feed():
            try:
                return [next(actions)]
            except StopIteration:
                return []

        self.screen.actions = feed

        def opener(request, _timeout):
            if "Bora" in request.full_url:
                raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
            return FakeResponse(png, request.full_url)

        with mock.patch.object(gonder, "address", lambda: "192.168.1.5"), \
                mock.patch("kapak.os.path.ismount", return_value=True):
            ekran.cover_page(self.screen, str(self.path), SYSTEMS, open_url=opener)
        self.assertTrue((self.path / "KAPAKLAR/nes/Ada.png").exists())
        self.assertIn("İndirilen: 1", messages[-1][1])
        self.assertIn("Bulunamayan: 1", messages[-1][1])
        self.assertIn("Zaten olan: 0", messages[-1][1])

    def test_cover_page_can_be_cancelled_with_b(self):
        for name in ("nes/A.nes", "nes/B.nes"):
            self.rom(name)
        started, release = threading.Event(), threading.Event()
        messages, png = [], make_png()
        self.screen.message = lambda title, lines, *_a: messages.append((title, lines))
        actions = iter(["ok"])
        sent_back = False

        def feed():
            nonlocal sent_back
            try:
                return [next(actions)]
            except StopIteration:
                if started.is_set() and not sent_back:
                    sent_back = True
                    return ["back"]
                if sent_back and not release.is_set():
                    release.set()
                return []

        self.screen.actions = feed

        def opener(request, _timeout):
            started.set()
            release.wait(timeout=5)
            return FakeResponse(png, request.full_url)

        with mock.patch.object(gonder, "address", lambda: "192.168.1.5"), \
                mock.patch("kapak.os.path.ismount", return_value=True):
            ekran.cover_page(self.screen, str(self.path), SYSTEMS, open_url=opener)
        self.assertEqual(messages[-1][0], "İndirme durduruldu")
        self.assertFalse((self.path / "KAPAKLAR/nes/B.png").exists())


if __name__ == "__main__":
    unittest.main()
