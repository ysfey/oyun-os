#!/bin/bash
# Downloads the newest successful cloud build to out/oyun-os.img and verifies it.
# Usage: get-image.sh [RUN_ID]
set -euo pipefail

repo=ysfey/oyun-os
cd "$(dirname "${BASH_SOURCE[0]}")/.."
run=${1:-$(gh run list --repo "$repo" --workflow imaj.yml --status success --limit 1 \
    --json databaseId --jq '.[0].databaseId')}
dir="cache/bulut/$run"
mkdir -p "$dir" out
[ -f "$dir/oyun-os.img.zst" ] || gh run download "$run" --repo "$repo" --name oyun-os --dir "$dir"
node -e '
const fs = require("fs"), zlib = require("zlib"), { pipeline } = require("stream/promises");
pipeline(fs.createReadStream(process.argv[1]), zlib.createZstdDecompress(),
    fs.createWriteStream(process.argv[2])).catch(e => { console.error(e.message); process.exit(1); });
' "$dir/oyun-os.img.zst" "$dir/oyun-os.img"
(cd "$dir" && sha256sum --check oyun-os.img.sha256)
mv "$dir/oyun-os.img" out/oyun-os.img
cp "$dir/oyun-os.img.sha256" out/oyun-os.img.sha256
rm "$dir/oyun-os.img.zst"
