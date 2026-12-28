#!/bin/bash
# Packs live-build's binary/ tree into an image that boots from USB on UEFI.
# live-build only writes a partition table when a BIOS bootloader is included.
# Usage: make-image.sh BINARY_DIR OUTPUT_ISO
set -euo pipefail

binary=$1
output=$2

rm -f "$output"
xorriso -as mkisofs \
    -R -r -J -joliet-long -l -iso-level 3 \
    -V OYUNOS \
    -partition_offset 16 -no-pad \
    -append_partition 2 0xef "$binary/boot/grub/efi.img" \
    -appended_part_as_gpt \
    -eltorito-alt-boot \
    -e --interval:appended_partition_2:all:: \
    -no-emul-boot \
    -o "$output" "$binary"
