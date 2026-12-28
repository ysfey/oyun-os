# Oyun OS Aşama 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lenovo 80TV'yi USB'den açılan, televizyonda gamepad ile kullanılan ES-DE tabanlı bir konsola çeviren disk imajını üretmek.

**Architecture:** VirtualBox'taki Debian 13 derleme makinesi, bu depodaki `live-build` ayarlarından sistemi, `make-image.sh` ile GPT disk imajını üretir. Sistem parolasız oturum açar, Xorg + Openbox üzerinde ES-DE'yi başlatır. İlk açılışta USB'nin boş alanında ikinci sistem, kayıt (ext4) ve oyun (exFAT) bölümleri oluşur.

**28 Aralık değişikliği:** Kullanıcı ev ağından SSH ve güncellemeye hazır disk düzeni istedi. Görev 4A ve 4B eklendi, Görev 4, 7 ve 8 buna göre değişti. Görev 2 ve 3 metinlerindeki ISO çıktısı Görev 4A'dan sonra `out/oyun-os.img` olur. Sıra: 3, 4A, 4, 4B, 5, 6, 7, 8.

**Tech Stack:** Debian 13.8 trixie, live-build, live-boot, Xorg, Openbox, PipeWire, ES-DE 3.5.0, RetroArch 1.20.0, Bash, bats, shellcheck.

**Spec:** `docs/superpowers/specs/2026-12-28-oyun-os-design.md`

## Global Constraints

- Hedef: i5-7200U, Intel HD 620, 4 GB RAM, UEFI, 28,9 GB USB. GeForce 920M kullanılmaz.
- Laptopun iç diskine hiçbir koşulda yazılmaz.
- Normal kullanımda klavye gerekmez. Yalnızca ilk Wi-Fi ve Bluetooth ayarı gerektirebilir.
- İmaja oyun veya BIOS dosyası konmaz.
- Masaüstü ortamı ve web tarayıcısı kurulmaz.
- Mevcut `Arch-Oyun` sanal makinesine dokunulmaz.
- KIOXIA USB'ye yazmadan önce kullanıcıdan ayrıca onay alınır.
- SSH yalnızca yerel ağdan, yalnızca anahtarla ve yalnızca `oyuncu` hesabıyla çalışır. Özel anahtar `cache/` dışına çıkmaz.
- İndirilen her dosyanın özeti `build/checksums.sha256` içinde sabitlenir. Uyuşmazlık derlemeyi durdurur.
- Betikler `set -euo pipefail` kullanır ve `shellcheck` uyarısı vermez.

## Review Focus

1. Laptopun iç diski veya ikinci bir USB de takılıyken ilk açılış: yalnızca açılış USB'si değişir. (Görev 4)
2. Bölüm oluşturulurken elektrik kesilirse: sonraki açılış var olan bölümü biçimlendirmez, menü yine gelir. (Görev 4)
3. HDMI açılıştan sonra takılır veya çıkarılırsa: görüntü ve ses birkaç saniyede doğru yere geçer. (Görev 5)
4. Oyun bölümü boş veya Windows'ta düzgün çıkarılmamışsa: menü yine açılır. (Görev 6)
5. ES-DE çökerse: siyah ekran kalmaz, menü yeniden başlar. (Görev 3)

## Dosya yapısı

| Yol | Görevi |
|---|---|
| `build/vm-create.ps1` | Derleme makinesini kurar |
| `build/build-iso.sh` | Dış dosyaları indirir, `lb build` çalıştırır |
| `build/test-vm.ps1` | ISO'yu USB benzeri bir diske çevirip test makinesinde açar |
| `build/checksums.sha256` | Dış dosyaların özetleri |
| `live/auto/config` | `live-build` seçenekleri |
| `live/config/package-lists/konsol.list.chroot` | Paket listesi |
| `live/config/includes.chroot/` | Sisteme kopyalanan ayarlar ve betikler (aşağıda `ROOT/`) |
| `live/config/hooks/normal/` | ES-DE'yi ve servisleri kuran kancalar |
| `tests/` | bats testleri ve `lsblk` örnekleri |

---

### Task 1: Debian derleme makinesi

**Files:** Create `build/vm-create.ps1`, `.gitignore`

**Interfaces:** Produces: `ssh oyunos-builder` ile erişilen, `/home/builder/oyun-os` altında depo kopyası bulunan makine.

