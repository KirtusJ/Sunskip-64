#!/bin/sh
# Usage: sh os/tests/review.sh BASE_BUILD REPACK_DIRECTORY NEW_LOGS
# All controls work on disposable inputs, never on the source tree.
set -eu
if [ "$#" -ne 3 ]; then echo 'Expected base, repack and fresh log directories.' >&2; exit 2; fi
here=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
base=$(realpath "$1")
built=$(realpath "$2")
mkdir "$3"
out=$(realpath "$3")
h="$base/humboldt/humboldt"
image="$built/Sunskip-64.iso"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
trap 'exit 1' HUP INT TERM
cd "$built"
sha256sum -c SHA256SUMS
cp SHA256SUMS "$out/"
python3 -B "$here/tests/native.py" "$image" > "$out/native.log"
sh "$here/tests/check-keys.sh" > "$out/input.log"
sh "$here/tests/check-keepsake.sh" > "$out/slot-format.log"
"$built/os/hall.humboldt" run "$here/tests/copy.txt" --allow functions > "$out/copy.log"
cd "$built/os"
hb="$built/check/game.hb"
eh="$built/check/game.eh"
compare() {
    "$h" run "$here/verify.txt" "$image" "$1" "$2" --memory 600000000 --read .
}
compare "$hb" "$eh" > "$out/catalogue.log"
# Match both executable forms. Reject truncated references independently.
head -c -1 "$hb" > "$temp/truncated.hb"
head -c -1 "$eh" > "$temp/truncated.eh"
if compare "$temp/truncated.hb" "$eh" > "$temp/failure" 2>&1; then exit 1; fi
grep -o 'Sunskip bytecode mismatch' "$temp/failure" >> "$out/catalogue.log"
if compare "$hb" "$temp/truncated.eh" > "$temp/failure" 2>&1; then exit 1; fi
grep -o 'Sunskip executable mismatch' "$temp/failure" >> "$out/catalogue.log"
python3 -B tests/icons.py ./hall.humboldt "$temp/icon.png" "$here/sunskip.icon" > "$out/icon.log"
python3 -B tools/approve_modules.py --canary ./canary.made --humboldt "$h" > "$out/pins.log"
python3 -B tests/build_integrity.py --canary ./canary.made --humboldt "$h" --image "$image" > "$out/integrity.log"
echo 'PASS boot image, executable, desktop input, checkpoint format, icons, reviewed modules and builder checks'
