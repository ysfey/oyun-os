"""State of the computer: battery, Wi-Fi, volume, brightness."""
import re
import subprocess
from pathlib import Path

SYS = Path("/sys")
SINK = "@DEFAULT_SINK@"


def read(path):
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def battery(sys=SYS):
    """(percent, charging) of the computer's own battery, or None."""
    for supply in sorted((sys / "class/power_supply").glob("*")):
        level = read(supply / "capacity")
        # Gamepads have a battery too, with the scope "Device".
        if read(supply / "type") == "Battery" and read(supply / "scope") != "Device" and level.isdigit():
            return int(level), read(supply / "status") in ("Charging", "Full", "Not charging")
    return None


def wifi(sys=SYS):
    """True when connected, False when not, None without a card."""
    cards = [path.parent for path in (sys / "class/net").glob("*/wireless")]
    return any(read(card / "operstate") == "up" for card in cards) if cards else None


def volume():
    """Percent, or None without a sound output."""
    found = subprocess.run(["pactl", "get-sink-volume", SINK], capture_output=True, text=True, check=False)
    level = re.search(r"(\d+)%", found.stdout)
    return min(100, int(level[1])) if found.returncode == 0 and level else None


def set_volume(level):
    level = max(0, min(100, level))
    subprocess.run(["pactl", "set-sink-volume", SINK, f"{level}%"], capture_output=True, text=True, check=False)
    return level


def panel(sys):
    return next(iter(sorted((sys / "class/backlight").glob("*"))), None)


def brightness(sys=SYS):
    """Percent of the built-in screen, or None without one."""
    light = panel(sys)
    if light is None:
        return None
    level, most = read(light / "brightness"), read(light / "max_brightness")
    return round(int(level) * 100 / int(most)) if level.isdigit() and most.isdigit() and int(most) else None


def set_brightness(level, sys=SYS):
    """Never below 5 %, where the player could not see the way back."""
    level = max(5, min(100, level))
    light = panel(sys)
    subprocess.run(["sudo", "-n", "tee", str(light / "brightness")], check=False, capture_output=True, text=True,
                   input=str(max(1, int(read(light / "max_brightness")) * level // 100)))
    return level
