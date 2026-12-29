"""Receives games from a phone or computer in the same network.

The server only lives while its screen is open. A page in the browser sends one
file after the other; every request needs the code shown on the television.
"""
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import oyunlar

PORT = 8080
PAGE = Path(__file__).parent / "gonder.html"
PARTS = {"psx": {".bin", ".img", ".sub", ".sbi", ".ccd", ".ecm"}}  # belong to a game, but do not start one
BIOS = {".bin", ".rom"}
MOST_TRIES = 10
RESERVE = 64 * 1024 * 1024  # stays free on the game partition
CHUNK = 1024 * 1024


class Refused(Exception):
    def __init__(self, status, text):
        super().__init__(text)
        self.status, self.text = status, text


def clean_name(name):
    """The bare file name, or None when it cannot be one on the game partition."""
    name = name.replace("\\", "/").split("/")[-1].strip()
    if not name or name.startswith(".") or name.endswith(".") or len(name.encode()) > 200:
        return None
    return None if re.search(r'[\x00-\x1f\x7f<>:"|?*]', name) else name


class Receiver:
    """Where files go, who may send them and how far the current one is."""

    def __init__(self, partition, systems):
        self.partition = Path(partition)
        self.kinds = {system: set(extensions) | PARTS.get(system, set()) for system, extensions, _core in systems}
        self.code = f"{secrets.randbelow(10 ** 6):06}"
        self.wrong = 0
        self.lock = threading.Lock()
        self.done, self.current = [], None  # names; (name, received, size)

    def check(self, code):
        """Wrong codes are counted, so the six digits cannot be guessed."""
        with self.lock:
            if self.wrong >= MOST_TRIES:
                raise Refused(429, "Çok fazla yanlış kod girildi. Konsolda bu ekranı kapatıp yeniden aç.")
            if not hmac.compare_digest(code.encode(), self.code.encode()):
                self.wrong += 1
                raise Refused(403, "Kod yanlış. Televizyondaki 6 haneli kodu gir.")

    def target(self, system, name):
        name = clean_name(name)
        if name is None:
            raise Refused(400, "Dosyanın adı uygun değil.")
        kind = Path(name).suffix.lower()
        if system == "bios":
            if kind not in BIOS:
                raise Refused(415, "Bu bir BIOS dosyası değil.")
            return self.partition / "BIOS" / name
        if system not in self.kinds:
            raise Refused(400, "Böyle bir konsol yok.")
        if kind not in self.kinds[system]:
            raise Refused(415, f"{oyunlar.NAMES[system][0]} bu dosya türünü açamaz: {kind or 'uzantısız'}")
        return self.partition / "ROMs" / system / name

    def receive(self, system, name, size, stream):
        """Writes beside the final name first, so a broken transfer never looks like a game."""
        path = self.target(system, name)
        if not os.path.ismount(self.partition):
            raise Refused(503, "Oyun bölümü bulunamadı.")
        if path.exists():
            raise Refused(409, "Bu dosya konsolda zaten var.")
        if size > shutil.disk_usage(self.partition).free - RESERVE:
            raise Refused(507, "Konsolda yeterli boş yer yok.")
        path.parent.mkdir(parents=True, exist_ok=True)
        half = path.parent / f".{secrets.token_hex(8)}.yukleniyor"
        received = 0
        try:
            with open(half, "xb") as file:
                while received < size:
                    data = stream.read(min(CHUNK, size - received))
                    if not data:
                        raise Refused(400, "Aktarım yarıda kesildi.")
                    file.write(data)
                    received += len(data)
                    self.current = (path.name, received, size)
                file.flush()
                os.fsync(file.fileno())
            os.replace(half, path)
            self.done.append(path.name)
        finally:
            self.current = None
            half.unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30
    receiver = None  # set by the Server

    def log_message(self, *_):
        pass

    def answer(self, status, body, kind="application/json; charset=utf-8", close=False):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "connect-src 'self'; frame-ancestors 'none'")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def tell(self, status, text, close=False):
        self.answer(status, json.dumps({"mesaj": text}, ensure_ascii=False).encode(), close=close)

    def do_GET(self):
        if self.path == "/":
            self.answer(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/kod":
            try:
                self.receiver.check(self.headers.get("X-Kod", ""))
            except Refused as problem:
                self.tell(problem.status, problem.text)
            else:
                self.tell(200, "Tamam")
        else:
            self.tell(404, "Böyle bir sayfa yok.")

    def do_PUT(self):
        try:
            self.receiver.check(self.headers.get("X-Kod", ""))
            parts = self.path.split("/")
            size = self.headers.get("Content-Length", "")
            if len(parts) != 4 or parts[1] != "yukle" or not size.isascii() or not size.isdigit():
                raise Refused(400, "İstek anlaşılmadı.")
            self.receiver.receive(parts[2], unquote(parts[3]), int(size), self.rfile)
        except Refused as problem:
            # The rest of the file is still on its way, so this connection is of no more use.
            self.tell(problem.status, problem.text, close=True)
        except OSError as error:
            print("gonder:", error, flush=True)
            self.tell(500, "Dosya yazılamadı veya bağlantı koptu.", close=True)
        else:
            self.tell(201, "Yüklendi")


class Server:
    """with Server(receiver): the page can be opened."""

    def __init__(self, receiver, port=PORT, firewall=True):
        self.handler = type("Bound", (Handler,), {"receiver": receiver})
        self.port, self.firewall = port, firewall

    def gate(self, action):
        if self.firewall:
            subprocess.run(["sudo", "-n", "nft", action, "element", "inet", "oyun", "dosya_kapisi", f"{{ {self.port} }}"],
                           check=False, capture_output=True)

    def __enter__(self):
        self.http = ThreadingHTTPServer(("0.0.0.0", self.port), self.handler)
        self.http.daemon_threads = True
        self.http.block_on_close = False
        self.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.gate("add")
        return self

    def __exit__(self, *_):
        self.gate("delete")
        self.http.shutdown()
        self.http.server_close()


def address():
    """This console's address in the home network, or None."""
    found = subprocess.run(["ip", "-json", "-4", "address", "show", "scope", "global", "up"],
                           capture_output=True, text=True, check=False)
    try:
        cards = json.loads(found.stdout or "[]")
    except ValueError:
        return None
    return next((entry["local"] for card in cards for entry in card.get("addr_info", []) if "local" in entry), None)


def qr(text):
    """Rows of a QR code, True is dark. Empty without qrencode."""
    try:
        found = subprocess.run(["qrencode", "-t", "ASCII", "-m", "2", "-o", "-"], input=text,
                               capture_output=True, text=True, check=False)
    except OSError:
        return []
    return [[line[x] == "#" for x in range(0, len(line), 2)] for line in found.stdout.splitlines() if line]
