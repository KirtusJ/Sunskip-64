#!/bin/sh
# x86-64 Linux host. Executes tests from the same source as the guest.
set -eu
cd "$(dirname "$0")"
if test -f SHA256SUMS; then
    sha256sum -c --quiet SHA256SUMS
    echo 'PASS all package checksums'
fi
python3 -B prepare.py
python3 -B tests/packaging.py
sha256sum -c os/evidence/SHA256SUMS
sh tests/check-motion.sh
sh tests/check-stick-view.sh
bash tests/skyline.sh
sh tests/check-chute.sh
sh os/tests/check-keys.sh
sh os/tests/check-keepsake.sh
sh os/tests/check-plates.sh
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt tests/chutepilot.txt tests/flight2.txt tests/check-game.txt tests/check-cache.txt tests/check-models.txt tests/check-nests.txt tests/nests.txt tests/mailpilot.txt tests/check-post.txt "$d/"
for name in check-models check-game check-cache check-nests check-post; do
    ./tools/helio run "$d/$name.txt" Heliograph/assets/heliograph.pack --allow functions --memory 256000000 --steps 20000000000
done
sh tests/lifetime.sh
cp tests/verifypalette.txt "$d/"
./tools/helio run "$d/verifypalette.txt" Heliograph/assets/heliograph.pack =1 --allow functions --steps 1000000000000
(
    cd Heliograph
    ../tools/helio run tests/checks.txt --allow functions
    ../tools/helio run core/extremes.txt --allow functions
)
./tools/helio run tests/check-scale.txt --allow functions --steps 200000000
bash tests/render-diff.sh 16
python3 -B tools/embed.py --check
sh tests/check-court-view.sh
sh tests/check-gardens.sh
python3 -B tests/imports.py
