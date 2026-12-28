#!/bin/bash
# shellcheck disable=SC2016 # remote commands must expand on the builder
# Builds out/oyun-os.img inside the builder VM. Run from Git Bash on Windows.
# OYUNOS_TEST=1 adds key-only SSH access for automated tests. Never ship that image.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
remote=(ssh.exe -F cache/ssh_config -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=20 oyunos-builder)
test_image=${OYUNOS_TEST:-0}
mkdir -p out

esde=cache/ES-DE_x64.AppImage
[ -f "$esde" ] || curl -fL --retry 5 -o "$esde" https://packages.es-de.org/release/3.5.0/ES-DE_x64.AppImage
(cd cache && sha256sum --check ../build/checksums.sha256)

echo "Copying sources (test image: $test_image)"
tar -cf - live build/make-image.sh build/grub.cfg tests | "${remote[@]}" 'set -e
    mkdir -p oyun-os/live
    sudo rm -rf oyun-os/live/config oyun-os/live/auto
    tar -xf - -C oyun-os'

"${remote[@]}" 'mkdir -p oyun-os/live/config/includes.chroot/opt
    cat > oyun-os/live/config/includes.chroot/opt/ES-DE_x64.AppImage' < "$esde"

if [ "$test_image" = 1 ]; then
    "${remote[@]}" 'set -e
        cd oyun-os/live/config
        echo openssh-server > package-lists/test.list.chroot
        mkdir -p includes.chroot/etc/ssh/sshd_config.d
        cat > includes.chroot/etc/ssh/oyunos_test_key
        printf "AuthorizedKeysFile /etc/ssh/oyunos_test_key\nPasswordAuthentication no\n" \
            > includes.chroot/etc/ssh/sshd_config.d/10-test.conf' < cache/oyunos.key.pub
fi

echo "Building"
"${remote[@]}" 'set -e
    cd oyun-os/live
    # Windows does not keep Unix modes, so derive them: scripts are executable.
    mkdir -p config/includes.chroot
    sudo chown -R root:root config/includes.chroot
    sudo find config/includes.chroot -type d -exec chmod 755 {} +
    sudo find config/includes.chroot -type f -exec sh -c "for f; do if head -c 2 \"\$f\" | grep -q \"^#!\"; then chmod 755 \"\$f\"; else chmod 644 \"\$f\"; fi; done" sh {} +
    chmod +x auto/*
    [ ! -d config/hooks ] || find config/hooks -name "*.hook.*" -exec chmod +x {} +
    sudo lb clean > /dev/null
    lb config > /dev/null
    if ! sudo lb build > build.log 2>&1; then
        tail -40 build.log
        exit 1
    fi
    sudo rm -f live-image-amd64.hybrid.iso
    if ! sudo bash ../build/make-image.sh binary oyun-os.img > image.log 2>&1; then
        tail -20 image.log
        exit 1
    fi
    sudo IMG="$PWD/oyun-os.img" bats ../tests/image.bats
    sha256sum oyun-os.img | cut -d" " -f1 > img.sha256'

echo "Copying image back"
mkdir -p cache/incoming
# The image is mostly empty, so send it as a sparse archive.
"${remote[@]}" 'tar -C oyun-os/live -cSf - oyun-os.img' | tar -xf - -C cache/incoming
expected=$("${remote[@]}" 'cat oyun-os/live/img.sha256' | tr -d '\r\n')
actual=$(sha256sum cache/incoming/oyun-os.img | cut -d' ' -f1)
[ "$expected" = "$actual" ] || { echo "Image copy is corrupt" >&2; exit 1; }
mv cache/incoming/oyun-os.img out/oyun-os.img
echo "$actual *oyun-os.img" > out/oyun-os.img.sha256
ls -l out/oyun-os.img
