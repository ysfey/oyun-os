#!/usr/bin/env bats
# Checks that the disk image works when written to a USB stick. Needs root.
# Usage: sudo IMG=/path/to/oyun-os.img bats tests/image.bats

setup() {
    export PATH="$PATH:/usr/sbin:/sbin"
    : "${IMG:?set IMG to the image path}"
    mnt=$(mktemp -d)
}

teardown() {
    if mountpoint -q "$mnt"; then umount "$mnt"; fi
    rmdir "$mnt"
}

partitions() { sfdisk --json "$1" | jq "$2"; }

mount_partition() {
    local start size
    start=$(partitions "$IMG" ".partitiontable.partitions[$1].start")
    size=$(partitions "$IMG" ".partitiontable.partitions[$1].size")
    mount -o "ro,loop,offset=$((start * 512)),sizelimit=$((size * 512))" "$IMG" "$mnt"
}

@test "image has a valid GPT with LOS-EFI and LOS-A" {
    run sgdisk --verify "$IMG"
    [[ "$output" == *"No problems found"* ]]
    [ "$(sfdisk --json "$IMG" | jq -c '[.partitiontable.partitions[].name]')" = '["LOS-EFI","LOS-A"]' ]
    [ "$(sfdisk --json "$IMG" | jq -r '.partitiontable.partitions[0].type')" = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B" ]
    [ "$(partitions "$IMG" '.partitiontable.partitions[0].size')" -eq $((256 * 2048)) ]
    [ "$(partitions "$IMG" '.partitiontable.partitions[1].size')" -eq $((2560 * 2048)) ]
}

@test "EFI partition contains the default UEFI boot file and the slot choice" {
    mount_partition 0
    [ "$(find "$mnt" -ipath '*/efi/boot/bootx64.efi' | wc -l)" -eq 1 ]
    [ "$(find "$mnt" -ipath '*/efi/boot/grubx64.efi' | wc -l)" -eq 1 ]
    grub-script-check "$mnt/boot/grub/grub.cfg"
    [ "$(grub-editenv "$mnt/boot/grub/grubenv" list)" = "yuva=A" ]
}

@test "slot A contains kernel, initrd, squashfs and its boot entry" {
    mount_partition 1
    [ -s "$mnt/live/vmlinuz" ]
    [ -s "$mnt/live/initrd.img" ]
    [ -s "$mnt/live/filesystem.squashfs" ]
    grub-script-check "$mnt/live/slot.cfg"
    grep -q 'boot=live .*persistence .*username=oyuncu' "$mnt/live/slot.cfg"
}

@test "shutting down never waits for a key press" {
    mount_partition 1
    grep -qw noeject "$mnt/live/slot.cfg"
}

@test "system fills at most 80 percent of slot A" {
    mount_partition 1
    [ "$(df --output=pcent "$mnt" | tail -1 | tr -dc 0-9)" -le 80 ]
}

@test "adding slot B, save and game partitions leaves EFI and slot A unchanged" {
    disk=$(mktemp -p "${TMPDIR:-/var/tmp}")
    cp --sparse=always "$IMG" "$disk"
    truncate -s 30991859712 "$disk"
    end=$(partitions "$IMG" '.partitiontable.partitions | map(.start + .size) | max')
    before=$(head -c $((end * 512)) "$disk" | tail -c +1048577 | sha256sum)
    sgdisk --move-second-header --new=3:0:+2560M --new=4:0:+6G --new=5:0:0 "$disk" > /dev/null
    after=$(head -c $((end * 512)) "$disk" | tail -c +1048577 | sha256sum)
    run sgdisk --verify "$disk"
    count=$(partitions "$disk" '.partitiontable.partitions | length')
    rm -f "$disk"
    [[ "$output" == *"No problems found"* ]]
    [ "$count" -eq 5 ]
    [ "$before" = "$after" ]
}

@test "every persistent folder exists in the system" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(while read -r folder _; do
        [ -d "$root$folder" ] || echo "$folder"
    done < "$root/usr/local/share/oyun-os/persistence.conf")
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
}

@test "the image contains no private SSH key" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    found=$(grep -rlE -e '-----BEGIN [A-Z ]*PRIVATE KEY-----' "$root/etc" "$root/root" "$root/home" "$root/var/lib" || true)
    umount "$root"
    rmdir "$root"
    [ -z "$found" ] || { echo "found: $found"; false; }
}

