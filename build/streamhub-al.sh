#!/bin/bash
# Copies the StreamHub program from its own folder into the image's files.
# Usage: streamhub-al.sh STREAMHUB_FOLDER
set -euo pipefail

from=$1
to=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/live/config/includes.chroot/opt/streamhub/app
test -f "$from/lib/tv.js"
rm -rf "$to"
mkdir -p "$to"
cp -r "$from/main.js" "$from/preload.js" "$from/package.json" "$from/lib" "$from/renderer" "$to/"
