#!/bin/sh
set -eu
cd "$(dirname "$0")"/..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt tests/chutepilot.txt tests/flight2.txt "$d/"
sed -e 's/^use sun$/use sun,flight2/' -e '/^fn survey(/,$d' tests/sight.txt > "$d/probe.txt"
cat tests/moving-view.txt >> "$d/probe.txt"
for lens in 0 1 2; do
    ./tools/helio run "$d/probe.txt" Heliograph/assets/heliograph.pack "=$lens" --allow functions --steps 600000000000 --memory 256000000
done