@test "every emulator core and the controller layouts are in the image" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(grep -oE '/usr/lib/[^ ]+_libretro\.so' "$root/etc/skel/ES-DE/custom_systems/es_systems.xml" |
        while read -r core; do [ -s "$root$core" ] || echo "$core"; done)
    layouts=$(find "$root/usr/share/libretro/autoconfig/udev" -name '*.cfg' | wc -l)
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
    [ "$layouts" -gt 100 ]
}

@test "booting never mounts other disks to look for saves" {
    mount_partition 1
    grep -q ' persistence persistence-storage=filesystem ' "$mnt/live/slot.cfg"
}

@test "Wi-Fi works with Intel, Realtek and Atheros cards" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(for path in usr/sbin/wpa_supplicant usr/lib/firmware/ath10k usr/lib/firmware/rtlwifi; do
        [ -e "$root/$path" ] || echo "$path"
    done
    compgen -G "$root/usr/lib/firmware/iwlwifi-*" > /dev/null || echo iwlwifi)
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
}

@test "the console is called LOS" {
    mount_partition 1
    grep -q '^menuentry "Loser OS"' "$mnt/live/slot.cfg"
    grep -q ' hostname=los ' "$mnt/live/slot.cfg"
}

@test "the menu is Turkish and the gamepad screens can start" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(for path in usr/lib/locale/sv_SE.utf8 usr/lib/python3/dist-packages/pygame \
        usr/lib/python3/dist-packages/dbus usr/lib/python3/dist-packages/gi \
        usr/share/fonts/truetype/dejavu/DejaVuSans.ttf usr/local/lib/oyun-os/gamepad_bt.py; do
        [ -e "$root/$path" ] || echo "$path"
    done
    [ -x "$root/usr/local/bin/oyun-ekran" ] || echo oyun-ekran
    cmp "$root/usr/local/share/oyun-os/menu/tr.mo" \
        "$root/opt/AppDir/usr/share/es-de/resources/locale/sv_SE/LC_MESSAGES/sv_SE.mo" >&2 || echo tr.mo)
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
}

@test "StreamHub can start" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(for path in opt/streamhub/electron usr/local/bin/oyun-izle; do
        [ -x "$root/$path" ] || echo "$path"
    done
    [ -u "$root/opt/streamhub/chrome-sandbox" ] || echo chrome-sandbox
    for path in opt/streamhub/app/main.js opt/streamhub/app/renderer/tv.js usr/lib/x86_64-linux-gnu/libgtk-3.so.0; do
        [ -e "$root/$path" ] || echo "$path"
    done)
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
}

@test "Xbox 360 mode gamepads, zram, clock and sound have what they need" {
    mount_partition 1
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    missing=$(for name in xpad zram; do
        find "$root/usr/lib/modules" -name "$name.ko*" | grep -q . || echo "$name"
    done
    for path in usr/sbin/mkfs.vfat usr/bin/efibootmgr usr/bin/qrencode usr/bin/rsync \
        usr/lib/systemd/system-generators/zram-generator usr/libexec/rtkit-daemon \
        etc/systemd/system/sysinit.target.wants/systemd-timesyncd.service; do
        [ -e "$root/$path" ] || [ -L "$root/$path" ] || echo "$path"
    done)
    umount "$root"
    rmdir "$root"
    [ -z "$missing" ] || { echo "missing: $missing"; false; }
}

@test "language, time zone and keyboard are settled in the image" {
    mount_partition 1
    grep -rq 'nocomponents=locales,tzdata,keyboard-configuration' "$mnt"/boot "$mnt"/*.cfg 2> /dev/null ||
        grep -rq --include='*.cfg' 'nocomponents=locales,tzdata,keyboard-configuration' "$mnt"
    root=$(mktemp -d)
    mount -o ro,loop "$mnt/live/filesystem.squashfs" "$root"
    wrong=$([ "$(readlink "$root/etc/localtime")" = /usr/share/zoneinfo/Europe/Istanbul ] || echo localtime
        grep -qx 'LANG=tr_TR.UTF-8' "$root/etc/default/locale" || echo locale
        grep -qx 'XKBLAYOUT="tr"' "$root/etc/default/keyboard" || echo keyboard
        LC_ALL=C grep -qa 'tr_TR.utf8' "$root/usr/lib/locale/locale-archive" || echo locale-archive
        [ "$(tail -n 1 "$root/etc/adjtime")" = LOCAL ] || echo adjtime)
    umount "$root"
    rmdir "$root"
    [ -z "$wrong" ] || { echo "wrong: $wrong"; false; }
}