- [ ] **Step 1:** Depoda `git init` çalıştır. `.gitignore`: `out/`, `cache/`, `*.iso`, `*.vdi`, `*.key`. Spec ve planı commit et.
- [ ] **Step 2:** `debian-13.8.0-amd64-netinst.iso` dosyasını `cdimage.debian.org` üzerinden indir. SHA256 beklenen: `3770c7a54890f7574a68a8b402e553806a81d6bccfb379554caad3a9a857931e`.
- [ ] **Step 3:** `vm-create.ps1`: `OyunOS-Builder` adlı makine, 4 CPU, 6144 MB RAM, 50 GB dinamik disk, EFI. `VBoxManage unattended install` ile kurulum. SSH yalnızca `127.0.0.1:2222`, yalnızca bu iş için üretilen anahtarla. Aynı adda makine varsa betik değişiklik yapmadan durur.
- [ ] **Step 4:** Makineye `live-build bats shellcheck git exfatprogs gdisk parted curl` kur.
- [ ] **Step 5:** Doğrula: `ssh oyunos-builder 'lb --version && . /etc/os-release && echo $VERSION_CODENAME'`. Beklenen: sürüm numarası ve `trixie`.
- [ ] **Step 6:** Commit: `build: add Debian builder VM script`

### Task 2: Açılan en küçük ISO

**Files:** Create `live/auto/config`, `live/config/package-lists/konsol.list.chroot`, `build/build-iso.sh`, `build/test-vm.ps1`

**Interfaces:**
- Produces: `build-iso.sh` çıktısı `out/oyun-os.iso`.
- Produces: `test-vm.ps1 [-ExtraDisk] [-Fresh]`, `OyunOS-Test` makinesini 4096 MB RAM ve 2 CPU ile açar. SSH: `127.0.0.1:2223`, yalnızca `OYUNOS_TEST=1` ile derlenen imajda.

- [ ] **Step 1:** `live/auto/config`: `--distribution trixie --architectures amd64 --binary-images iso-hybrid --bootloaders grub-efi --archive-areas "main contrib non-free non-free-firmware"`, açılış parametreleri `boot=live components persistence quiet splash username=oyuncu`, GRUB beklemesi 0.
- [ ] **Step 2:** Paket listesi: çekirdek, `live-boot`, `live-config-systemd`, `network-manager`, `bluez`, `firmware-iwlwifi`, `firmware-realtek`, `firmware-misc-nonfree`, `firmware-intel-graphics`, `firmware-sof-signed`, `intel-media-va-driver`, `mesa-vulkan-drivers`, `systemd-zram-generator`, `exfatprogs`, `gdisk`, `parted`.
- [ ] **Step 3:** `build-iso.sh` yaz, ISO'yu derle.
- [ ] **Step 4:** `test-vm.ps1` ISO'nun ham kopyasını 28,9 GB'a uzatıp VDI yapar ve sabit disk olarak bağlar. DVD olarak bağlamak USB davranışını göstermez.
- [ ] **Step 5:** Doğrula: `ssh oyunos-test 'findmnt -no SOURCE /run/live/medium; whoami'`. Beklenen: `/dev/sda1` ve `oyuncu`.
- [ ] **Step 6:** Commit: `feat: bootable live image`

### Task 3: Parolasız açılıp ES-DE'ye girme

**Files:** Create `live/config/hooks/normal/0500-es-de.hook.chroot`, `ROOT/usr/local/bin/oyun-session`, `ROOT/etc/systemd/system/getty@tty1.service.d/autologin.conf`, `ROOT/usr/share/plymouth/themes/oyun-os/`; Test `tests/session.bats`

**Interfaces:** Produces: `oyun-session`, X oturumunun ana süreci. ES-DE sıfırdan farklı kodla kapanırsa 2 saniye sonra yeniden başlatır. Test için `ESDE_BIN` ve `MAX_RESTARTS` ortam değişkenlerini okur.

