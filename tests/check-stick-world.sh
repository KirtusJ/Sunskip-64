#!/bin/sh
# Test both requested pitch stops at deck and wingbeat height.
# The optional argument is the yaw interval in units per 1024.
set -eu
cd "$(dirname "$0")"/..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
step=${1:-8}
case "$step" in 8|16|32|64|128) ;; *) exit 2 ;; esac
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt "$d/"
echo 'fn test_only_stage(m,i) { _begin_course(m,i) }' >> "$d/motion.txt"
sed '/^fn survey(/,$d' tests/sight.txt > "$d/probe.txt"
cat tests/stick-world.txt >> "$d/probe.txt"
for room in 0 1 4 3; do
    ./tools/helio run "$d/probe.txt" Heliograph/assets/heliograph.pack "=$room" "=$step" --allow functions --steps 900000000000 --memory 768000000 > "$d/level$room"
done
awk -v step="$step" '
BEGIN { lo=10000; top=360; left=640 }
NF!=9 || $7<=0 || $8<0 || $8>=640 || $9<0 || $9>=360 || $4> -7 || $4< -133 { bad++ }
{
    if ($7<lo) { lo=$7; worst=$0 }
    if ($8<left) left=$8
    if ($8>right) right=$8
    if ($9<top) top=$9
    if ($9>bottom) bottom=$9
    if (!(($1) in min) || $7<min[$1]) min[$1]=$7
}
END {
    print "Views",NR,"min writes/1000",lo,"centre x",left,right,"y",top,bottom,"invalid",bad+0
    print "Minimum by stage",min[0],min[1],min[4],min[3],"(Aerie Rime Vault Court)"
    print "Lowest row (stage deck lens pitch yaw floor writes/1000 x y)",worst
    if (bad || NR!=(102*12+9*8*3)*1024/step) exit 1
}' "$d/level0" "$d/level1" "$d/level4" "$d/level3"
