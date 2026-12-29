"""Back up and restore game saves on the OYUNLAR partition."""
from datetime import datetime
import errno
import os
from pathlib import Path, PureWindowsPath
import re
import secrets
import shutil
import stat
import time
import zipfile
import zlib

PARTITION = Path("/media/oyunlar")
FOLDER = "YEDEKLER"
SAVES = Path(os.path.expanduser("~/kayitlar"))
HISTORY = Path(os.path.expanduser("~/.local/share/oyun-os/oyunlar.json"))
SAVES_ROOT = "kayitlar"
HISTORY_NAME = "oyunlar.json"
KEEP_BACKUPS = 5
KEEP_SAFETY = 2
RESERVE = 8 * 1024 * 1024  # stays free on the game partition
MAX_TOTAL_SIZE = 4 * 1024 ** 3  # for backing up too, so every backup can be restored
MAX_FILES = 100000
CHUNK = 1024 * 1024
NAME_RE = re.compile(r"^(kayitlar|oncesi)-(\d{4}-\d{2}-\d{2}-\d{6})\.zip$")


class Error(Exception):
    """A backup or restore problem with a message for the player."""


def parse_name(name):
    """(prefix, datetime) for a backup file name, or None."""
    match = NAME_RE.match(name)
    if not match:
        return None
    try:
        when = datetime.strptime(match[2], "%Y-%m-%d-%H%M%S")
    except ValueError:
        return None
    return match[1], when


def label(path):
    """Readable date for the backup list; safety backups are marked."""
    parsed = parse_name(Path(path).name)
    if parsed is None:
        return Path(path).name
    prefix, when = parsed
    text = when.strftime("%d.%m.%Y %H:%M:%S")
    return f"{text}   (Güvenlik yedeği)" if prefix == "oncesi" else text


def check_mount(partition):
    if not os.path.ismount(partition):
        raise Error("OYUNLAR bölümü bağlı değil.")


def existing_parent(path):
    current = Path(path)
    while not current.exists() and current != current.parent:
        current = current.parent
    return current


def check_space(path, needed, where):
    try:
        free = shutil.disk_usage(path).free
    except OSError as error:
        raise Error(f"{where} boş yer denetlenemedi.") from error
    if free < needed:
        raise Error(f"{where} yeterli boş yer yok.")


def unreadable(error):
    raise Error("Bazı kayıtlar okunamadı.") from error


def collect_files(saves, history):
    """Regular files under saves and the history file. Symlinks are never followed."""
    saves, history = Path(saves), Path(history)
    found = []
    try:
        saves_stat = saves.lstat()
    except OSError:
        saves_stat = None
    if saves_stat is not None and stat.S_ISDIR(saves_stat.st_mode):
        for folder, folders, names in os.walk(saves, onerror=unreadable, followlinks=False):
            base = Path(folder)
            folders[:] = sorted(name for name in folders if not (base / name).is_symlink())
            for name in sorted(names):
                path = base / name
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue
                except OSError as error:
                    unreadable(error)
                if not stat.S_ISREG(info.st_mode):
                    continue
                rel = path.relative_to(saves).as_posix()
                found.append((path, f"{SAVES_ROOT}/{rel}", info.st_size))
    try:
        hist_stat = history.lstat()
    except OSError:
        hist_stat = None
    if hist_stat is not None and stat.S_ISREG(hist_stat.st_mode):
        found.append((history, HISTORY_NAME, hist_stat.st_size))
    return found


def prune_backups(folder, prefix, keep, made):
    """Keeps only the newest backups for this prefix; leaves every other file alone.

    The one just made always stays: with a wrong clock it can look like the oldest.
    """
    matches = []
    try:
        entries = list(Path(folder).iterdir())
    except OSError:
        return
    for entry in entries:
        parsed = parse_name(entry.name)
        if parsed is None or parsed[0] != prefix or entry.name == made.name:
            continue
        try:
            if not stat.S_ISREG(entry.lstat().st_mode):
                continue
        except OSError:
            continue
        matches.append((parsed[1], entry.name, entry))
    matches.sort(reverse=True)
    for _, _, old in matches[keep - 1:]:
        try:
            old.unlink()
        except OSError:
            pass


