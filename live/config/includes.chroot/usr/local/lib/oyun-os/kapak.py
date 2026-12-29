"""Cover art on the game partition, and downloading missing ones from Libretro."""
import contextlib
import os
import secrets
import ssl
import struct
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

PARTITION = Path("/media/oyunlar")
COVERS = PARTITION / "KAPAKLAR"
HOST = "thumbnails.libretro.com"
USER_AGENT = "LOS"
TIMEOUT = 15
MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 4096
MAX_ERRORS = 3
CHUNK = 65536
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
CLEAN = str.maketrans({char: "_" for char in '&*/:`<>?\\|"'})
SYSTEMS = {
    "nes": "Nintendo - Nintendo Entertainment System",
    "snes": "Nintendo - Super Nintendo Entertainment System",
    "psx": "Sony - PlayStation",
    "gba": "Nintendo - Game Boy Advance",
    "megadrive": "Sega - Mega Drive - Genesis",
}
BY_EXTENSION = {
    ("gba", ".gb"): "Nintendo - Game Boy",
    ("gba", ".gbc"): "Nintendo - Game Boy Color",
    ("megadrive", ".sms"): "Sega - Master System - Mark III",
    ("megadrive", ".gg"): "Sega - Game Gear",
}
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


class BadImage(Exception):
    pass


class Cancelled(Exception):
    pass


def console_of(game):
    return game.key.split("/", 1)[0]


def system_of(game):
    """Libretro thumbnail system folder for this game, or None."""
    console = console_of(game)
    return BY_EXTENSION.get((console, game.path.suffix.lower()), SYSTEMS.get(console))


def url_of(game):
    """Exact boxart address on thumbnails.libretro.com, or None."""
    system = system_of(game)
    if not system:
        return None
    name = game.path.stem.translate(CLEAN)
    return f"https://{HOST}/{quote(system, safe='')}/Named_Boxarts/{quote(name, safe='')}.png"


def allowed_url(url):
    """True only for HTTPS on thumbnails.libretro.com without credentials or odd ports."""
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.hostname == HOST
            and parts.port in (None, 443) and not parts.username and not parts.password)


def find(game, covers=COVERS):
    """Existing cover file for this game, or None if missing or unreadable."""
    folder = Path(covers) / console_of(game)
    stem = game.path.stem
    found = {}
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                name, extension = os.path.splitext(entry.name)
                lower = extension.lower()
                if name == stem and lower in EXTENSIONS and entry.is_file():
                    found.setdefault(lower, Path(entry.path))
    except OSError:
        return None
    return next((found[ext] for ext in EXTENSIONS if ext in found), None)


def jpeg_size(file):
    file.seek(2)
    while True:
        byte = file.read(1)
        while byte and byte != b"\xff":
            byte = file.read(1)
        while byte == b"\xff":
            byte = file.read(1)
        if not byte:
            return None
        marker = byte[0]
        if marker in (0xD9, 0xDA):
            return None
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue
        length_raw = file.read(2)
        if len(length_raw) < 2:
            return None
        length = struct.unpack(">H", length_raw)[0]
        if length < 2:
            return None
        if marker in SOF_MARKERS:
            data = file.read(5)
            if len(data) < 5:
                return None
            _, height, width = struct.unpack(">BHH", data)
            return width, height
        file.seek(length - 2, os.SEEK_CUR)


def image_size(path):
    """(width, height) from a PNG, JPEG or WebP header, or None."""
    try:
        size = os.path.getsize(path)
        if size < 16 or size > MAX_BYTES:
            return None
        with open(path, "rb") as file:
            head = file.read(30)
            if len(head) >= 24 and head.startswith(PNG_MAGIC) and head[12:16] == b"IHDR":
                return struct.unpack(">II", head[16:24])
            if len(head) >= 30 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                chunk = head[12:16]
                if chunk == b"VP8 " and head[23:26] == b"\x9d\x01\x2a":
                    width, height = struct.unpack("<HH", head[26:30])
                    return width & 0x3FFF, height & 0x3FFF
                if chunk == b"VP8L" and head[20] == 0x2F:
                    bits = struct.unpack("<I", head[21:25])[0]
                    return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
                if chunk == b"VP8X":
                    return (int.from_bytes(head[24:27], "little") + 1,
                            int.from_bytes(head[27:30], "little") + 1)
            if head.startswith(b"\xff\xd8"):
                return jpeg_size(file)
    except (OSError, struct.error):
        return None
    return None


def image_ok(path):
    """Rejects missing, corrupt, oversized or decompression-bomb images before pygame loads them."""
    size = image_size(path)
    return size is not None and 1 <= size[0] <= MAX_SIDE and 1 <= size[1] <= MAX_SIDE


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Refuses redirects that leave HTTPS or thumbnails.libretro.com."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urljoin(req.full_url, newurl)
        if not allowed_url(target):
            raise urllib.error.URLError("redirect outside host")
        return super().redirect_request(req, fp, code, msg, headers, target)


