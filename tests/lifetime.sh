#!/bin/sh
set -eu
cd "$(dirname "$0")"/..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt tests/chutepilot.txt tests/flight2.txt tests/lifetime.txt "$d/"
./tools/helio run "$d/lifetime.txt" Heliograph/assets/heliograph.pack --allow functions --steps 600000000000 --memory 64000000

