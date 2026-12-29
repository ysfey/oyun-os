#!/bin/bash
# Checks a running console. Changes nothing.
# Usage: ssh oyuncu@ADDRESS 'bash -s' < tests/smoke.sh
export PATH="$PATH:/usr/sbin:/sbin"
failed=0

check() { # check DESCRIPTION COMMAND...
    local text=$1
    shift
    if "$@" > /dev/null 2>&1; then echo "ok   $text"; else echo "FAIL $text"; failed=1; fi
}

# No -i: with Turkish rules it misses lines that have an "i" before the match.
menu_runs() { pgrep -f 'es-de|oyun-ekran menu'; }
no_failed_units() { [ -z "$(systemctl --failed --no-legend)" ]; }
all_partitions() {
    local disk
    disk=$(lsblk -no PKNAME "$(findmnt -no SOURCE /run/live/medium)")
    case $(lsblk -nro PARTLABEL "/dev/$disk" | grep -v '^$' | xargs) in
        "LOS-EFI LOS-A LOS-B persistence OYUNLAR") ;;
        # Installed by oyun-kur. Small disks have no partition for apps.
        "LOS-EFI LOS-A LOS-B LOS-KAYIT OYUNLAR" | "LOS-EFI LOS-A LOS-B LOS-KAYIT OYUNLAR UYGULAMALAR") ;;
        *) return 1 ;;
    esac
}
saves_persist() { findmnt -rno TARGET | grep -q '^/run/live/persistence/'; }
only_own_disk() {
    # No partition of any other disk may be mounted.
    local disk
    disk=$(lsblk -no PKNAME "$(findmnt -no SOURCE /run/live/medium)")
    ! findmnt -rno SOURCE | grep '^/dev/' | grep -vE "^/dev/($disk|loop)"
}
keys_only() {
    local config
    config=$(sudo sshd -T) &&
        grep -qx 'passwordauthentication no' <<< "$config" &&
        grep -qx 'kbdinteractiveauthentication no' <<< "$config" &&
        grep -qx 'permitrootlogin no' <<< "$config"
}
used_mib() { free -m | awk '/^Mem:/ {print $3}'; }
memory_ok() { [ "$(used_mib)" -lt 1536 ]; }
no_desktop() { ! dpkg-query -W -f '${Package}\n' | grep -E '^(firefox-esr|chromium|gnome-shell|plasma-desktop|xfce4-session)$'; }

check "the menu is running" menu_runs
check "no service has failed" no_failed_units
check "the disk has its partitions" all_partitions
check "saves are kept on the disk" saves_persist
check "the game partition is mounted" mountpoint -q /media/oyunlar
check "no other disk is mounted" only_own_disk
check "SSH accepts keys only" keys_only
check "Wi-Fi support is installed" test -x /usr/sbin/wpa_supplicant
check "less than 1.5 GiB of memory is used ($(used_mib) MiB)" memory_ok
check "idle memory is compressed (zram)" grep -q "^/dev/zram" /proc/swaps
check "no desktop or browser is installed" no_desktop
exit "$failed"
