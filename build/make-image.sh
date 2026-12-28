#!/bin/bash
# Packs live-build's binary/ tree into a disk image that boots from USB on UEFI.
# Partitions: OYUNOS-EFI (GRUB and the slot choice) and OYUNOS-A (the system).
# The console adds slot B, saves and games on its first boot.
# Usage: make-image.sh BINARY_DIR OUTPUT_IMG
set -euo pipefail

binary=$1
output=$2
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PATH="$PATH:/usr/sbin:/sbin"
export MTOOLS_SKIP_CHECK=1

mib=1048576
efi_mib=256
slot_mib=2560

work=$(mktemp -d -p "$(dirname "$output")")
trap 'rm -rf "$work"' EXIT

# System slot. The boot entry travels with the system, so an update can change it.
params=$(sed -n 's/^[[:space:]]*linux[[:space:]]*[^ ]*[[:space:]]*\(boot=live .*\)$/\1/p' \
    "$binary/boot/grub/grub.cfg" | head -n 1 | sed 's/ *findiso=[^ ]*//')
[ -n "$params" ] || { echo "No boot parameters found in $binary/boot/grub/grub.cfg" >&2; exit 1; }
mkdir -p "$work/slot/live"
cp "$binary/live/filesystem.squashfs" "$work/slot/live/"
cp "$binary"/live/vmlinuz-* "$work/slot/live/vmlinuz"
cp "$binary"/live/initrd.img-* "$work/slot/live/initrd.img"
cat > "$work/slot/live/slot.cfg" <<CFG
menuentry "Oyun OS" {
    linux (\$slot)/live/vmlinuz $params live-media=/dev/disk/by-partuuid/\$slot_uuid
    initrd (\$slot)/live/initrd.img
}
CFG
truncate -s "${slot_mib}M" "$work/slot.img"
mkfs.ext4 -q -m 0 -L OYUNOS-A -d "$work/slot" "$work/slot.img"

# EFI partition with Debian's signed boot files.
mkdir -p "$work/esp/EFI/BOOT" "$work/esp/boot/grub"
cp "$binary/EFI/boot/bootx64.efi" "$work/esp/EFI/BOOT/BOOTX64.EFI"
cp "$binary/EFI/boot/grubx64.efi" "$work/esp/EFI/BOOT/grubx64.efi"
cp "$here/grub.cfg" "$work/esp/boot/grub/grub.cfg"
grub-editenv "$work/esp/boot/grub/grubenv" create
grub-editenv "$work/esp/boot/grub/grubenv" set yuva=A
truncate -s "${efi_mib}M" "$work/efi.img"
mkfs.vfat -F 32 -n OYUNOS-EFI "$work/efi.img" > /dev/null
mcopy -s -i "$work/efi.img" "$work/esp/EFI" "$work/esp/boot" ::/

rm -f "$output"
truncate -s "$(((efi_mib + slot_mib + 2) * mib))" "$output"
sgdisk \
    --new="1:1M:+${efi_mib}M" --typecode=1:ef00 --change-name=1:OYUNOS-EFI \
    --new="2:0:+${slot_mib}M" --typecode=2:8300 --change-name=2:OYUNOS-A \
    "$output" > /dev/null
dd if="$work/efi.img" of="$output" bs=1M seek=1 conv=notrunc,sparse status=none
dd if="$work/slot.img" of="$output" bs=1M seek=$((1 + efi_mib)) conv=notrunc,sparse status=none
