#!/usr/bin/env bats
# shellcheck disable=SC2016 # the fake programs expand these themselves

setup() {
    session="$BATS_TEST_DIRNAME/../live/config/includes.chroot/usr/local/bin/oyun-session"
    export HOME="$BATS_TEST_TMPDIR"
    export RESTART_DELAY=0
    unset DISPLAY
    export MENU_BIN="$BATS_TEST_TMPDIR/menu" ESDE_BIN="$BATS_TEST_TMPDIR/es-de"
    export RUNS="$BATS_TEST_TMPDIR/runs"
    fake "$ESDE_BIN" 'exit 1'
}

fake() {
    printf '#!/bin/bash\necho "%s $*" >> "$RUNS"\n%s\n' "$(basename "$1")" "$2" > "$1"
    chmod +x "$1"
}

@test "restarts the menu after a crash" {
    fake "$MENU_BIN" '[ "$(wc -l < "$RUNS")" -ge 2 ]'
    run bash "$session"
    [ "$status" -eq 0 ]
    [ "$(xargs < "$RUNS")" = "menu menu menu menu" ]
}

@test "opens ES-DE when the menu crashes 5 times in 60 seconds" {
    fake "$MENU_BIN" 'exit 1'
    fake "$ESDE_BIN" 'exit 0'
    run bash "$session"
    [ "$status" -eq 0 ]
    [ "$(grep -c '^menu' "$RUNS")" -eq 5 ]
    [ "$(tail -n 1 "$RUNS" | xargs)" = es-de ]
}

@test "gives up with a visible message when ES-DE fails too" {
    fake "$MENU_BIN" 'exit 1'
    run bash "$session"
    [ "$status" -eq 1 ]
    [[ "$output" == *"$HOME/.local/state/oyun-session.log"* ]]
}

@test "keeps the menu's output in the log" {
    fake "$MENU_BIN" 'echo "bozuk ayar" >&2; [ "$(wc -l < "$RUNS")" -ge 2 ]'
    run bash "$session"
    grep -q "bozuk ayar" "$HOME/.local/state/oyun-session.log"
}

@test "the menu can find the shutdown command" {
    fake "$MENU_BIN" 'case ":$PATH:" in *:/usr/sbin:*) exit 0 ;; *) exit 1 ;; esac'
    PATH=/usr/local/bin:/usr/bin:/bin run bash "$session"
    [ "$status" -eq 0 ]
}

@test "ES-DE offers power off and reboot" {
    grep -q 'name="ShowQuitMenu" value="true"' \
        "$BATS_TEST_DIRNAME/../live/config/includes.chroot/etc/skel/ES-DE/settings/es_settings.xml"
}