def make_opener():
    return urllib.request.build_opener(
        SafeRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )


def default_open(request, timeout):
    return make_opener().open(request, timeout=timeout)


def fetch(url, open_url=None, stop=None):
    """Downloads one PNG from thumbnails.libretro.com, checking host, size and signature."""
    if not allowed_url(url):
        raise urllib.error.URLError("address not allowed")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with contextlib.closing((open_url or default_open)(request, TIMEOUT)) as response:
        final = response.geturl() if hasattr(response, "geturl") else url
        if final and not allowed_url(final):
            raise urllib.error.URLError("redirect outside host")
        headers = getattr(response, "headers", None)
        length = headers.get("Content-Length") if headers else None
        if length and length.strip().isdigit() and int(length) > MAX_BYTES:
            raise BadImage("too large")
        data = bytearray()
        while True:
            if stop and stop():
                raise Cancelled()
            chunk = response.read(min(CHUNK, MAX_BYTES + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise BadImage("too large")
            if len(data) >= len(PNG_MAGIC) and not data.startswith(PNG_MAGIC):
                raise BadImage("not a png")
    if not data.startswith(PNG_MAGIC):
        raise BadImage("not a png")
    return bytes(data)


def fetch_cover(url, open_url=None, stop=None):
    """Like fetch, but asks once more after a 404.

    Parts of the server's cache keep an old 404 for covers that exist. The added query leads past it.
    """
    try:
        return fetch(url, open_url, stop)
    except urllib.error.HTTPError as error:
        if error.code != 404 or (stop and stop()):
            raise
    return fetch(url + "?yeniden=1", open_url, stop)


def save(game, data, partition=PARTITION, covers=None):
    """Writes a cover beside its final name first, never replacing an existing one."""
    partition = Path(partition)
    covers = Path(covers) if covers is not None else partition / "KAPAKLAR"
    if not os.path.ismount(partition):
        raise OSError("partition not mounted")
    if find(game, covers) is not None:
        return False
    target = covers / console_of(game) / f"{game.path.stem}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.parent / f".{secrets.token_hex(8)}.iniyor"
    try:
        with open(temp, "xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if find(game, covers) is not None:
            return False
        os.replace(temp, target)
        return True
    finally:
        temp.unlink(missing_ok=True)


class Job:
    """Downloads missing covers in a background thread."""

    def __init__(self, games, partition=PARTITION, open_url=None, covers=None):
        self.games = list(games)
        self.partition = Path(partition)
        self.covers = Path(covers) if covers is not None else self.partition / "KAPAKLAR"
        self.open_url = open_url or default_open
        self.total = len(self.games)
        self.done = 0
        self.downloaded = self.missing = self.existing = self.failed = 0
        self.text = "Başlıyor"
        self.problem = None
        self.cancelled = False
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    @property
    def percent(self):
        return self.done * 100 // self.total if self.total else 100

    @property
    def stopping(self):
        return self._stop.is_set()

    def stop(self):
        self._stop.set()

    def running(self):
        return self.thread.is_alive()

    def run(self):
        if not os.path.ismount(self.partition):
            self.problem = "Oyun bölümü bulunamadı."
            return
        streak = 0
        for game in self.games:
            if self._stop.is_set():
                self.cancelled = True
                break
            self.text = game.title
            if find(game, self.covers) is not None:
                self.existing += 1
                self.done += 1
                continue
            url = url_of(game)
            if not url:
                self.missing += 1
                self.done += 1
                continue
            try:
                data = fetch_cover(url, self.open_url, self._stop.is_set)
            except Cancelled:
                self.cancelled = True
                break
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    self.missing += 1
                    streak = 0
                else:
                    streak += 1
                    self.failed += 1
            except BadImage:
                self.missing += 1
                streak = 0
            except (urllib.error.URLError, TimeoutError, OSError):
                streak += 1
                self.failed += 1
            else:
                streak = 0
                if self._stop.is_set():
                    self.cancelled = True
                    break
                try:
                    if save(game, data, self.partition, self.covers):
                        self.downloaded += 1
                    else:
                        self.existing += 1
                except OSError:
                    self.problem = "Kapak dosyası yazılamadı."
                    break
            self.done += 1
            if streak >= MAX_ERRORS:
                self.problem = "Sunucuya bağlanılamadı. İnternet bağlantısını denetle."
                break
        if self.failed and not self.problem and not self.cancelled:
            self.problem = f"{self.failed} kapak indirilemedi. Sonra yeniden dene."
