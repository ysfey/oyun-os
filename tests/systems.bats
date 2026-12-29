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
    printf '#!/bin/bash\ntouch "%s/acildi"\n' "$BATS_TEST_TMPDIR" > "$BATS_TEST_TMPDIR/menu"
    chmod +x "$BATS_TEST_TMPDIR"/{oyun-klasor,menu}
    unset DISPLAY
    PATH="$BATS_TEST_TMPDIR:$PATH" MENU_BIN="$BATS_TEST_TMPDIR/menu" run bash "$root/usr/local/bin/oyun-session"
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

@test "RetroArch knows its cores, else it silently keeps no progress" {
    grep -qx 'libretro_info_path = "/usr/share/libretro/info"' "$retroarch"
    grep -qx 'libretro_directory = "/usr/lib/x86_64-linux-gnu/libretro"' "$retroarch"
    # Without the fonts in here, ı, ş and ğ turn into question marks.
    grep -qx 'assets_directory = "/usr/share/libretro/assets"' "$retroarch"
    grep -qx libretro-core-info "$BATS_TEST_DIRNAME/../live/config/package-lists/konsol.list.chroot"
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

@test "the first-start message is a picture, because start screens lose their fonts" {
    theme="$root/usr/share/plymouth/themes/oyun-os"
    [ "$(head -c 4 "$theme/hazirlik.png" | tail -c 3)" = PNG ]
    grep -q 'Image("hazirlik.png")' "$theme/oyun-os.script"
    # Text that is drawn when the message arrives would show empty boxes.
    run sed -n '/^fun show_message/,/^}/p' "$theme/oyun-os.script"
    [[ "$output" == *SetImage* && "$output" != *Image.Text* ]]
}