def _write_backup(files, partition, prefix, keep, now=None, prune=True):
    """Writes a temporary zip, fsyncs and verifies it, then replaces the final name."""
    partition = Path(partition)
    check_mount(partition)
    if not files:
        raise Error("Yedeklenecek kayıt bulunamadı.")
    total = sum(size for _, _, size in files)
    if total > MAX_TOTAL_SIZE or len(files) > MAX_FILES:
        raise Error("Kayıtlar tek yedeğe sığmayacak kadar büyük.")
    check_space(partition, total + len(files) * 512 + RESERVE, "OYUNLAR bölümünde")
    folder = partition / FOLDER
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise Error("Yedek klasörü oluşturulamadı.") from error
    stamp = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(now))
    target = folder / f"{prefix}-{stamp}.zip"
    half = folder / f".{secrets.token_hex(8)}.gecici"
    expected = {arcname for _, arcname, _ in files}
    try:
        with open(half, "xb") as raw:
            with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
                for source, arcname, _ in files:
                    archive.write(source, arcname)
            raw.flush()
            os.fsync(raw.fileno())
        with zipfile.ZipFile(half, "r") as check:
            if check.testzip() is not None or set(check.namelist()) != expected:
                raise Error("Yedek doğrulanamadı.")
        os.replace(half, target)
    except Error:
        raise
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error) as error:
        if isinstance(error, OSError) and error.errno == errno.ENOSPC:
            raise Error("OYUNLAR bölümünde yeterli boş yer yok.") from error
        raise Error("Yedek yazılamadı.") from error
    finally:
        half.unlink(missing_ok=True)
    if prune:
        prune_backups(folder, prefix, keep, target)
    return target


def backup(saves=SAVES, history=HISTORY, partition=PARTITION, now=None):
    """Creates a verified backup zip on OYUNLAR and keeps the newest five."""
    files = collect_files(saves, history)
    return _write_backup(files, partition, "kayitlar", KEEP_BACKUPS, now=now, prune=True)


def list_backups(partition=PARTITION):
    """Regular and safety backups on OYUNLAR, newest first."""
    partition = Path(partition)
    check_mount(partition)
    folder = partition / FOLDER
    if folder.is_symlink() or not folder.is_dir():
        return []
    found = []
    try:
        entries = list(folder.iterdir())
    except OSError as error:
        raise Error("Yedek klasörü okunamadı.") from error
    for entry in entries:
        parsed = parse_name(entry.name)
        if parsed is None:
            continue
        try:
            if not stat.S_ISREG(entry.lstat().st_mode):
                continue
        except OSError:
            continue
        found.append((parsed[1], entry.name, entry))
    found.sort(reverse=True)
    return [entry for _, _, entry in found]


def _check_entry(info):
    """Validates one zip entry's path and file mode. Returns (parts, is_dir)."""
    name = getattr(info, "orig_filename", info.filename)
    if not name or name != info.filename or "\x00" in name or "\\" in name or name.startswith("/"):
        raise Error("Yedek dosyası geçersiz yol içeriyor.")
    if re.match(r"^[A-Za-z]:", name) or PureWindowsPath(name).drive:
        raise Error("Yedek dosyası geçersiz yol içeriyor.")
    is_dir = info.is_dir()
    clean = name[:-1] if is_dir else name
    parts = clean.split("/")
    if not parts or any(part in ("", ".", "..") or re.match(r"^[A-Za-z]:", part) for part in parts):
        raise Error("Yedek dosyası geçersiz yol içeriyor.")
    mode = info.external_attr >> 16
    if stat.S_ISLNK(mode):
        raise Error("Yedek dosyası desteklenmeyen bağlantı içeriyor.")
    file_type = stat.S_IFMT(mode)
    if is_dir:
        if file_type not in (0, stat.S_IFDIR):
            raise Error("Yedek dosyası desteklenmeyen öğe içeriyor.")
        if parts[0] != SAVES_ROOT:
            raise Error("Yedek dosyası beklenmeyen klasör içeriyor.")
        if info.file_size != 0:
            raise Error("Yedek dosyası bozuk.")
        return tuple(parts), True
    if file_type not in (0, stat.S_IFREG):
        raise Error("Yedek dosyası desteklenmeyen öğe içeriyor.")
    if parts == [HISTORY_NAME]:
        return tuple(parts), False
    if parts[0] == SAVES_ROOT and len(parts) >= 2:
        return tuple(parts), False
    raise Error("Yedek dosyası beklenmeyen dosya içeriyor.")


