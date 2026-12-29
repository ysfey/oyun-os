#!/usr/bin/env bats
# oyun-kur may only ever offer and write disks inside the computer.
# shellcheck disable=SC2016 # the pretended tools expand these themselves
bats_require_minimum_version 1.5.0

G=$((1024 * 1024 * 1024))

setup() {
    root="$BATS_TEST_DIRNAME/../live/config/includes.chroot"
    kur="$root/usr/local/sbin/oyun-kur"
    tmp="$BATS_TEST_TMPDIR"
    bin="$tmp/bin"
    mkdir -p "$bin" "$tmp/power/AC"
    export PATH="$bin:$PATH" POWER="$tmp/power"
    echo Mains > "$tmp/power/AC/type"
    echo 1 > "$tmp/power/AC/online"
    printf '#!/bin/bash\necho /dev/sdb2\n' > "$bin/findmnt"
    printf '#!/bin/bash\ncat "%s/lsblk.json"\n' "$tmp" > "$bin/lsblk"
    for tool in sgdisk wipefs mkfs.ext4 mkfs.vfat mkfs.exfat mount umount partx udevadm blockdev efibootmgr rsync; do
        printf '#!/bin/bash\necho "%s $*" >> "%s/writes"\n' "$tool" "$tmp" > "$bin/$tool"
    done
    chmod +x "$bin"/*
    machine "$(disk sda sata 500 '{"fstype":"ntfs","partlabel":"Basic data partition"}')" "$(stick usb)"
}

# disk NAME TRAN SIZE_GIB [PARTITION_JSON...]
disk() {
    local name=$1 tran=$2 size=$3
    shift 3
    printf '%s\n' "$@" | jq -sc --arg n "/dev/$name" --arg t "$tran" --argjson z "$size" --argjson g "$G" \
        '{name: $n, type: "disk", size: ($z * $g), tran: $t, rm: false, ro: false, model: "Model ", serial: "S1",
          ptuuid: "p", mountpoints: [null],
          children: [to_entries[] | {name: "\($n)\(.key + 1)", type: "part", partn: (.key + 1), mountpoints: [null]} + .value]}'
}
stick() { disk sdb "$1" 28 '{"partlabel":"LOS-EFI"}' '{"partlabel":"LOS-A","mountpoints":["/run/live/medium"]}'; }
machine() { printf '%s\n' "$@" | jq -s '{blockdevices: .}' > "$tmp/lsblk.json"; }
offered() { bash "$kur" list | jq -r '[.diskler[].yol] | join(" ")'; }
id() { bash "$kur" list | jq -r '.diskler[0].kimlik'; }
nothing_written() { [ ! -e "$tmp/writes" ]; }

@test "offers the internal disk and says that Windows is on it" {
    [ "$(bash "$kur" list | jq -c '[.usb, .fis, (.diskler[0] | .yol, .ad, .windows, .los)]')" = \
        '[true,true,"/dev/sda","Model",true,false]' ]
    nothing_written
}

@test "never offers the stick, other USB disks, small, mounted, removable or read-only disks" {
    machine "$(stick usb)" "$(disk sdc usb 500)" "$(disk sdd sata 8)" \
        "$(disk sde sata 500 '{"mountpoints":["/mnt"]}')" "$(disk sdf sata 500 | jq -c '.rm = true')" \
        "$(disk sdg sata 500 | jq -c '.ro = true')" "$(disk zram0 "" 500)" "$(disk mmcblk0boot0 mmc 500)"
    [ -z "$(offered)" ]
}

@test "offers NVMe disks and disks without partitions" {
    machine "$(stick usb)" "$(disk nvme0n1 nvme 250)" "$(disk sda sata 120 | jq -c 'del(.children)')"
    [ "$(offered)" = "/dev/nvme0n1 /dev/sda" ]
}

@test "recognizes an installed LOS" {
    machine "$(stick usb)" "$(disk sda sata 120 '{"partlabel":"LOS-EFI"}' '{"partlabel":"LOS-A"}' \
        '{"partlabel":"LOS-B"}' '{"partlabel":"LOS-KAYIT"}')"
    [ "$(bash "$kur" list | jq .diskler[0].los)" = true ]
    machine "$(stick usb)" "$(disk sda sata 120 '{"partlabel":"yeni-LOS-EFI"}' '{"partlabel":"yeni-LOS-A"}' \
        '{"partlabel":"yeni-LOS-B"}' '{"partlabel":"yeni-LOS-KAYIT"}')"
    [ "$(bash "$kur" list | jq .diskler[0].los)" = false ]
}

@test "refuses when the console did not start from USB" {
    machine "$(disk sda sata 500)" "$(stick sata)"
    [ "$(bash "$kur" list | jq .usb)" = false ]
    run bash "$kur" kur /dev/sda "$(id)"
    [ "$status" -ne 0 ]
    [[ "$output" == HATA* ]]
    nothing_written
}

@test "refuses on battery power" {
    mkdir "$tmp/power/BAT0"
    echo Battery > "$tmp/power/BAT0/type"
    echo 0 > "$tmp/power/AC/online"
    run bash "$kur" kur /dev/sda "$(id)"
    [ "$status" -ne 0 ]
    [[ "$output" == *"Şarj aletini tak"* ]]
    nothing_written
}

@test "refuses the stick itself, a wrong ID and a disk that changed" {
    chosen=$(id)
    for arguments in "/dev/sdb $chosen" "/dev/sda 0000000000000000" "/dev/sdz $chosen"; do
        # shellcheck disable=SC2086 # two words
        run bash "$kur" kur $arguments
        [ "$status" -ne 0 ]
    done
    machine "$(disk sda sata 500 | jq -c '.serial = "S2"')" "$(stick usb)"
    run bash "$kur" kur /dev/sda "$chosen"
    [ "$status" -ne 0 ]
    nothing_written
}

@test "updates only a disk with an installed LOS" {
    run bash "$kur" guncelle /dev/sda "$(id)"
    [ "$status" -ne 0 ]
    [[ "$output" == *"LOS kurulu değil"* ]]
    nothing_written
}

@test "writes boot settings that GRUB can read" {
    # shellcheck disable=SC1090 # only the functions
    source <(sed -n '/^write_env()/,/^read_env/p' "$kur")
    write_env "$tmp/grubenv" yuva=B deneme=1 ek=persistence-label=LOS-KAYIT
    [ "$(stat -c %s "$tmp/grubenv")" = 1024 ]
    [ "$(read_env "$tmp/grubenv" yuva)" = B ]
    [ "$(read_env "$tmp/grubenv" ek)" = persistence-label=LOS-KAYIT ]
    if command -v grub-editenv; then
        [ "$(grub-editenv "$tmp/grubenv" list | xargs)" = "yuva=B deneme=1 ek=persistence-label=LOS-KAYIT" ]
    fi
}

@test "an installed console prepares no partitions of its own" {
    disk_tool="$root/usr/local/sbin/oyun-disk"
    machine "$(disk sdb sata 120 '{"partlabel":"LOS-EFI"}' '{"partlabel":"LOS-A"}' '{"partlabel":"LOS-B"}' \
        '{"partlabel":"LOS-KAYIT"}' '{"partlabel":"OYUNLAR"}' '{"partlabel":"UYGULAMALAR"}')"
    run --separate-stderr bash "$disk_tool" plan
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    # shellcheck disable=SC2154 # set by run
    [ -z "$stderr" ]
    nothing_written
}
