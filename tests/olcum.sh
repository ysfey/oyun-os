#!/bin/bash
# Prints the measurements for docs/lenovo-test.md. Changes nothing.
# Usage: ssh oyuncu@ADDRESS 'bash -s' < tests/olcum.sh   (once in the menu, once in a game)
echo "açılış:      $(systemd-analyze 2> /dev/null | head -n 1)"
echo "en yavaşlar: $(systemd-analyze blame 2> /dev/null | head -n 4 | xargs)"
menu=$(pgrep -fo '[e]s-de/AppRun|[A]ppDir/usr/bin/es-de') &&
    echo "menü süreci: açılıştan $(($(cut -d. -f1 /proc/uptime) - $(ps -o etimes= -p "$menu"))) sn sonra başladı"
free -m | awk '/^Mem:/ {print "boş RAM:     " $7 " / " $2 " MiB"}'
awk 'NR > 1 {found = 1; print "zram/swap:   " $1, int($3 / 1024) " MiB, kullanılan " int($4 / 1024) " MiB"} END {if (!found) print "zram/swap:   YOK"}' /proc/swaps
for zone in /sys/class/thermal/thermal_zone*; do
    [ -r "$zone/temp" ] && echo "sıcaklık:    $(cat "$zone/type") $(($(cat "$zone/temp") / 1000)) C"
done
exit 0
