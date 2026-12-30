#!/bin/sh
# Optional. No graphical session or guest installation is needed.
set -eu
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
runner=${1:-$root/tools/helio}
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root"/Heliograph/shared/scene.txt "$root"/Heliograph/shared/hud.txt \
   "$root"/game/*.txt "$root"/tests/chutepilot.txt \
   "$root"/tests/chutecheckpilot.txt "$root"/tests/chuteviews.txt "$d"
printf '\nfn ch_start_room(m) { _begin_course(m,2) }\n' >>"$d/motion.txt"
echo 'fork lens pan poses tris peak covered writes min_ratio tick' >"$d/summary"
for fork in 0 1 2 3 4 5 6 7 8 9 10; do
    for lens in 0 1 2; do
        # Legacy steering peeks, then J, L, I+J, I+L, K+J, K+L and I.
        for pan in 0 256 512 131072 262144 163840 294912 196608 327680 32768; do
            if [ "$pan" -le 512 ]; then
                if [ "$fork" = 2 ] && [ "$pan" != 512 ]; then continue; fi
                if [ "$fork" = 3 ] && [ "$pan" != 256 ]; then continue; fi
            fi
            "$runner" run "$d/chuteviews.txt" "$root/Heliograph/assets/heliograph.pack" \
              "=$fork" "=$lens" "=$pan" --allow functions --steps 50000000000 --memory 256000000 >>"$d/summary"
        done
    done
done
cat "$d/summary"
cmp "$d/summary" "$root/tests/chute-views.log"
echo 'PASS chase view sweep'
