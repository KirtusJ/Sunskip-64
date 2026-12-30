#!/bin/sh
# Run the unmodified model without game rendering or a graphical session.
set -eu
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
runner=$root/tools/helio
if [ "$#" -eq 1 ]; then runner=$1; fi
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root"/game/motion.txt "$root"/game/chute.txt "$stage/"
for test in flight2 chutepilot badges plaza lawns rampcheck check-motion check-motion-air check-carry bank check-stick spiral route replay-motion landings survey variation traverse gust walk; do
    cp "$root/tests/$test.txt" "$stage/"
done
"$runner" run "$stage/check-motion.txt" --output "$stage/motion.log"
"$runner" run "$stage/check-motion-air.txt" >> "$stage/motion.log"
"$runner" run "$stage/check-carry.txt" >> "$stage/motion.log"
"$runner" run "$stage/bank.txt" >> "$stage/motion.log"
"$runner" run "$stage/check-stick.txt" >> "$stage/motion.log"
cmp "$stage/motion.log" "$root/tests/motion.log"
cat "$stage/motion.log"
"$runner" run "$stage/badges.txt"
"$runner" run "$stage/plaza.txt"
"$runner" run "$stage/lawns.txt" --steps 5000000000
"$runner" run "$stage/rampcheck.txt" --steps 5000000000
if command -v python3 >/dev/null 2>&1; then
    python3 -B "$root/tests/verify-atlas.py"
    python3 -B "$root/tests/check-momentum.py" --runner "$runner"
else
    echo 'SKIP install Python 3 to compare the Lattice viewer and workspace with both surveys'
fi
"$runner" run "$stage/route.txt" --output "$stage/route.tsv"
cmp "$stage/route.tsv" "$root/tests/route.tsv"
"$runner" run "$stage/landings.txt" --output "$stage/landings.tsv"
cmp "$stage/landings.tsv" "$root/tests/landings.tsv"
"$runner" run "$stage/survey.txt" --output "$stage/survey.tsv"
cmp "$stage/survey.tsv" "$root/tests/survey.tsv"
echo 'PASS atlas data includes 54 campaign and court landmarks, six spurs, nine ramps and five high court shelves'

replay() {
    "$runner" run "$stage/replay-motion.txt" "$1"
}
replay "$root/tests/route.tsv"
sed '2s/^1[[:space:]]5/1	16/' "$stage/route.tsv" > "$stage/altered"
if replay "$stage/altered" >"$stage/failure" 2>&1; then
    echo 'FAIL modified control stream accepted' >&2
    exit 1
fi
grep -q 'Trace mismatch' "$stage/failure"
sed '$d' "$stage/route.tsv" > "$stage/short"
if replay "$stage/short" >"$stage/failure" 2>&1; then
    echo 'FAIL truncated control stream accepted' >&2
    exit 1
fi
grep -q 'Missing end marker' "$stage/failure"
echo 'PASS rejected a modified button sequence and a truncated replay'
"$runner" run "$stage/variation.txt" --steps 12000000000 --output "$stage/variation.tsv"
cmp "$stage/variation.tsv" "$root/tests/variation.tsv"
echo 'PASS timing perturbations reproduced'
cat "$stage/variation.tsv"

for test in traverse gust walk; do
    "$runner" run "$stage/$test.txt" --steps 10000000000 --output "$stage/$test.tsv"
    cmp "$stage/$test.tsv" "$root/tests/$test.tsv"
done
echo 'PASS 3132 open-loop landings, including twelve where the gem still needs collecting'
echo 'PASS 10773 wind cases, including straight-flight control group'
echo 'PASS 108 uphill and downhill combinations without breaking contact'
