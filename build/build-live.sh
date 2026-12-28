#!/bin/bash
# Builds oyun-os.img on Debian 13 as root. Used by the cloud build.
# TEST_SSH_PUBKEY adds key-only SSH access for automated tests. Never ship that image.
# Usage: build-live.sh OUTPUT_DIR
set -euo pipefail

output=$(realpath "$1")
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export DEBIAN_FRONTEND=noninteractive

apt-get update -q
apt-get install -y -q --no-install-recommends \
    live-build bats shellcheck curl ca-certificates jq rsync xz-utils zstd \
    dosfstools mtools e2fsprogs exfatprogs gdisk fdisk parted grub-common cpio file

cd "$root"
shellcheck build/*.sh tests/*.bats live/config/hooks/normal/*.chroot \
    live/config/includes.chroot/usr/local/*bin/*
bats tests/session.bats tests/disk.bats

# Build in a scratch copy so root-owned files never end up in the checkout.
work=$(mktemp -d)
cp -r live "$work/live"
cd "$work/live"
files=config/includes.chroot
mkdir -p "$files/opt"
curl -fL --retry 5 -o "$files/opt/ES-DE_x64.AppImage" \
    https://packages.es-de.org/release/3.5.0/ES-DE_x64.AppImage
(cd "$files/opt" && sha256sum --check "$root/build/checksums.sha256")

if [ -n "${TEST_SSH_PUBKEY:-}" ]; then
    echo openssh-server > config/package-lists/test.list.chroot
    mkdir -p "$files/etc/ssh/sshd_config.d"
    echo "$TEST_SSH_PUBKEY" > "$files/etc/ssh/oyunos_test_key"
    printf 'AuthorizedKeysFile /etc/ssh/oyunos_test_key\nPasswordAuthentication no\n' \
        > "$files/etc/ssh/sshd_config.d/10-test.conf"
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
