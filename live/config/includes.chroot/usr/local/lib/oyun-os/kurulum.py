"""Installing LOS inside the computer, and updating it, with oyun-kur."""
import json
import random
import subprocess
import threading

TOOL = ["sudo", "-n", "/usr/local/sbin/oyun-kur"]
ARROWS = {"up": "Yukarı", "down": "Aşağı", "left": "Sol", "right": "Sağ"}


def state():
    """{"usb", "fis", "diskler"}, or None when it cannot be found out."""
    try:
        found = subprocess.run([*TOOL, "list"], capture_output=True, text=True, check=False)
        return json.loads(found.stdout) if found.returncode == 0 else None
    except (OSError, ValueError):
        return None


def size(disk):
    return f"{disk['boyut'] / 1e9:.0f} GB"


def describe(disk):
    inside = "LOS kurulu" if disk["los"] else "Windows var" if disk["windows"] else ""
    return f"{disk['ad']}   {size(disk)}" + (f"   ({inside})" if inside else "")


class Confirmation:
    """Five directions in a random order: nobody presses them by accident."""

    def __init__(self):
        self.wanted = [random.choice(list(ARROWS))]
        while len(self.wanted) < 5:
            self.wanted.append(random.choice([way for way in ARROWS if way != self.wanted[-1]]))
        self.right = 0

    def press(self, way):
        """True when all were pressed in order. A wrong one starts over."""
        self.right = self.right + 1 if way == self.wanted[self.right] else 0
        return self.right == len(self.wanted)


class Job:
    """Runs oyun-kur and follows what it says."""

    def __init__(self, action, disk):
        self.percent, self.text, self.warning, self.problem = 0, "Başlıyor", "", None
        self.process = subprocess.Popen([*TOOL, action, disk["yol"], disk["kimlik"]],
                                        stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.thread = threading.Thread(target=self.follow, daemon=True)
        self.thread.start()

    def follow(self):
        said = None
        for line in self.process.stdout:
            word, _, rest = line.strip().partition(" ")
            if word == "ILERLE":
                percent, _, self.text = rest.partition(" ")
                self.percent = int(percent)
            elif word == "UYARI":
                self.warning = rest
            elif word == "HATA":
                said = rest
        if self.process.wait() != 0:
            self.problem = said or "Beklenmeyen bir sorun çıktı."

    def running(self):
        return self.thread.is_alive()
