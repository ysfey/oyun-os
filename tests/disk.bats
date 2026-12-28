#!/usr/bin/env bats
# oyun-disk may only ever plan changes to the disk the console started from.
bats_require_minimum_version 1.5.0

G=$((1024 * 1024 * 1024))

setup() {
    disk="$BATS_TEST_DIRNAME/../live/config/includes.chroot/usr/local/sbin/oyun-disk"
    bin="$BATS_TEST_TMPDIR/bin"
    mkdir -p "$bin"
    export PATH="$bin:$PATH"
    printf '#!/bin/bash\ncat "%s/lsblk.json"\n' "$BATS_TEST_TMPDIR" > "$bin/lsblk"
    # Any attempt to write during "plan" must be visible.
    for tool in sgdisk partx mkfs.ext4 mkfs.exfat mount systemctl; do
        printf '#!/bin/bash\necho "%s $*" >> "%s/writes"\n' "$tool" "$BATS_TEST_TMPDIR" > "$bin/$tool"
    done
    medium /dev/sdb2
    chmod +x "$bin"/*
}

medium() {
    printf '#!/bin/bash\n[ -n "%s" ] && echo "%s"\n' "$1" "$1" > "$bin/findmnt"
    chmod +x "$bin/findmnt"
}

# part NAME NUMBER PARTLABEL START_GIB SIZE_GIB
part() {
    jq -nc --arg n "$1" --argjson p "$2" --arg l "$3" --argjson s "$4" --argjson z "$5" --argjson g "$G" \
        '{name: $n, type: "part", partn: $p, partlabel: $l, start: ($s * $g / 512), size: ($z * $g)}'
}

# device NAME TYPE SIZE_GIB PARTS...
device() {
    local name=$1 type=$2 size=$3
    shift 3
    printf '%s\n' "$@" | jq -sc --arg n "$name" --arg t "$type" --argjson z "$size" --argjson g "$G" \
        '{name: $n, type: $t, size: ($z * $g), children: .}'
}

machine() { printf '%s\n' "$@" | jq -s '{blockdevices: .}' > "$BATS_TEST_TMPDIR/lsblk.json"; }

system_parts() { part "${1}1" 1 OYUNOS-EFI 0 0.25; part "${1}2" 2 OYUNOS-A 0.25 2.5; }

internal() { device /dev/sda disk 120 "$(part /dev/sda1 1 "Basic data partition" 0 100)"; }

stick() {
    local parts
    mapfile -t parts < <(system_parts /dev/sdb)
    device /dev/sdb disk 28 "${parts[@]}" "$@"
}

plan() {
    run --separate-stderr bash "$disk" plan
    [ "$status" -eq 0 ]
    [ ! -e "$BATS_TEST_TMPDIR/writes" ]
}

full_plan=$'disk /dev/sdb\ncreate 3 OYUNOS-B\ncreate 4 persistence\ncreate 5 OYUNLAR'

@test "selects only the live medium disk and ignores internal disks" {
    machine "$(internal)" "$(stick)" "$(device /dev/nvme0n1 disk 500 "$(part /dev/nvme0n1p1 1 EFI 0 1)")"
    plan
    [ "$output" = "$full_plan" ]
}

@test "ignores a second USB drive, even another Oyun OS stick" {
    mapfile -t other < <(system_parts /dev/sdc)
    machine "$(device /dev/sdc disk 28 "${other[@]}")" "$(stick)"
    plan
    [ "$output" = "$full_plan" ]
}

@test "does nothing when the live medium is unknown" {
    medium ""
    machine "$(internal)" "$(stick)"
    plan
    [ -z "$output" ]
    [ -n "$stderr" ]
}

@test "refuses when booted from DVD" {
    medium /dev/sr0
    machine "$(internal)" "$(device /dev/sr0 rom 1)"
    plan
    [ -z "$output" ]
}

@test "refuses a disk without our system partitions" {
    medium /dev/sda1
    machine "$(internal)"
    plan
    [ -z "$output" ]
}

@test "refuses unknown extra partitions" {
    machine "$(stick "$(part /dev/sdb3 3 Fotograflar 3 5)")"
    plan
    [ -z "$output" ]
    [[ "$stderr" == *Fotograflar* ]]
}

@test "refuses when less than 12 GiB is free" {
    mapfile -t parts < <(system_parts /dev/sdb)
    machine "$(device /dev/sdb disk 14 "${parts[@]}")"
    plan
    [ -z "$output" ]
}

@test "does not touch a finished disk" {
    machine "$(stick "$(part /dev/sdb3 3 OYUNOS-B 3 2.5)" "$(part /dev/sdb4 4 persistence 6 6)" "$(part /dev/sdb5 5 OYUNLAR 12 15)")"
    plan
    [ -z "$output" ]
}

@test "creates only the missing partitions after an interrupted run" {
    machine "$(stick "$(part /dev/sdb3 3 OYUNOS-B 3 2.5)")"
    plan
    [ "$output" = $'disk /dev/sdb\ncreate 4 persistence\ncreate 5 OYUNLAR' ]
}

@test "formats a partition whose formatting was interrupted" {
    machine "$(stick "$(part /dev/sdb3 3 OYUNOS-B 3 2.5)" "$(part /dev/sdb4 4 yeni-persistence 6 6)")"
    plan
    [ "$output" = $'disk /dev/sdb\nformat 4 persistence\ncreate 5 OYUNLAR' ]
}
