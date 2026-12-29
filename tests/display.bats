#!/usr/bin/env bats
# The picture and the sound go to the TV when one is connected.

setup() {
    display="$BATS_TEST_DIRNAME/../live/config/includes.chroot/usr/local/bin/oyun-display"
}

laptop='eDP-1 connected primary 1366x768+0+0 (normal left inverted right x axis y axis) 344mm x 194mm
   1366x768      60.00*+  40.00
   1280x720      60.00'

@test "uses 1080p on a TV that supports it" {
    run bash "$display" choose <<< "$laptop
HDMI-1 connected (normal left inverted right x axis y axis) 1430mm x 800mm
   3840x2160     30.00 +  24.00
   1920x1080i    50.00
   1920x1080     60.00    50.00
   1280x720      60.00"
    [ "$output" = "HDMI-1 1920x1080" ]
}

@test "uses the preferred mode of a TV without 1080p" {
    run bash "$display" choose <<< "$laptop
HDMI-1 connected (normal left inverted right x axis y axis) 700mm x 390mm
   1920x1080i    50.00
   1360x768      60.02
   1280x720      60.00 +  50.00"
    [ "$output" = "HDMI-1 1280x720" ]
}

@test "uses the laptop screen without a TV" {
    run bash "$display" choose <<< "$laptop
HDMI-1 disconnected (normal left inverted right x axis y axis)
DP-1 disconnected (normal left inverted right x axis y axis)"
    [ "$output" = "eDP-1 1366x768" ]
}

@test "follows the player's choice of screen" {
    tv="$laptop
HDMI-1 connected (normal left inverted right x axis y axis) 1430mm x 800mm
   1920x1080     60.00 +
   1280x720      60.00"
    for expected in "otomatik HDMI-1 1920x1080" "ikisi HDMI-1 1920x1080" "720p HDMI-1 1280x720" "laptop eDP-1 1366x768"; do
        read -r wish wanted <<< "$expected"
        run bash "$display" choose "$wish" <<< "$tv"
        [ "$output" = "$wanted" ]
    done
    # The choice must never leave the console without a picture.
    run bash "$display" choose 720p <<< "$laptop"
    [ "$output" = "eDP-1 1366x768" ]
}

@test "switches to the TV alone and writes down what happened" {
    export HOME="$BATS_TEST_TMPDIR" PATH="$BATS_TEST_TMPDIR:$PATH"
    printf '%s\nHDMI-1 connected\n   1920x1080  60.00\nHDMI-2 disconnected\n' "$laptop" > "$HOME/screens"
    # shellcheck disable=SC2016 # expanded by the pretended xrandr
    printf '#!/bin/bash\n[ $# -gt 0 ] || exec cat "$HOME/screens"\necho "$*" >> "$HOME/calls"\nexit "${XRANDR_RESULT:-0}"\n' > "$HOME/xrandr"
    chmod +x "$HOME/xrandr"
    bash "$display" picture
    [ "$(cat "$HOME/calls")" = "--output HDMI-1 --mode 1920x1080 --scale 1x1 --primary --output eDP-1 --off --output HDMI-2 --off" ]
    grep -q 'result 0' "$HOME/.local/state/oyun-goruntu.log"
    # A refused mode ends with some picture, and in the log.
    XRANDR_RESULT=1 bash "$display" picture
    [ "$(tail -n 1 "$HOME/calls")" = "--auto" ]
    grep -q 'result 1' "$HOME/.local/state/oyun-goruntu.log"
}

@test "prints nothing when no screen is connected" {
    run bash "$display" choose <<< "HDMI-1 disconnected (normal left inverted right x axis y axis)"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

cards='[{"name":"alsa_card.pci-0000_00_1f.3","profiles":{
  "off":{"priority":0,"available":true},
  "output:analog-stereo+input:analog-stereo":{"priority":6565,"available":true},
  "output:analog-stereo":{"priority":6500,"available":true},
  "output:hdmi-surround":{"priority":800,"available":false},
  "output:hdmi-stereo+input:analog-stereo":{"priority":5965,"available":true},
  "output:hdmi-stereo":{"priority":5900,"available":true}}}]'

@test "sends the sound to the TV" {
    run bash "$display" sound HDMI-1 <<< "$cards"
    [ "$output" = "alsa_card.pci-0000_00_1f.3 output:hdmi-stereo+input:analog-stereo" ]
}

@test "sends the sound to the laptop without a TV" {
    run bash "$display" sound eDP-1 <<< "$cards"
    [ "$output" = "alsa_card.pci-0000_00_1f.3 output:analog-stereo+input:analog-stereo" ]
}

@test "leaves the sound alone when the TV has none" {
    run bash "$display" sound HDMI-1 <<< "${cards//5965,\"available\":true/5965,\"available\":false}"
    [ "$output" = "alsa_card.pci-0000_00_1f.3 output:hdmi-stereo" ]
    run bash "$display" sound HDMI-1 <<< '[{"name":"usb","profiles":{"output:analog-stereo":{"priority":1,"available":true}}}]'
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "a closed lid never suspends the console" {
    for setting in HandleLidSwitch HandleLidSwitchExternalPower HandleLidSwitchDocked; do
        grep -qx "$setting=ignore" \
            "$BATS_TEST_DIRNAME/../live/config/includes.chroot/etc/systemd/logind.conf.d/kapak.conf"
    done
}

@test "many TV events in a row are never refused" {
    unit="$BATS_TEST_DIRNAME/../live/config/includes.chroot/etc/systemd/system/oyun-display.service"
    sed -n '/^\[Unit\]/,/^\[Service\]/p' "$unit" | grep -qx 'StartLimitIntervalSec=0'
}
