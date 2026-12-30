#!/bin/sh
set -eu
root=$(CDPATH= cd "$(dirname "$0")/../.." && pwd)
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root/game/chute.txt" "$root/game/motion.txt" "$root/game/keepsake.txt" "$root/os/tests/slot.txt" "$t/"
"$root/tools/helio" run "$t/slot.txt" --steps 100000000
