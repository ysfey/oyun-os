#!/usr/bin/env bats
# shellcheck disable=SC2016 # the fake ES-DE expands these itself

setup() {
    session="$BATS_TEST_DIRNAME/../live/config/includes.chroot/usr/local/bin/oyun-session"
    export HOME="$BATS_TEST_TMPDIR"
    export RESTART_DELAY=0
    unset DISPLAY
    export ESDE_BIN="$BATS_TEST_TMPDIR/es-de"
    export RUNS="$BATS_TEST_TMPDIR/runs"
}

fake_esde() {
    printf '#!/bin/bash\necho run >> "$RUNS"\n%s\n' "$1" > "$ESDE_BIN"
    chmod +x "$ESDE_BIN"
}

@test "restarts ES-DE after a crash" {
    fake_esde '[ "$(wc -l < "$RUNS")" -ge 2 ]'
    run bash "$session"
    [ "$status" -eq 0 ]
    [ "$(wc -l < "$RUNS")" -eq 2 ]
}

@test "gives up with a visible message after 5 crashes in 60 seconds" {
    fake_esde 'exit 1'
    run bash "$session"
    [ "$status" -eq 1 ]
    [ "$(wc -l < "$RUNS")" -eq 5 ]
    [[ "$output" == *"$HOME/.local/state/oyun-session.log"* ]]
}

@test "keeps ES-DE output in the log" {
    fake_esde 'echo "bozuk ayar" >&2; [ "$(wc -l < "$RUNS")" -ge 2 ]'
    run bash "$session"
    grep -q "bozuk ayar" "$HOME/.local/state/oyun-session.log"
}

@test "ES-DE can find the shutdown command" {
    fake_esde 'case ":$PATH:" in *:/usr/sbin:*) exit 0 ;; *) exit 1 ;; esac'
    PATH=/usr/local/bin:/usr/bin:/bin run bash "$session"
    [ "$status" -eq 0 ]
}

@test "the menu offers power off and reboot" {
    grep -q 'name="ShowQuitMenu" value="true"' \
        "$BATS_TEST_DIRNAME/../live/config/includes.chroot/etc/skel/ES-DE/settings/es_settings.xml"
}