- [ ] **Step 1:** Testleri yaz: `restarts ES-DE after a crash` (sahte ES-DE önce 1, sonra 0 döner; çalışma sayısı 2) ve `gives up with a visible message after 5 crashes in 60 seconds` (çıktıda günlük dosyasının yolu geçer).
- [ ] **Step 2:** `bats tests/session.bats` çalıştır. Beklenen: FAIL.
- [ ] **Step 3:** `oyun-session` yaz. Pakete `xserver-xorg-core xinit openbox xterm plymouth pipewire-audio wireplumber retroarch` ekle.
- [ ] **Step 4:** ES-DE 3.5.0 AppImage'ını `packages.es-de.org` üzerinden indir, yayımlanan MD5 `f1b13e453d62ca1842c1253e20e37a0a` ile karşılaştır, SHA256'sını sabitle. Kanca, AppImage'ı `/opt/es-de` altına açar. Böylece FUSE gerekmez.
- [ ] **Step 5:** Geçici metin logolu Plymouth teması ekle.
- [ ] **Step 6:** Testleri çalıştır. Beklenen: PASS. ISO'yu derle, ekran görüntüsünde ES-DE'yi ve menüden kapatmanın makineyi kapattığını doğrula.
- [ ] **Step 7:** Commit: `feat: boot straight into ES-DE`

### Task 4A: İki sistemli disk imajı

**Files:** Modify `build/make-image.sh`, `build/build-iso.sh`, `build/test-vm.ps1`; Create `build/grub.cfg`; Test `tests/image.bats`

**Interfaces:**
- Produces: `make-image.sh BINARY_DIR OUTPUT_IMG`, `out/oyun-os.img`. GPT bölüm adları: `OYUNOS-EFI` (256 MiB FAT32), `OYUNOS-A` (2,5 GiB ext4, içinde `live/`).
- Produces: ESP'de `/EFI/BOOT/BOOTX64.EFI`, `grub.cfg` ve `grubenv`. `grubenv` içindeki `yuva` değişkeni `A` veya `B` olur, yoksa `A` kullanılır. Çekirdek satırına `live-media=/dev/disk/by-partlabel/OYUNOS-<yuva>` eklenir.

- [ ] **Step 1:** Testleri yaz: `image has a valid GPT with OYUNOS-EFI and OYUNOS-A`; `EFI partition contains the default UEFI boot file`; `slot A contains kernel, initrd and squashfs`; `system fills at most 80 percent of slot A`; `adding slot B, save and game partitions leaves EFI and slot A unchanged`; `grub.cfg passes grub-script-check`.
- [ ] **Step 2:** `bats tests/image.bats` çalıştır. Beklenen: FAIL.
- [ ] **Step 3:** İmajı `sgdisk`, `mkfs.vfat`, `mtools` ve `mkfs.ext4 -d` ile, blok aygıtı bağlamadan üret. Seçilen yuvada çekirdek yoksa `grub.cfg` diğer yuvayı dener.
- [ ] **Step 4:** Testleri çalıştır. Beklenen: PASS. Test makinesinde `findmnt -no SOURCE /run/live/medium` çıktısı `OYUNOS-A` bölümü olsun.
- [ ] **Step 5:** Commit: `feat: disk image with two system slots`

### Task 4: İkinci sistem, kayıt ve oyun bölümleri

**Files:** Create `ROOT/usr/local/sbin/oyun-disk`, `ROOT/etc/systemd/system/oyun-disk.service`; Test `tests/disk.bats`, `tests/fixtures/lsblk-*.json`

**Interfaces:**
- Produces: `oyun-disk plan`, hedef diski ve yapılacak bölümleri yazar, hiçbir şeyi değiştirmez.
- Produces: `oyun-disk apply`, planı uygular ve yeniden başlatır.
- Produces: `OYUNOS-B` adlı 2,5 GiB boş ext4, `persistence` etiketli 6 GiB ext4 ve kalan alanda `OYUNLAR` etiketli exFAT. Oyunlar `/media/oyunlar/ROMs` altında görünür.

Hedef disk yalnızca `/run/live/medium` kaynağının üst diskidir. Aşağıdakilerin herhangi birinde betik hiçbir şey yazmadan 0 koduyla çıkar ve nedenini günlüğe yazar: kaynak bulunamadı, aygıt türü `disk` değil, diskte `OYUNOS-EFI`, `OYUNOS-A`, `OYUNOS-B`, `persistence` ve `OYUNLAR` dışında bir bölüm var, eksik bölümler için sonda 12 GiB'tan az boşluk var.