def validate(archive_path, max_size=MAX_TOTAL_SIZE):
    """Validates every entry, CRC and total uncompressed size before restoring."""
    entries = []
    seen_files, parent_dirs = set(), set()
    declared = 0
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()
            if len(infos) > MAX_FILES:
                raise Error("Yedek dosyası çok fazla dosya içeriyor.")
            for info in infos:
                parts, is_dir = _check_entry(info)
                if info.file_size < 0:
                    raise Error("Yedek dosyası bozuk.")
                declared += info.file_size
                if declared > max_size:
                    raise Error("Yedek dosyası çok büyük.")
                if is_dir:
                    for depth in range(1, len(parts) + 1):
                        parent_dirs.add(parts[:depth])
                else:
                    if parts in seen_files:
                        raise Error("Yedek dosyası yinelenen dosya içeriyor.")
                    seen_files.add(parts)
                    for depth in range(1, len(parts)):
                        parent_dirs.add(parts[:depth])
                    entries.append((info, parts))
            if not entries:
                raise Error("Yedek dosyası boş.")
            if seen_files & parent_dirs:
                raise Error("Yedek dosyası çakışan yollar içeriyor.")
            actual = 0
            for info in infos:
                size = 0
                with archive.open(info, "r") as stream:
                    while True:
                        data = stream.read(CHUNK)
                        if not data:
                            break
                        size += len(data)
                        actual += len(data)
                        if actual > max_size:
                            raise Error("Yedek dosyası çok büyük.")
                if size != info.file_size:
                    raise Error("Yedek dosyası bozuk.")
    except Error:
        raise
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, RuntimeError) as error:
        raise Error("Yedek dosyası bozuk veya okunamadı.") from error
    return entries, actual


def _target_for(parts, saves, history):
    """Maps validated archive parts to a safe target path on disk."""
    if parts == (HISTORY_NAME,):
        if history.parent.is_symlink():
            raise Error("Kayıt klasörü güvenli değil.")
        if history.exists() and not history.is_symlink() and history.is_dir():
            raise Error("Kayıt klasöründe çakışan klasör var.")
        return history
    current = saves
    if current.is_symlink():
        raise Error("Kayıt klasörü güvenli değil.")
    for part in parts[1:-1]:
        current = current / part
        if current.is_symlink():
            raise Error("Kayıt klasörü güvenli değil.")
        if current.exists() and not current.is_dir():
            raise Error("Kayıt klasöründe çakışan dosya var.")
    target = current / parts[-1]
    if target.exists() and not target.is_symlink() and target.is_dir():
        raise Error("Kayıt klasöründe çakışan klasör var.")
    return target


def restore(archive_path, saves=SAVES, history=HISTORY, partition=PARTITION, now=None, max_size=MAX_TOTAL_SIZE):
    """Validates the zip, takes a safety backup of current saves, then restores files atomically."""
    archive_path, saves, history, partition = Path(archive_path), Path(saves), Path(history), Path(partition)
    entries, total_size = validate(archive_path, max_size=max_size)
    plan = [(info, _target_for(parts, saves, history)) for info, parts in entries]
    current = collect_files(saves, history)
    if current:
        # Prune old safety backups only after extraction, so restoring one never deletes itself first.
        safety = _write_backup(current, partition, "oncesi", KEEP_SAFETY, now=now, prune=False)
    check_space(existing_parent(saves), total_size, "Diskte")
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            written = 0
            for info, dest in plan:
                dest.parent.mkdir(parents=True, exist_ok=True)
                half = dest.parent / f".{secrets.token_hex(8)}.gecici"
                try:
                    with archive.open(info, "r") as source, open(half, "xb") as out:
                        while True:
                            data = source.read(CHUNK)
                            if not data:
                                break
                            written += len(data)
                            if written > max_size:
                                raise Error("Yedek dosyası çok büyük.")
                            out.write(data)
                        out.flush()
                        os.fsync(out.fileno())
                    os.replace(half, dest)
                finally:
                    half.unlink(missing_ok=True)
    except Error:
        raise
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, RuntimeError) as error:
        if isinstance(error, OSError) and error.errno == errno.ENOSPC:
            raise Error("Diskte yeterli boş yer yok.") from error
        raise Error("Yedek geri yüklenemedi.") from error
    if current:
        prune_backups(partition / FOLDER, "oncesi", KEEP_SAFETY, safety)
    return len(plan)
