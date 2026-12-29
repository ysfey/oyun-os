#!/usr/bin/env bats
# shellcheck disable=SC2016 # the fake program expands these itself

setup() {
    izle="$BATS_TEST_DIRNAME/../live/config/includes.chroot/usr/local/bin/oyun-izle"
    export STREAMHUB_DIR="$BATS_TEST_TMPDIR" RUNS="$BATS_TEST_TMPDIR/runs"
}

fake() {
    printf '#!/bin/bash\necho "$*" >> "$RUNS"\n%s\n' "$1" > "$STREAMHUB_DIR/electron"
    chmod +x "$STREAMHUB_DIR/electron"
}

@test "StreamHub opens in its television mode" {
    fake 'exit 0'
    run bash "$izle"
    [ "$status" -eq 0 ]
    [ "$(wc -l < "$RUNS")" -eq 1 ]
    grep -q -- "$STREAMHUB_DIR/app --tv" "$RUNS"
}

@test "it opens once more after Widevine was downloaded, but not for ever" {
    fake '[ "$(wc -l < "$RUNS")" -ge 2 ] || exit 75'
    run bash "$izle"
    [ "$status" -eq 0 ]
    fake 'exit 75'
    : > "$RUNS"
    run bash "$izle"
    [ "$status" -eq 75 ]
    [ "$(wc -l < "$RUNS")" -eq 2 ]
}

@test "a failure is passed on to the menu" {
    fake 'exit 3'
    run bash "$izle"
    [ "$status" -eq 3 ]
}
