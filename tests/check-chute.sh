#!/bin/sh
# Reproduce the score, recovery and delayed control matrix. Regenerate
# the actual stations and airborne rider samples used by Aurora Atlas.
set -eu
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
runner=${1:-$root/tools/helio}
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root"/Heliograph/shared/scene.txt "$root"/Heliograph/shared/hud.txt \
   "$root"/game/*.txt "$root"/tests/chutepilot.txt \
   "$root"/tests/chutecheck*.txt "$root"/tests/chutesurvey.txt "$d"
printf '\nfn ch_start_room(m) { _begin_course(m,2) }\n' >>"$d/motion.txt"
"$runner" run "$d/chutecheck.txt" --steps 10000000000 --memory 256000000 --output "$d/chute-check.log"
cmp "$d/chute-check.log" "$root/tests/chute-check.log"
cat "$d/chute-check.log"
"$runner" run "$d/chutesurvey.txt" --output "$d/chute-survey.tsv"
cmp "$d/chute-survey.tsv" "$root/tests/chute-survey.tsv"
echo 'PASS chute survey, four ring centres, three houses and five input routes'
if command -v python3 >/dev/null 2>&1; then
    python3 -B "$root/tests/check-chute-atlas.py"
else
    echo 'SKIP install Python 3 to check the slide atlas'
fi
