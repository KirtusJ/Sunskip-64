#!/bin/sh
# Deliberately discard the reusable storage in a temporary build after
# the pixel test. The same memory budget must then reject that control.
set -eu
cd "$(dirname "$0")"/../..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt os/tests/plates.txt "$d/"
run_panels() {
    ./tools/helio run "$d/plates.txt" --steps 90000000000 --memory 8000000
}
run_panels
sed 's/if kind(plate) != 3 {/if 1 {/' game/display64.txt > "$d/display64.txt"
if run_panels >"$d/control" 2>&1; then
    echo 'Expected allocation control to exhaust its budget' >&2
    exit 1
fi
grep -q 'no memory left' "$d/control" || { cat "$d/control" >&2; exit 1; }
echo 'PASS allocating a new surface on every change exhausted the same 8000000-byte budget'
