#!/bin/sh
# Sweep the wide lens. A rendered depth-write ratio is a proxy for
# visibility, not a unique-pixel measure or an assessment of game feel.
# The sky drop is input driven. The optional lawns grid uses static poses.
set -eu
cd "$(dirname "$0")/.."
case ${1:-drop} in
    drop|all) ;;
    *) echo 'Usage: sh tests/check-court-view.sh [drop|all]' >&2; exit 2 ;;
esac
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp game/*.txt Heliograph/shared/scene.txt Heliograph/shared/hud.txt tests/skyline.txt tests/spiral.txt "$d/"
sed '/^fn survey/,$d;s/^use sun$/use sun,skyline/' tests/sight.txt >"$d/probe.txt"
cat tests/sky-drop.txt >>"$d/probe.txt"
run() {
    tools/helio run "$d/probe.txt" Heliograph/assets/heliograph.pack "$@" --allow functions --memory 760000000 --steps 800000000000 >"$d/frames"
}
run
awk '
    BEGIN {low=10000}
    NF!=10 || $1!=int((NR-1)/248) || $2!=(NR-1)%248 || $10<=0 {bad++}
    $10<low {low=$10; sample=$0}
    $6<0 {air[$1]++}
    $6>=0 && $6<25 {ground[$1]++}
    END {
        if (bad || NR!=15872 || length(air)!=64) exit 1
        print "PASS", NR, "post-landing observations, 64 aerial trials,",length(ground),"touched the court floor. Weakest per thousand",low
        print "trial tick x y z floor yaw pitch distance ratio:",sample
    }' "$d/frames"
if [ "${1:-drop}" = all ]; then
    sed '/^fn survey/,$d' tests/sight.txt >"$d/probe.txt"
    cat tests/lawn-view.txt >>"$d/probe.txt"
    for mask in 0 7; do
        run "=$mask"
        awk -v mask="$mask" '
            BEGIN {low=10000}
            NF!=12 || $10<=0 || $11<0 || $11>=640 || $12<0 || $12>=360 {bad++}
            $10<low {low=$10; sample=$0}
            END {
                if (bad || NR!=43776) exit 1
                print "PASS", NR, "wide static poses at clear mask",mask,"weakest per thousand",low
                print "x z heightIndex stage ledge zoom pitch yaw floor ratio screenX screenY:",sample
            }' "$d/frames"
    done
fi
