"""Backup and restore of game saves, the backup screen, and history reload in the menu."""
import errno
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
import unittest
from unittest import mock
import zipfile

sys.path.insert(0, str(Path(__file__).parent))
from test_ekran import ekran  # noqa: E402
import kurulum  # noqa: E402
import menu  # noqa: E402
import oyunlar  # noqa: E402
import yedek  # noqa: E402

SYSTEMS = Path(__file__).parent.parent / "live/config/includes.chroot/etc/skel/ES-DE/custom_systems/es_systems.xml"


def make_zip(path, entries):
    """Creates a zip from (name_or_zipinfo, bytes) pairs, preserving raw names on Windows."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item, data in entries:
            if isinstance(item, str):
                info = zipfile.ZipInfo("placeholder")
                info.filename = item
                item = info
            archive.writestr(item, data)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.saves = self.root / "home/kayitlar"
        self.history = self.root / "home/.local/share/oyun-os/oyunlar.json"
        self.partition = self.root / "oyunlar"
        self.partition.mkdir(parents=True)
        self.mount = mock.patch("yedek.os.path.ismount", return_value=True)
        self.mount.start()
        self.addCleanup(self.mount.stop)

    def write_save(self, rel, data=b"kayit"):
        path = self.saves / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def write_history(self, data):
        self.history.parent.mkdir(parents=True, exist_ok=True)
        self.history.write_text(json.dumps(data), encoding="utf-8")
        return self.history

    def stamp(self, second):
        return time.mktime((2026, 12, 29, 12, 0, second, 0, 0, -1))


class Backup(Fixture):
    def test_backs_up_only_saves_and_history(self):
        self.write_save("snes/mario.srm", b"snes-save")
        self.write_save("psx/alt/kart.mcr", b"psx-card")
        self.write_history({"snes/mario.sfc": {"son": 100, "sure": 60, "favori": True}})
        # Unrelated sensitive files in the same home folder must never enter the backup.
        secret = self.root / "home/.ssh/id_rsa"
        secret.parent.mkdir(parents=True)
        secret.write_text("SECRET", encoding="utf-8")
        wifi = self.root / "home/wifi.nmconnection"
        wifi.write_text("psk=gizli", encoding="utf-8")

        created = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(10))
        self.assertEqual(created, self.partition / "YEDEKLER/kayitlar-2026-12-29-120010.zip")
        with zipfile.ZipFile(created, "r") as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(sorted(archive.namelist()),
                             ["kayitlar/psx/alt/kart.mcr", "kayitlar/snes/mario.srm", "oyunlar.json"])
            self.assertEqual(archive.read("kayitlar/snes/mario.srm"), b"snes-save")
            self.assertEqual(archive.read("kayitlar/psx/alt/kart.mcr"), b"psx-card")
            self.assertEqual(json.loads(archive.read("oyunlar.json")),
                             {"snes/mario.sfc": {"son": 100, "sure": 60, "favori": True}})

    def test_symlinks_are_never_followed(self):
        self.write_save("nes/zelda.srm", b"ok")
        secret_dir = self.root / "secret_dir"
        secret_dir.mkdir()
        (secret_dir / "key").write_bytes(b"gizli")
        secret_file = self.root / "secret.txt"
        secret_file.write_bytes(b"parola")

        try:
            os.symlink(secret_file, self.saves / "link.srm")
            os.symlink(secret_dir, self.saves / "link_dir")
            self.history.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(secret_file, self.history)
            created = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))
            with zipfile.ZipFile(created, "r") as archive:
                self.assertEqual(archive.namelist(), ["kayitlar/nes/zelda.srm"])
        except OSError:
            # Windows without symlink privileges: verify lstat-based skipping directly.
            fake_link = self.write_save("nes/fake_link.srm", b"gizli")
            self.write_history({"a": {"son": 1, "sure": 1, "favori": False}})
            real_lstat = Path.lstat

            def patched_lstat(path_obj):
                info = real_lstat(path_obj)
                if path_obj in (fake_link, self.history):
                    return mock.Mock(st_mode=stat.S_IFLNK | 0o777, st_size=info.st_size)
                return info

            with mock.patch.object(Path, "lstat", patched_lstat):
                created = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))
            with zipfile.ZipFile(created, "r") as archive:
                self.assertEqual(archive.namelist(), ["kayitlar/nes/zelda.srm"])

    def test_refuses_unmounted_partition(self):
        self.write_save("nes/a.srm", b"1")
        with mock.patch("yedek.os.path.ismount", return_value=False):
            with self.assertRaises(yedek.Error) as problem:
                yedek.backup(self.saves, self.history, self.partition)
            self.assertIn("bağlı değil", str(problem.exception))
            with self.assertRaises(yedek.Error):
                yedek.list_backups(self.partition)
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_refuses_when_free_space_is_not_enough(self):
        self.write_save("nes/a.srm", b"1" * 100)
        low = shutil._ntuple_diskusage(1000, 999, 1)
        with mock.patch("yedek.shutil.disk_usage", return_value=low):
            with self.assertRaises(yedek.Error) as problem:
                yedek.backup(self.saves, self.history, self.partition)
        self.assertIn("boş yer", str(problem.exception))
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_no_saves_produces_nothing_and_keeps_old_backups(self):
        (self.saves / "bos_klasor").mkdir(parents=True)
        folder = self.partition / "YEDEKLER"
        folder.mkdir()
        kept = folder / "kayitlar-2026-01-01-100000.zip"
        kept.write_bytes(b"eski")
        with self.assertRaises(yedek.Error) as problem:
            yedek.backup(self.saves, self.history, self.partition)
        self.assertIn("bulunamadı", str(problem.exception))
        self.assertEqual([p.name for p in folder.iterdir()], [kept.name])

    def test_half_written_or_failed_verification_cleans_up_and_keeps_old_backups(self):
        self.write_save("nes/a.srm", b"data")
        folder = self.partition / "YEDEKLER"
        folder.mkdir()
        olds = [folder / f"kayitlar-2026-01-0{i}-100000.zip" for i in range(1, 7)]
        for old in olds:
            old.write_bytes(b"eski")

        with mock.patch.object(zipfile.ZipFile, "write", side_effect=OSError(errno.ENOSPC, "full")):
            with self.assertRaises(yedek.Error) as problem:
                yedek.backup(self.saves, self.history, self.partition, now=self.stamp(5))
        self.assertIn("boş yer", str(problem.exception))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(p.name for p in olds))

        with mock.patch.object(zipfile.ZipFile, "testzip", return_value="kayitlar/nes/a.srm"):
            with self.assertRaises(yedek.Error):
                yedek.backup(self.saves, self.history, self.partition, now=self.stamp(6))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(p.name for p in olds))

    def test_fsync_and_testzip_run_before_replace(self):
        self.write_save("nes/a.srm", b"data")
        steps = []
        real_fsync, real_testzip, real_replace = os.fsync, zipfile.ZipFile.testzip, os.replace

        def track_fsync(fd):
            steps.append("fsync")
            return real_fsync(fd)

        def track_testzip(archive):
            steps.append("testzip")
            return real_testzip(archive)

        def track_replace(src, dst):
            steps.append("replace")
            return real_replace(src, dst)

        with mock.patch("yedek.os.fsync", track_fsync), \
                mock.patch.object(zipfile.ZipFile, "testzip", track_testzip), \
                mock.patch("yedek.os.replace", track_replace):
            yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))
        self.assertEqual(steps, ["fsync", "testzip", "replace"])

    def test_prunes_to_newest_five_and_never_touches_other_files(self):
        self.write_save("nes/a.srm", b"v")
        folder = self.partition / "YEDEKLER"
        folder.mkdir()
        untouched = [
            folder / "notlar.txt",
            folder / "kayitlar-eski.zip",
            folder / "benim-yedegim.zip",
            folder / "kayitlar-2026-99-99-999999.zip",
            folder / "oncesi-2026-01-01-100000.zip",
        ]
        for path in untouched:
            path.write_bytes(b"dokunma")
        subdir = folder / "kayitlar-2026-01-01-100001.zip"
        subdir.mkdir()

        for sec in range(1, 8):
            yedek.backup(self.saves, self.history, self.partition, now=self.stamp(sec))

        kept_regular = sorted(p.name for p in folder.iterdir()
                              if p.is_file() and yedek.parse_name(p.name) and yedek.parse_name(p.name)[0] == "kayitlar")
        self.assertEqual(kept_regular, [f"kayitlar-2026-12-29-12000{i}.zip" for i in range(3, 8)])
        for path in untouched:
            self.assertTrue(path.is_file(), path.name)
        self.assertTrue(subdir.is_dir())

    def test_a_wrong_clock_does_not_delete_the_backup_just_made(self):
        self.write_save("a.srm")
        for second in range(5):
            yedek.backup(self.saves, self.history, self.partition, now=self.stamp(second))
        early = time.mktime((2020, 1, 1, 12, 0, 0, 0, 0, -1))
        made = yedek.backup(self.saves, self.history, self.partition, now=early)
        self.assertTrue(made.exists())
        self.assertEqual(len(yedek.list_backups(self.partition)), 5)

    def test_makes_no_backup_that_is_too_large_to_restore(self):
        self.write_save("a.srm", b"x" * 100)
        with mock.patch.object(yedek, "MAX_TOTAL_SIZE", 50), self.assertRaises(yedek.Error):
            yedek.backup(self.saves, self.history, self.partition)
        self.assertEqual(yedek.list_backups(self.partition), [])

    def test_an_unreadable_folder_stops_the_backup(self):
        self.write_save("a.srm")

        def walk(_top, onerror=None, **_):
            onerror(PermissionError("kapali"))
            return iter(())
        with mock.patch("yedek.os.walk", walk), self.assertRaises(yedek.Error):
            yedek.backup(self.saves, self.history, self.partition)
        self.assertEqual(yedek.list_backups(self.partition), [])

    def test_handles_pre_1980_file_timestamps(self):
        path = self.write_save("nes/eski.srm", b"old")
        os.utime(path, (0, 0))
        created = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(2))
        self.assertTrue(created.is_file())


class Restore(Fixture):
    def test_restores_files_creates_safety_backup_and_keeps_extra_local_saves(self):
        self.write_save("snes/mario.srm", b"v1")
        self.write_history({"snes/mario.sfc": {"son": 10, "sure": 60, "favori": False}})
        snap = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))

        self.write_save("snes/mario.srm", b"v2")
        self.write_save("nes/ekstra.srm", b"silinmez")
        self.write_history({"snes/mario.sfc": {"son": 20, "sure": 120, "favori": True}})

        count = yedek.restore(snap, self.saves, self.history, self.partition, now=self.stamp(2))
        self.assertEqual(count, 2)
        self.assertEqual((self.saves / "snes/mario.srm").read_bytes(), b"v1")
        self.assertEqual(json.loads(self.history.read_text(encoding="utf-8"))["snes/mario.sfc"]["sure"], 60)
        self.assertEqual((self.saves / "nes/ekstra.srm").read_bytes(), b"silinmez")

        safety = self.partition / "YEDEKLER/oncesi-2026-12-29-120002.zip"
        self.assertTrue(safety.is_file())
        with zipfile.ZipFile(safety, "r") as archive:
            self.assertEqual(archive.read("kayitlar/snes/mario.srm"), b"v2")
            self.assertEqual(archive.read("kayitlar/nes/ekstra.srm"), b"silinmez")
            self.assertEqual(json.loads(archive.read("oyunlar.json"))["snes/mario.sfc"]["sure"], 120)

    def test_restores_into_empty_fresh_console(self):
        archive = self.root / "fresh.zip"
        make_zip(archive, [("kayitlar/gba/pkmn.sav", b"sav"), ("oyunlar.json", b"{}")])
        count = yedek.restore(archive, self.saves, self.history, self.partition, now=self.stamp(1))
        self.assertEqual(count, 2)
        self.assertEqual((self.saves / "gba/pkmn.sav").read_bytes(), b"sav")
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_safety_backups_keep_newest_two_and_oldest_can_be_restored(self):
        self.write_save("nes/a.srm", b"v0")
        snap = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))

        for sec, content in ((2, b"v1"), (3, b"v2"), (4, b"v3")):
            self.write_save("nes/a.srm", content)
            yedek.restore(snap, self.saves, self.history, self.partition, now=self.stamp(sec))

        folder = self.partition / "YEDEKLER"
        safety = sorted(p for p in folder.iterdir() if p.name.startswith("oncesi-"))
        self.assertEqual([p.name for p in safety],
                         ["oncesi-2026-12-29-120003.zip", "oncesi-2026-12-29-120004.zip"])
        self.assertTrue(snap.is_file())

        # Restoring the older of the two safety backups must succeed before pruning deletes it.
        yedek.restore(safety[0], self.saves, self.history, self.partition, now=self.stamp(5))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"v2")
        safety_after = sorted(p.name for p in folder.iterdir() if p.name.startswith("oncesi-"))
        self.assertEqual(safety_after, ["oncesi-2026-12-29-120004.zip", "oncesi-2026-12-29-120005.zip"])

    def test_stops_without_changes_when_safety_backup_fails(self):
        self.write_save("nes/a.srm", b"eski")
        snap = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))
        self.write_save("nes/a.srm", b"simdiki")

        with mock.patch("yedek.os.path.ismount", return_value=False):
            with self.assertRaises(yedek.Error):
                yedek.restore(snap, self.saves, self.history, self.partition, now=self.stamp(2))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")

        low = shutil._ntuple_diskusage(1000, 999, 1)
        with mock.patch("yedek.shutil.disk_usage", return_value=low):
            with self.assertRaises(yedek.Error):
                yedek.restore(snap, self.saves, self.history, self.partition, now=self.stamp(3))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")

    def test_rejects_corrupted_zips(self):
        self.write_save("nes/a.srm", b"simdiki")
        garbage = self.root / "bozuk.zip"
        garbage.write_bytes(b"bu zip degil")
        with self.assertRaises(yedek.Error):
            yedek.restore(garbage, self.saves, self.history, self.partition, now=self.stamp(1))

        bad_crc = self.root / "crc.zip"
        make_zip(bad_crc, [("kayitlar/nes/a.srm", b"hello world" * 10)])
        raw = bytearray(bad_crc.read_bytes())
        # Corrupt the CRC32 stored in the central directory header.
        central = raw.index(b"PK\x01\x02")
        raw[central + 16] ^= 0xFF
        bad_crc.write_bytes(raw)
        with self.assertRaises(yedek.Error):
            yedek.restore(bad_crc, self.saves, self.history, self.partition, now=self.stamp(2))

        truncated = self.root / "truncated.zip"
        truncated.write_bytes(bad_crc.read_bytes()[:-12])
        with self.assertRaises(yedek.Error):
            yedek.restore(truncated, self.saves, self.history, self.partition, now=self.stamp(3))

        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_rejects_zip_slip_and_unexpected_roots(self):
        self.write_save("nes/a.srm", b"simdiki")
        bad_names = [
            "/etc/passwd",
            "/kayitlar/a.srm",
            "../disari.srm",
            "kayitlar/../disari.srm",
            "kayitlar/snes/../../disari.srm",
            "kayitlar\\a.srm",
            "C:kayitlar/a.srm",
            "C:/kayitlar/a.srm",
            "d:oyunlar.json",
            ".ssh/id_rsa",
            "diger/a.srm",
            "kayitlar",
            "oyunlar.json/alt",
            "kayitlar/./a.srm",
            "kayitlar//a.srm",
        ]
        for index, name in enumerate(bad_names):
            archive = self.root / f"bad-{index}.zip"
            make_zip(archive, [(name, b"x")])
            with self.assertRaises(yedek.Error, msg=name):
                yedek.restore(archive, self.saves, self.history, self.partition, now=self.stamp(1))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_rejects_symlink_entry_in_zip(self):
        self.write_save("nes/a.srm", b"simdiki")
        archive = self.root / "symlink.zip"
        info = zipfile.ZipInfo("kayitlar/bag")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        make_zip(archive, [(info, b"/etc/passwd")])
        with self.assertRaises(yedek.Error):
            yedek.restore(archive, self.saves, self.history, self.partition, now=self.stamp(1))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_rejects_excessive_total_uncompressed_size(self):
        self.write_save("nes/a.srm", b"simdiki")
        bomb = self.root / "bomb.zip"
        make_zip(bomb, [("kayitlar/nes/a.srm", b"\x00" * 5000), ("kayitlar/nes/b.srm", b"\x00" * 5000)])
        with self.assertRaises(yedek.Error):
            yedek.restore(bomb, self.saves, self.history, self.partition, now=self.stamp(1), max_size=8000)
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")
        self.assertFalse((self.partition / "YEDEKLER").exists())

    def test_atomic_restore_removes_temp_file_on_failure(self):
        self.write_save("nes/a.srm", b"eski")
        snap = yedek.backup(self.saves, self.history, self.partition, now=self.stamp(1))
        self.write_save("nes/a.srm", b"simdiki")
        real_replace = os.replace

        def fail_on_save(src, dst):
            if Path(dst) == self.saves / "nes/a.srm":
                raise OSError("disk hatasi")
            return real_replace(src, dst)

        with mock.patch("yedek.os.replace", fail_on_save):
            with self.assertRaises(yedek.Error):
                yedek.restore(snap, self.saves, self.history, self.partition, now=self.stamp(2))
        self.assertEqual((self.saves / "nes/a.srm").read_bytes(), b"simdiki")
        self.assertEqual([p.name for p in (self.saves / "nes").iterdir()], ["a.srm"])

    def test_list_backups_sorts_newest_first_and_marks_safety_backups(self):
        folder = self.partition / "YEDEKLER"
        folder.mkdir()
        names = [
            "kayitlar-2026-12-28-090000.zip",
            "oncesi-2026-12-29-101530.zip",
            "kayitlar-2026-12-29-120000.zip",
            "baska.zip",
            "kayitlar-2026-02-30-120000.zip",
        ]
        for name in names:
            (folder / name).write_bytes(b"x")
        found = yedek.list_backups(self.partition)
        self.assertEqual([p.name for p in found], [
            "kayitlar-2026-12-29-120000.zip",
            "oncesi-2026-12-29-101530.zip",
            "kayitlar-2026-12-28-090000.zip",
        ])
        self.assertEqual(yedek.label(found[0]), "29.12.2026 12:00:00")
        self.assertIn("29.12.2026 10:15:30", yedek.label(found[1]))
        self.assertIn("Güvenlik", yedek.label(found[1]))
        self.assertNotIn("Güvenlik", yedek.label(found[0]))


class BackupScreen(Fixture):
    def setUp(self):
        super().setUp()
        self.screen = ekran.Screen()

    def play(self, *actions):
        steps = iter(actions)
        self.screen.actions = lambda: [next(steps, "back")]

    def test_page_is_registered_and_documented(self):
        self.assertIn("yedek", ekran.PAGES)
        self.assertIn("oyun-ekran yedek", ekran.__doc__)

    def test_screen_wait_returns_error_text_instead_of_swallowing_it(self):
        shown = []
        self.screen.message = lambda title, lines, color=ekran.TEXT: shown.append((title, lines, color))
        self.play("ok", "back")
        # Uses the real screen.wait thread to confirm errors come back as values.
        with mock.patch.object(yedek, "backup", side_effect=yedek.Error("OYUNLAR bölümü bağlı değil.")):
            ekran.backup_page(self.screen)
        self.assertEqual(shown, [("Kayıt yedeği", ["OYUNLAR bölümü bağlı değil."], ekran.BAD)])

    def test_restore_confirmation_defaults_to_cancel(self):
        snap = self.partition / "YEDEKLER/kayitlar-2026-12-29-120000.zip"
        shown = []
        restored = []
        self.screen.wait = lambda _title, work: work()
        self.screen.message = lambda title, lines, color=ekran.TEXT: shown.append((title, lines, color))

        # Choose restore -> first backup -> immediate OK hits "Vazgeç", so restore is not called.
        self.play("down", "ok", "ok", "ok", "back")
        with mock.patch.object(yedek, "list_backups", return_value=[snap]), \
                mock.patch.object(yedek, "restore", side_effect=lambda path: restored.append(path) or 1):
            ekran.backup_page(self.screen)
        self.assertEqual(restored, [])

        # Moving up from "Vazgeç" to "Geri yükle" and pressing OK runs restore.
        self.play("down", "ok", "ok", "up", "ok", "back")
        with mock.patch.object(yedek, "list_backups", return_value=[snap]), \
                mock.patch.object(yedek, "restore", side_effect=lambda path: restored.append(path) or 2):
            ekran.backup_page(self.screen)
        self.assertEqual(restored, [snap])
        self.assertEqual(shown[-1][2], ekran.GOOD)


class MenuReload(Fixture):
    def test_returning_from_backup_page_reloads_history_and_does_not_overwrite_it(self):
        roms = self.root / "ROMs"
        for name in ("nes/Ada.nes", "nes/Bora.nes"):
            path = roms / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
        library = oyunlar.Library(roms, self.history, SYSTEMS)
        library.played(library.games[0], 60)  # Ada in memory and on disk

        restored_data = {"nes/Bora.nes": {"son": 5000, "sure": 600, "favori": True}}
        opened = []

        def fake_yedek(_screen):
            opened.append("yedek")
            self.write_history(restored_data)

        screen = ekran.Screen()
        screen.pads = {0: object()}
        # Settings: Görüntü(0), Ses(1), Wi-Fi(2), Kablosuz gamepad ekle(3), Kayıt yedeği(4).
        steps = iter(["down", "down", "down", "down", "ok", "back"])
        screen.actions = lambda: [next(steps)]
        pages = {"goruntu": lambda _s: None, "ses": lambda _s: None, "wifi": lambda _s: None,
                 "gamepad": lambda _s: None, "yedek": fake_yedek}
        home = menu.Menu(screen, library, pages)
        with mock.patch.object(kurulum, "state", return_value={"usb": False}):
            home.settings()

        self.assertEqual(opened, ["yedek"])
        self.assertEqual([g.title for g in library.recent()], ["Bora"])
        self.assertEqual([g.title for g in library.favourites()], ["Bora"])

        # Saving another change must preserve the restored history instead of clobbering it.
        ada = next(g for g in library.games if g.title == "Ada")
        library.toggle_favourite(ada)
        saved = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertEqual(saved["nes/Bora.nes"], restored_data["nes/Bora.nes"])
        self.assertTrue(saved["nes/Ada.nes"]["favori"])


if __name__ == "__main__":
    unittest.main()