- [ ] **Step 1:** Testleri yaz: `selects only the live medium disk`, `ignores internal NVMe and SATA disks`, `ignores a second USB drive`, `refuses when booted from DVD`, `refuses unknown extra partitions`, `does not reformat existing OYUNOS-B, persistence or OYUNLAR`, `creates only the missing partition after an interrupted run`.
- [ ] **Step 2:** `bats tests/disk.bats` çalıştır. Beklenen: FAIL.
- [ ] **Step 3:** `oyun-disk` yaz. `persistence.conf` içeriği: `/home union`, `/etc/NetworkManager/system-connections union`, `/var/lib/bluetooth union`, `/var/lib/oyun-ssh union`.
- [ ] **Step 4:** Testleri çalıştır. Beklenen: PASS.
- [ ] **Step 5:** `test-vm.ps1 -ExtraDisk -Fresh` ile ikinci diskin SHA256'sını önce ve sonra karşılaştır. Beklenen: aynı.
- [ ] **Step 6:** `/home/oyuncu/deneme` dosyası oluştur, yeniden başlat. Beklenen: dosya duruyor.
- [ ] **Step 7:** A bölümünün içeriğini B'ye kopyala, `yuva=B` yap, yeniden başlat. Beklenen: `/run/live/medium` kaynağı `OYUNOS-B`, ES-DE açık, `/home/oyuncu/deneme` duruyor. `yuva=A` ile geri dön ve aynı denetimi yap.
- [ ] **Step 8:** Commit: `feat: create second slot, save and game partitions on first boot`

### Task 4B: Ev ağından SSH

**Files:** Create `ROOT/etc/ssh/sshd_config.d/10-oyun.conf`, `ROOT/etc/nftables.conf`, `ROOT/etc/systemd/system/oyun-ssh-key.service`; Modify `build/build-iso.sh`, `konsol.list.chroot`; Test `tests/ssh.bats`

**Interfaces:**
- Consumes: Görev 4'teki kalıcı `/var/lib/oyun-ssh`.
- Produces: `cache/konsol.key` (derleme bilgisayarında üretilir) ve imajda `/etc/ssh/oyun_authorized_keys`. `OYUNOS_TEST` anahtarı kaldırılır, testler gerçek sürüm imajında bu anahtarla çalışır.

- [ ] **Step 1:** Testleri yaz. `sshd -T` çıktısı: `passwordauthentication no`, `kbdinteractiveauthentication no`, `permitrootlogin no`, `allowusers oyuncu`, `authorizedkeysfile /etc/ssh/oyun_authorized_keys`, `hostkey /var/lib/oyun-ssh/ssh_host_ed25519_key`. `nft -c -f` hatasız; 22 numaralı kapı yalnızca doğrudan bağlı alt ağdaki özel IPv4 adreslerine açık. Depoda ve imajda özel anahtar yok.
- [ ] **Step 2:** Beklenen FAIL'i gör, dosyaları yaz, PASS'i gör.
- [ ] **Step 3:** Test makinesinde doğrula: konsol anahtarıyla giriş olur; parola, başka anahtar ve root reddedilir; ağ ad alanı ile verilen genel bir kaynak adresinden bağlantı kurulamaz; konsolun kimlik anahtarı yeniden başlatınca değişmez.
- [ ] **Step 4:** Commit: `feat: key-only SSH from the local network`

### Task 5: Televizyon, ses ve kapak

**Files:** Create `ROOT/usr/local/bin/oyun-display`, `ROOT/etc/udev/rules.d/90-oyun-display.rules`, `ROOT/etc/systemd/logind.conf.d/kapak.conf`; Test `tests/display.bats`

**Interfaces:** Produces: `oyun-display choose`, standart girdiden `xrandr` çıktısı okur, `<çıkış> <mod>` yazar. `oyun-display apply` bunu uygular ve varsayılan sesi eşleştirir. `oyun-session` başlarken `apply` çağırır.

- [ ] **Step 1:** Testleri yaz: HDMI takılı ve 1080p varsa `HDMI-1 1920x1080`; HDMI 1080p desteklemiyorsa HDMI'nin tercih edilen modu; HDMI yoksa `eDP-1 1366x768`.
- [ ] **Step 2:** Beklenen FAIL'i gör, betiği yaz, PASS'i gör.
- [ ] **Step 3:** `HandleLidSwitch`, `HandleLidSwitchExternalPower` ve `HandleLidSwitchDocked` değerlerini `ignore` yap. Ekran koruyucuyu ve DPMS'i kapat.
- [ ] **Step 4:** Commit: `feat: TV output, HDMI audio and closed-lid use`

