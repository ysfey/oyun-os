#!/usr/bin/env bats
# Runs oyun-disk apply for real on a disk image. Needs root and loop devices.

# shellcheck disable=SC2016 # the pretended tools expand these themselves
setup() {
    export PATH="$PATH:/usr/sbin:/sbin"
    root="$BATS_TEST_DIRNAME/../live/config/includes.chroot"
    tmp=$(mktemp -d)
    bin="$tmp/bin"
    mkdir -p "$bin" "$tmp/mnt"
    truncate -s 28G "$tmp/disk.img"
    sgdisk --new=1:1M:+256M --change-name=1:OYUNOS-EFI \
        --new=2:0:+2560M --change-name=2:OYUNOS-A "$tmp/disk.img" > /dev/null
    loop=$(losetup --find --show --partscan "$tmp/disk.img")

    # The real tools run; only the live medium and the restart are pretended.
    printf '#!/bin/bash\necho "%s"\n' "${loop}p2" > "$bin/findmnt"
    # Containers have no udev, so lsblk would not know the partition names there.
    cat > "$bin/lsblk" <<LSBLK
#!/bin/bash
sfdisk --json $loop | jq --argjson size "\$(blockdev --getsize64 $loop)" '{blockdevices: [{
    name: .partitiontable.device, type: "disk", size: \$size,
    children: [.partitiontable.partitions[] | {name: .node, type: "part", start,
        partn: (.node | capture("p(?<n>[0-9]+)\$").n | tonumber),
        partlabel: .name, size: (.size * 512)}]}]}'
LSBLK
    printf '#!/bin/bash\necho "$*" >> "%s/systemctl"\n' "$tmp" > "$bin/systemctl"
    # Inside a container nobody creates the device files of new partitions.
    cat > "$bin/udevadm" <<'UDEV'
#!/bin/bash
for part in /sys/class/block/loop*p*; do
    [ -e "$part" ] || continue
    device=/dev/${part##*/}
    [ -b "$device" ] || mknod "$device" b "$(cut -d: -f1 "$part/dev")" "$(cut -d: -f2 "$part/dev")" 2> /dev/null
done
true
UDEV
    chmod +x "$bin"/*
    export PATH="$bin:$PATH"
    udevadm settle
    mkdir -p /usr/local/share/oyun-os
    [ -e /usr/local/share/oyun-os/persistence.conf ] ||
        cp "$root/usr/local/share/oyun-os/persistence.conf" /usr/local/share/oyun-os/
}

teardown() {
    umount "$tmp/mnt" 2> /dev/null || true
    losetup --detach "$loop"
    rm -rf "$tmp"
}

names() { sfdisk --json "$loop" | jq -r '[.partitiontable.partitions[].name] | join(" ")'; }
label() { blkid -p -s LABEL -o value "${loop}p$1"; }

@test "creates, formats and names every partition, then restarts" {
    before=$(sha256sum < "${loop}p1")
    bash "$root/usr/local/sbin/oyun-disk" apply
    [ "$(names)" = "OYUNOS-EFI OYUNOS-A OYUNOS-B persistence OYUNLAR" ]
    [ "$(blkid -p -s TYPE -o value "${loop}p5")" = exfat ]
    mount -o ro "${loop}p4" "$tmp/mnt"
    grep -q '^/home union$' "$tmp/mnt/persistence.conf"
    umount "$tmp/mnt"
    [ "$(sha256sum < "${loop}p1")" = "$before" ]
    [ "$(cat "$tmp/systemctl")" = "--no-block reboot" ]
}

@test "the save partition is not used before it has its final name" {
    # live-boot also matches file system labels, so the label must differ.
    bash "$root/usr/local/sbin/oyun-disk" apply
    [ "$(label 4)" = kayitlar ]
}

@test "remains of an older installation are wiped before formatting" {
    # After a rewrite of the stick an old save file system sits at the same place.
    sgdisk --new=3:0:+2560M --new=4:0:+6144M "$loop" > /dev/null
    partx --update "$loop"
    udevadm settle
    mkfs.ext4 -q -F -L persistence "${loop}p4"
    sgdisk --delete=4 --delete=3 "$loop" > /dev/null
    # Without udev the kernel keeps deleted partitions until it is told.
    partx --delete --nr 3:4 "$loop" 2> /dev/null || true
    [ ! -e "/sys/class/block/${loop##*/}p4" ]
    # Stop exactly when the save partition would be formatted.
    printf '#!/bin/bash\ncase "$*" in *p4) exit 1 ;; esac\nexec %s "$@"\n' \
        "$(command -v mkfs.ext4)" > "$bin/mkfs.ext4"
    chmod +x "$bin/mkfs.ext4"
    run bash "$root/usr/local/sbin/oyun-disk" apply
    echo "$output"
    [ "$status" -ne 0 ]
    [ "$(names)" = "OYUNOS-EFI OYUNOS-A OYUNOS-B yeni-persistence" ]
    [ -z "$(label 4)" ]
}
