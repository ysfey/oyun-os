"""Wi-Fi through NetworkManager's nmcli."""
import os
import subprocess

NMCLI = ["sudo", "-n", "env", "LC_ALL=C", "nmcli"]


def run(arguments, text="", seconds=60):
    try:
        return subprocess.run(NMCLI + arguments, input=text, capture_output=True, text=True,
                              timeout=seconds, env={**os.environ, "LC_ALL": "C"}, check=False)
    except (subprocess.TimeoutExpired, OSError) as error:
        return subprocess.CompletedProcess(arguments, 1, "", str(error))


def parse(output):
    """Networks by signal: name, signal, locked, connected. The name comes last."""
    best = {}
    for line in output.splitlines():
        parts = line.split(":", 3)
        if len(parts) != 4 or not parts[3]:
            continue
        name = parts[3].replace("\\:", ":").replace("\\\\", "\\")
        network = {"name": name, "signal": int(parts[1] or 0),
                   "locked": parts[2] not in ("", "--"), "wpa3": parts[2] == "WPA3", "connected": parts[0] == "*"}
        old = best.get(name)
        if old is None or (network["connected"], network["signal"]) > (old["connected"], old["signal"]):
            best[name] = network
    return sorted(best.values(), key=lambda n: (not n["connected"], -n["signal"]))


def has_card():
    return any(line.endswith(":wifi") for line in run(["-t", "-f", "DEVICE,TYPE", "device"]).stdout.splitlines())


def scan():
    run(["radio", "wifi", "on"])
    return parse(run(["-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", "--rescan", "yes"]).stdout)


def saved(name):
    return name in run(["-g", "NAME", "connection", "show"]).stdout.replace("\\:", ":").splitlines()


def forget(name):
    """Removes every saved profile with this name."""
    for _ in range(5):
        if not saved(name) or run(["connection", "delete", "id", name]).returncode != 0:
            return


def connect(name, password=None, wpa3=False):
    """Returns an empty text on success, else what to tell the player."""
    if password is None and saved(name):
        result = run(["--wait", "30", "connection", "up", "id", name])
        return "" if result.returncode == 0 else "Bağlanamadı. Parolayı yeniden gir."
    if password and not wpa3 and len(password) < 8:
        return "Parola en az 8 karakter olmalı."
    forget(name)
    security = ["wifi-sec.key-mgmt", "sae" if wpa3 else "wpa-psk"] if password else []
    run(["connection", "add", "type", "wifi", "con-name", name, "ssid", name,
         "connection.autoconnect", "no"] + security)
    # The password goes through stdin, so it never shows up in the process list.
    secret = ["passwd-file", "/dev/stdin"] if password else []
    result = run(["--wait", "30", "connection", "up", "id", name] + secret,
                 f"802-11-wireless-security.psk:{password}\n" if password else "")
    if result.returncode == 0:
        # From now on the console connects by itself.
        run(["connection", "modify", "id", name, "connection.autoconnect", "yes"])
        return ""
    print("wifi:", result.stderr.strip(), flush=True)
    # A profile with a wrong password would be tried again and again.
    forget(name)
    if password:
        return "Bağlanamadı. Parola yanlış olabilir."
    return "Bağlanamadı. Modeme yaklaşıp yeniden dene."
