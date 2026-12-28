#!/usr/bin/env bats
# Checks that the image works when written to a USB stick. Needs root.
# Usage: sudo ISO=/path/to/image.iso bats tests/image.bats

setup() {
    export PATH="$PATH:/usr/sbin:/sbin"
    : "${ISO:?set ISO to the image path}"
}

@test "image has a valid GPT with a system and an EFI partition" {
    run sgdisk --verify "$ISO"
    [ "$status" -eq 0 ]
    [[ "$output" == *"No problems found"* ]]
    run sfdisk --json "$ISO"
    [ "$status" -eq 0 ]
    [ "$(jq '.partitiontable.partitions | length' <<< "$output")" -eq 2 ]
    [ "$(jq -r '.partitiontable.partitions[1].type' <<< "$output")" = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B" ]
}

@test "EFI partition contains the default UEFI boot file" {
    start=$(sfdisk --json "$ISO" | jq '.partitiontable.partitions[1].start')
    mnt=$(mktemp -d)
    mount -o "ro,loop,offset=$((start * 512))" -t vfat "$ISO" "$mnt"
    found=$(find "$mnt" -ipath '*/efi/boot/bootx64.efi' | wc -l)
    umount "$mnt"
    rmdir "$mnt"
    [ "$found" -eq 1 ]
}

@test "adding save and game partitions leaves the system partitions unchanged" {
    disk=$(mktemp -p "${TMPDIR:-/var/tmp}")
    cp --sparse=always "$ISO" "$disk"
    truncate -s 30991859712 "$disk"
    end=$(sfdisk --json "$ISO" | jq '.partitiontable.partitions | map(.start + .size) | max')
    before=$(head -c $((end * 512)) "$disk" | tail -c +32769 | sha256sum)
    sgdisk --move-second-header --new=3:0:+6G --new=4:0:0 "$disk" > /dev/null
    after=$(head -c $((end * 512)) "$disk" | tail -c +32769 | sha256sum)
    run sgdisk --verify "$disk"
    count=$(sfdisk --json "$disk" | jq '.partitiontable.partitions | length')
    rm -f "$disk"
    [[ "$output" == *"No problems found"* ]]
    [ "$count" -eq 4 ]
    [ "$before" = "$after" ]
}
