#!/bin/bash
# shellcheck disable=SC2016 # remote commands must expand on the builder
# Builds out/oyun-os.iso inside the builder VM. Run from Git Bash on Windows.
# OYUNOS_TEST=1 adds key-only SSH access for automated tests. Never ship that image.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
remote=(ssh.exe -F cache/ssh_config -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=20 oyunos-builder)
test_image=${OYUNOS_TEST:-0}
mkdir -p out

echo "Copying sources (test image: $test_image)"
tar -cf - live build/make-image.sh tests | "${remote[@]}" 'set -e
    mkdir -p oyun-os/live
    sudo rm -rf oyun-os/live/config oyun-os/live/auto
    tar -xf - -C oyun-os'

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
    if ! sudo bash ../build/make-image.sh binary oyun-os.iso > image.log 2>&1; then
        tail -20 image.log
        exit 1
    fi
    sudo ISO="$PWD/oyun-os.iso" bats ../tests/image.bats
    sha256sum oyun-os.iso | cut -d" " -f1 > iso.sha256'

echo "Copying ISO back"
"${remote[@]}" 'cat oyun-os/live/oyun-os.iso' > out/oyun-os.iso.part
expected=$("${remote[@]}" 'cat oyun-os/live/iso.sha256' | tr -d '\r\n')
actual=$(sha256sum out/oyun-os.iso.part | cut -d' ' -f1)
[ "$expected" = "$actual" ] || { echo "ISO copy is corrupt" >&2; exit 1; }
mv out/oyun-os.iso.part out/oyun-os.iso
echo "$actual *oyun-os.iso" > out/oyun-os.iso.sha256
ls -l out/oyun-os.iso
