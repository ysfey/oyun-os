"""The player's games: what is on the game partition, and what was played when."""
import json
import os
import re
import time
import xml.etree.ElementTree as ElementTree
from pathlib import Path

NAMES = {  # folder: short name, long name
    "nes": ("NES", "Nintendo"),
    "snes": ("SNES", "Super Nintendo"),
    "megadrive": ("Mega Drive", "Sega Mega Drive"),
    "gba": ("GBA", "Game Boy / Advance"),
    "psx": ("PlayStation", "PlayStation"),
}
ORDER = str.maketrans({"ç": "c~", "ğ": "g~", "ı": "h~", "ö": "o~", "ş": "s~", "ü": "u~"})


def title_of(stem):
    """The file name without notes like (Europe) or [!], but with the disc number."""
    title = re.sub(r"\s*(\((?!Dis[ck]\b)[^)]*\)|\[[^\]]*\])", "", stem, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", title.replace("_", " ")).strip() or stem


def duration(seconds):
    minutes = int(seconds) // 60
    if minutes < 1:
        return "1 dakikadan az"
    hours, minutes = divmod(minutes, 60)
    return " ".join(([f"{hours} sa"] if hours else []) + ([f"{minutes} dk"] if minutes else []))


def day(then, now=None):
    """Bugün, Dün, 3 gün önce or the date."""
    today = time.localtime(time.time() if now is None else now)
    date = time.localtime(then)
    days = round((time.mktime((*today[:3], 12, 0, 0, 0, 0, -1)) - time.mktime((*date[:3], 12, 0, 0, 0, 0, -1))) / 86400)
    if days < 1:
        return "Bugün"
    if days == 1:
        return "Dün"
    return f"{days} gün önce" if days < 7 else time.strftime("%d.%m.%Y", date)


class Game:
    def __init__(self, path, key, system, core):
        self.path, self.key = path, key
        self.title = title_of(path.stem)
        self.console, self.console_long = NAMES[system]
        self.command = ["retroarch", "-L", core, str(path)]
        self.last, self.seconds, self.favourite = 0, 0, False


class Library:
    def __init__(self, roms, history, systems):
        self.roms, self.file = Path(roms), Path(history)
        self.systems = self.read_systems(systems)
        self.history = self.read_history()
        self.games = []
        self.scan()

    @staticmethod
    def read_systems(path):
        """Folder, extensions and core of each console, from the list ES-DE uses too."""
        text = Path(path).read_text(encoding="utf-8").replace("<loadExclusive/>", "", 1)
        found = []
        for system in ElementTree.fromstring(text).iter("system"):
            core = re.search(r"-L (\S+_libretro\.so)", system.findtext("command", ""))
            if core and system.findtext("name") in NAMES:
                found.append((system.findtext("name"), set(system.findtext("extension").lower().split()), core[1]))
        return found

    def read_history(self):
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        clean = {}
        for key, entry in data.items() if isinstance(data, dict) else ():
            if isinstance(entry, dict):
                last, seconds = (value if isinstance(value, (int, float)) else 0
                                 for value in (entry.get("son"), entry.get("sure")))
                clean[key] = {"son": last, "sure": seconds, "favori": entry.get("favori") is True}
        return clean

    def save(self):
        """Writes the whole file anew, so a power cut leaves the old or the new one."""
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            new = self.file.with_suffix(".yeni")
            with open(new, "w", encoding="utf-8") as file:
                json.dump(self.history, file, ensure_ascii=False, indent=1)
                file.flush()
                os.fsync(file.fileno())
            os.replace(new, self.file)
        except OSError as error:
            print("oyunlar:", error, flush=True)

    def scan(self):
        self.games = []
        for system, extensions, core in self.systems:
            files, parts = [], set()
            for folder, folders, names in os.walk(self.roms / system):
                folders[:] = [name for name in folders if not name.startswith(".")]
                for name in names:
                    path = Path(folder, name)
                    if name.startswith(".") or path.suffix.lower() not in extensions:
                        continue
                    files.append(path)
                    parts.update(self.parts_of(path))
            for path in files:
                if str(path).lower() not in parts:
                    self.games.append(Game(path, path.relative_to(self.roms).as_posix(), system, core))
        for game in self.games:
            entry = self.history.get(game.key, {})
            game.last, game.seconds = entry.get("son", 0), entry.get("sure", 0)
            game.favourite = entry.get("favori", False)
        self.games.sort(key=lambda game: (game.title.lower().translate(ORDER), game.key))

    @staticmethod
    def parts_of(path):
        """Files that belong to this one and are no games of their own."""
        kind = path.suffix.lower()
        if kind not in (".cue", ".m3u"):
            return []
        try:
            with open(path, encoding="utf-8", errors="replace") as file:
                text = file.read(65536)
        except OSError:
            return []
        names = re.findall(r'^\s*FILE\s+"([^"]+)"', text, re.MULTILINE | re.IGNORECASE) if kind == ".cue" else \
            [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
        return [str(path.parent / name).lower() for name in names]

    def note(self, game):
        self.history[game.key] = {"son": game.last, "sure": game.seconds, "favori": game.favourite}
        self.save()

    def played(self, game, seconds):
        game.last, game.seconds = time.time(), game.seconds + int(seconds)
        self.note(game)

    def toggle_favourite(self, game):
        game.favourite = not game.favourite
        self.note(game)

    def recent(self):
        return sorted((game for game in self.games if game.last > 0), key=lambda game: -game.last)[:20]

    def favourites(self):
        return [game for game in self.games if game.favourite]