### Task 6: Emülatörler ve gamepad

**Files:** Create `ROOT/etc/skel/ES-DE/custom_systems/es_systems.xml`, `ROOT/etc/skel/.config/retroarch/retroarch.cfg`, `ROOT/etc/skel/ES-DE/settings/es_settings.xml`, `ROOT/usr/local/bin/oyun-ayar`; Test `tests/systems.bats`

**Interfaces:** Consumes: `/media/oyunlar/ROMs`. Produces: `nes`, `snes`, `megadrive`, `gba`, `psx` sistemleri ve klavyeyle Wi-Fi/Bluetooth ayarı açan `Ayarlar` girdisi.

| Sistem | Çekirdek | Kaynak |
|---|---|---|
| nes | nestopia | Debian `libretro-nestopia` |
| snes | snes9x | Debian `libretro-snes9x` (non-free) |
| megadrive | genesis_plus_gx | Debian `libretro-genesisplusgx` (non-free) |
| gba | mgba | Debian `libretro-mgba` |
| psx | pcsx_rearmed | `buildbot.libretro.com`, SHA256 sabitlenir |

- [ ] **Step 1:** Testleri yaz: XML'de tam olarak bu 5 oyun sistemi var; her komuttaki çekirdek dosyası imajda bulunuyor; boş `ROMs` klasöründe 5 alt klasör oluşturuluyor; `OYUNLAR` bağlanamazsa `oyun-session` yine ES-DE'yi açıyor.
- [ ] **Step 2:** Beklenen FAIL'i gör, dosyaları yaz, PASS'i gör.
- [ ] **Step 3:** `retroarch.cfg`: `input_quit_gamepad_combo = "4"` (Start + Select), `quit_press_twice = "false"`, `input_max_users = "2"`, `video_fullscreen = "true"`, `savefile_directory` ve `savestate_directory` ext4 üzerindeki `/home/oyuncu/kayitlar` altında, `autosave_interval = "10"`.
- [ ] **Step 4:** Serbest lisanslı bir NES test ROM'u ile sanal makinede oyunu aç, kapat, menüye döndüğünü doğrula. ROM imaja ve depoya konmaz.
- [ ] **Step 5:** Commit: `feat: emulators and gamepad defaults`

### Task 7: Bütün sistem testi

**Files:** Create `tests/smoke.sh`, `docs/lenovo-test.md`, `README.md`

- [ ] **Step 1:** `smoke.sh` test makinesinde şunları denetler: ES-DE çalışıyor; başarısız systemd servisi yok; beş bölüm var, kayıt ve oyun bölümleri bağlı; SSH'e parolayla girilemiyor; menüde kullanılan RAM 1,5 GB'ın altında; masaüstü ortamı ve tarayıcı paketi yok.
- [ ] **Step 2:** Son imajı derle. `tests/ssh.bats` denetimlerini bu imajda yinele. Üç soğuk açılış yap, hepsinde menü gelsin.
- [ ] **Step 3:** `lenovo-test.md`: USB'den açma, HDMI görüntü ve ses, HDMI'yi takıp çıkarma, Wi-Fi, Wi-Fi üzerinden SSH, Bluetooth, iki gamepad, kapak, 30 dakika oyunda sıcaklık ve hız, ani kapatma sonrası kayıtlar.
- [ ] **Step 4:** `README.md`: derleme, oyun kopyalama, SSH ile bağlanma, tam imajı yeniden yazmadan önce yedek alma.
- [ ] **Step 5:** Commit: `test: end-to-end checks and hardware checklist`

### Task 8: USB'ye yazma ve Lenovo denemesi

- [ ] **Step 1:** Dur. Kullanıcıdan KIOXIA USB'nin silinmesi için onay iste.
- [ ] **Step 2:** Diski numarasıyla değil yerel `cache/usb.txt` dosyasındaki seri numarası, boyutu (`30991859712`) ve USB türüyle seç. Yaz, geri oku, SHA256'yı `oyun-os.img` ile karşılaştır.
- [ ] **Step 3:** Kullanıcı `docs/lenovo-test.md` listesini Lenovo'da uygular. Sonuçları dosyaya işle, sorunları düzelt.
