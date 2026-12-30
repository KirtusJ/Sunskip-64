#!/bin/sh
set -eu
cd "$(dirname "$0")"/..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt tests/sight.txt "$d/"
# Expose the ordinary course constructor to the test harness only.
echo '
fn test_only_stage(m,i) { _begin_course(m,i) }' >> "$d/motion.txt"
step=${1:-64}
case "$step" in 8|16|32|64|128) ;; *) exit 2 ;; esac
./tools/helio run "$d/sight.txt" Heliograph/assets/heliograph.pack "=$step" --allow functions --steps 900000000000 --memory 512000000

