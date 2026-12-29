#!/bin/bash
# Builds oyun-os.img on Debian 13 as root. Used by the cloud build.
# SSH_PUBKEY is the public key that may log in; without it the image has no SSH access.
# Usage: build-live.sh OUTPUT_DIR
set -euo pipefail

output=$(realpath "$1")
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export DEBIAN_FRONTEND=noninteractive

apt-get update -q
apt-get install -y -q --no-install-recommends \
    live-build bats shellcheck curl ca-certificates jq rsync xz-utils zstd \
    dosfstools mtools e2fsprogs exfatprogs gdisk fdisk parted grub-common cpio file \
    openssh-server nftables 7zip git libxml2-utils gettext \
    python3-pygame python3-dbus python3-gi python3-dbusmock fonts-dejavu-core

cd "$root"
mapfile -t scripts < <(grep -rlE '^#!/bin/(ba)?sh' live/config/includes.chroot)
shellcheck build/*.sh tests/*.bats live/config/hooks/normal/*.chroot "${scripts[@]}"
bats tests/apply.bats tests/session.bats tests/disk.bats tests/ssh.bats tests/display.bats \
    tests/systems.bats tests/kur.bats tests/izle.bats
python3 tests/test_ekran.py
python3 tests/test_menu.py
python3 tests/test_gonder.py
python3 tests/test_gamepad_bt.py > /dev/null

# Build in a scratch copy so root-owned files never end up in the checkout.
work=$(mktemp -d)
cp -r live "$work/live"
cd "$work/live"
files=config/includes.chroot
mkdir -p "$files/opt"
curl -fL --retry 5 -o "$files/opt/ES-DE_x64.AppImage" \
    https://packages.es-de.org/release/3.5.0/ES-DE_x64.AppImage
(cd "$files/opt" && sha256sum --check --ignore-missing "$root/build/checksums.sha256")

# Debian has no PlayStation core, so take it from a fixed RetroArch release.
downloads=$(mktemp -d)
curl -fsSL --retry 5 -o "$downloads/RetroArch_cores.7z" \
    https://buildbot.libretro.com/stable/1.22.2/linux/x86_64/RetroArch_cores.7z
(cd "$downloads" && sha256sum --check --ignore-missing "$root/build/checksums.sha256")
cores="$files/usr/lib/x86_64-linux-gnu/libretro"
mkdir -p "$cores"
7z e -bd -y -o"$cores" "$downloads/RetroArch_cores.7z" -r pcsx_rearmed_libretro.so > /dev/null
test -s "$cores/pcsx_rearmed_libretro.so"

# StreamHub (films and series) runs on castLabs' Electron, which can play protected streams.
curl -fsSL --retry 5 -o "$downloads/electron-linux-x64.zip" \
    "https://github.com/castlabs/electron-releases/releases/download/v45.5.0%2Bwvcus/electron-v45.5.0+wvcus-linux-x64.zip"
(cd "$downloads" && sha256sum --check --ignore-missing "$root/build/checksums.sha256")
7z x -bd -y -o"$files/opt/streamhub" "$downloads/electron-linux-x64.zip" > /dev/null
test -s "$files/opt/streamhub/electron"

# Button layouts of known controllers, version 1.22.0. Git checks the content.
git init -q "$downloads/autoconfig"
git -C "$downloads/autoconfig" fetch -q --depth 1 \
    https://github.com/libretro/retroarch-joypad-autoconfig 38cf938bba0adbde375972053068f10d955a9d14
git -C "$downloads/autoconfig" checkout -q FETCH_HEAD
mkdir -p "$files/usr/share/libretro/autoconfig"
cp -r "$downloads/autoconfig/udev" "$files/usr/share/libretro/autoconfig/"
cp "$downloads/autoconfig/COPYING" "$files/usr/share/libretro/autoconfig/"
rm -rf "$downloads"

# Turkish texts for the menu.
msgfmt --check-format -o "$files/usr/local/share/oyun-os/menu/tr.mo" "$root/build/tr.po"

if [ -n "${SSH_PUBKEY:-}" ]; then
    mkdir -p "$files/etc/ssh"
    echo "$SSH_PUBKEY" > "$files/etc/ssh/oyun_authorized_keys"
fi

# Windows does not keep Unix modes, so derive them: scripts are executable.
chown -R root:root "$files"
find "$files" -type d -exec chmod 755 {} +
while IFS= read -r -d '' path; do
    if [ "$(head -c 2 "$path" | tr -d '\0')" = '#!' ]; then mode=755; else mode=644; fi
    chmod "$mode" "$path"
done < <(find "$files" -type f -print0)
chmod +x auto/* config/hooks/normal/*.chroot

lb config > /dev/null
if ! lb build > "$output/build.log" 2>&1; then
    tail -n 60 "$output/build.log"
    exit 1
fi
bash "$root/build/make-image.sh" binary "$output/oyun-os.img"
IMG="$output/oyun-os.img" bats "$root/tests/image.bats"

cd "$output"
sha256sum oyun-os.img > oyun-os.img.sha256
zstd -q -T0 -3 --rm oyun-os.img
ls -l
