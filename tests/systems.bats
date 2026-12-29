#!/usr/bin/env bats
# Emulators, controllers and the settings entry of the menu.

setup() {
    root="$BATS_TEST_DIRNAME/../live/config/includes.chroot"
    systems="$root/etc/skel/ES-DE/custom_systems/es_systems.xml"
    retroarch="$root/etc/skel/.config/retroarch/retroarch.cfg"
    export HOME="$BATS_TEST_TMPDIR/home"
    mkdir -p "$HOME"
}

@test "the menu knows exactly the five consoles and the settings" {
    # ES-DE wants this tag before the list, which makes the rest plain XML.
    grep -B1 '^<systemList>$' "$systems" | grep -qx '<loadExclusive/>'
    names=$(grep -vx '<loadExclusive/>' "$systems" | xmllint --xpath '//system/name/text()' - | sort | xargs)
    [ "$names" = "ayarlar gba megadrive nes psx snes" ]
}

@test "every console uses the core that is in the image" {
    cores=$(LC_ALL=C grep -oE '[a-z0-9_]+_libretro\.so' "$systems" | sort | xargs)
    [ "$cores" = "genesis_plus_gx_libretro.so mgba_libretro.so nestopia_libretro.so pcsx_rearmed_libretro.so snes9x_libretro.so" ]
}

@test "games come from the game partition" {
    grep -q 'name="ROMDirectory" value="/media/oyunlar/ROMs"' "$root/etc/skel/ES-DE/settings/es_settings.xml"
}

@test "creates a folder for every console" {
    run bash "$root/usr/local/bin/oyun-klasor" "$BATS_TEST_TMPDIR/oyunlar"
    [ "$status" -eq 0 ]
    [ "$(cd "$BATS_TEST_TMPDIR/oyunlar" && find . -mindepth 1 -type d | sort | xargs)" = \
        "./BIOS ./ROMs ./ROMs/gba ./ROMs/megadrive ./ROMs/nes ./ROMs/psx ./ROMs/snes" ]
}

@test "the menu still starts without the game partition" {
    printf '#!/bin/bash\nexit 1\n' > "$BATS_TEST_TMPDIR/oyun-klasor"
    printf '#!/bin/bash\ntouch "%s/acildi"\n' "$BATS_TEST_TMPDIR" > "$BATS_TEST_TMPDIR/es-de"
    chmod +x "$BATS_TEST_TMPDIR"/{oyun-klasor,es-de}
    unset DISPLAY
    PATH="$BATS_TEST_TMPDIR:$PATH" ESDE_BIN="$BATS_TEST_TMPDIR/es-de" run bash "$root/usr/local/bin/oyun-session"
    [ "$status" -eq 0 ]
    [ -e "$BATS_TEST_TMPDIR/acildi" ]
}

@test "Select + Start leaves the game and saves are kept on the save partition" {
    for line in 'input_quit_gamepad_combo = "4"' 'quit_press_twice = "false"' \
        'input_max_users = "2"' 'video_fullscreen = "true"' 'autosave_interval = "10"' \
        'savestate_auto_save = "true"' 'savestate_auto_load = "true"' 'input_menu_toggle_gamepad_combo = "2"' \
        'savefile_directory = "/home/oyuncu/kayitlar"' \
        'savestate_directory = "/home/oyuncu/kayitlar"' \
        'input_joypad_driver = "udev"' \
        'joypad_autoconfig_dir = "/usr/share/libretro/autoconfig"'; do
        grep -qxF "$line" "$retroarch" || { echo "missing: $line"; false; }
    done
}

@test "every settings entry opens a known tool" {
    for entry in "$root"/usr/local/share/oyun-os/ayarlar/*.ayar; do
        run bash "$root/usr/local/bin/oyun-ayar" --check "$entry"
        [ "$status" -eq 0 ] || { echo "$entry"; false; }
    done
    run bash "$root/usr/local/bin/oyun-ayar" --check /tmp/baska.ayar
    [ "$status" -ne 0 ]
}

@test "the settings need no keyboard and no terminal" {
    run grep -lE 'xterm|nmtui|read -r' "$root/usr/local/bin/oyun-ayar" "$root/usr/local/bin/oyun-ekran"
    [ -z "$output" ]
}

@test "the session asks for a gamepad before the menu" {
    for tool in openbox xset oyun-display oyun-klasor; do
        printf '#!/bin/bash\n' > "$BATS_TEST_TMPDIR/$tool"
    done
    for tool in oyun-ekran es-de; do
        printf '#!/bin/bash\necho "%s $*" >> "%s/sira"\n' "$tool" "$BATS_TEST_TMPDIR" > "$BATS_TEST_TMPDIR/$tool"
    done
    chmod +x "$BATS_TEST_TMPDIR"/{openbox,xset,oyun-display,oyun-klasor,oyun-ekran,es-de}
    DISPLAY=:9 PATH="$BATS_TEST_TMPDIR:$PATH" ESDE_BIN="$BATS_TEST_TMPDIR/es-de" \
        run bash "$root/usr/local/bin/oyun-session"
    [ "$status" -eq 0 ]
    [ "$(xargs < "$BATS_TEST_TMPDIR/sira")" = "oyun-ekran ilk es-de" ]
}

@test "the first-start message is a picture, because start screens lose their fonts" {
    theme="$root/usr/share/plymouth/themes/oyun-os"
    [ "$(head -c 4 "$theme/hazirlik.png" | tail -c 3)" = PNG ]
    grep -q 'Image("hazirlik.png")' "$theme/oyun-os.script"
    # Text that is drawn when the message arrives would show empty boxes.
    run sed -n '/^fun show_message/,/^}/p' "$theme/oyun-os.script"
    [[ "$output" == *SetImage* && "$output" != *Image.Text* ]]
}
