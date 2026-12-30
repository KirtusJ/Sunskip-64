#!/bin/sh
# Exercise the actual follow camera and renderer at every simulation
# update of the free-look spiral. The first active pose starts snapped.
set -eu
cd "$(dirname "$0")"/..
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
cp Heliograph/shared/scene.txt Heliograph/shared/hud.txt game/*.txt tests/spiral.txt tests/stick-response.txt "$d/"
echo 'fn test_only_stage(m,i) { _begin_course(m,i) }' >> "$d/motion.txt"
./tools/helio run "$d/stick-response.txt" Heliograph/assets/heliograph.pack --allow functions --steps 120000000000 --memory 512000000
sed -e 's/^use sun$/use sun,spiral/' -e '/^fn survey(/,$d' tests/sight.txt > "$d/probe.txt"
cat tests/stick-view.txt >> "$d/probe.txt"
measure_flight() {
    awk -v label="$1" -v steps="$2" '
function abs(v) { return v<0 ? -v : v }
BEGIN { lo=10000; top=360; left=640 }
NF!=8 || $1!=NR-1 || $5<=0 || $6<0 || $6>=640 || $7<0 || $7>=360 { bad++ }
{
    if (NR>1) {
        dx=(($3-last_yaw+1536)%1024)-512
        dy=$4-last_pitch
        if (abs(dx)>mx) mx=abs(dx)
        if (abs(dy)>my) my=abs(dy)
        if (dx && dy && $8<0) both++
    }
    if ($5<lo) { lo=$5; tick=$1 }
    if ($6<left) left=$6
    if ($6>right) right=$6
    if ($7<top) top=$7
    if ($7>bottom) bottom=$7
    last_yaw=$3
    last_pitch=$4
}
END {
    print label,"poses",NR,"min writes/1000",lo,"at frame",tick,"centre x",left,right,"y",top,bottom,"max yaw/pitch steps",mx,my,"airborne both axes",both
    if (bad || NR!=steps || mx>8 || my>4 || both<100) exit 1
}' "$d/run"
}
for lens in 0 1 2; do
    ./tools/helio run "$d/probe.txt" Heliograph/assets/heliograph.pack "=$lens" --allow functions --steps 60000000000 --memory 256000000 > "$d/run"
    measure_flight "Lens $lens" 300
done
# The companion, halo and crown draw alongside the actor. Count only
# the main bird so a visible follower cannot mask an occluded player.
cp tests/nests.txt tests/flight2.txt tests/chutepilot.txt "$d/"
sed -e 's/^use sun$/use sun,nests/' -e '/^fn survey(/,$d' -e 's/sk_actor(/test_only_bird(/' tests/sight.txt > "$d/expert.txt"
sed -n '/^fn sk_actor(/,/^    bird_draw(/p' game/sun.txt | sed -e 's/^fn sk_actor(/fn test_only_bird(/' -e '/^    sk_stars(/d' >> "$d/expert.txt"
echo '}' >> "$d/expert.txt"
cat tests/stick-expert.txt >> "$d/expert.txt"
./tools/helio run "$d/expert.txt" Heliograph/assets/heliograph.pack --allow functions --steps 60000000000 --memory 256000000 > "$d/run"
awk '
function abs(v) { return v<0 ? -v : v }
BEGIN { lo=10000; top=360; left=640 }
NF!=10 || $7<=0 || $8<0 || $8>=640 || $9<0 || $9>=360 { bad++ }
{
    rooms[$1]++
    if (abs($5)>mx) mx=abs($5)
    if (abs($6)>my) my=abs($6)
    if ($4<0 && $5 && $6) both++
    if ($7<lo) { lo=$7; stage=$1; tick=$2 }
    if ($8<left) left=$8
    if ($8>right) right=$8
    if ($9<top) top=$9
    if ($9>bottom) bottom=$9
}
END {
    print "Expert poses",NR,"min writes/1000",lo,"at stage",stage,"tick",tick,"centre x",left,right,"y",top,bottom,"max yaw/pitch steps",mx,my,"airborne both axes",both
    if (bad || !rooms[0] || !rooms[1] || !rooms[4] || mx>8 || my>4 || both<60) exit 1
}' "$d/run"
# The return from Sky Post can place the bird near the bottom of the
# display during its last dive. Probe every update of the full circuit.
cp tests/skyline.txt "$d/"
sed -e 's/^use sun$/use sun,skyline/' -e '/^fn survey(/,$d' tests/sight.txt > "$d/roof.txt"
sed '/^fn main(/,$d' tests/stick-view.txt >> "$d/roof.txt"
cat tests/stick-roof.txt >> "$d/roof.txt"
./tools/helio run "$d/roof.txt" Heliograph/assets/heliograph.pack --allow functions --steps 60000000000 --memory 256000000 > "$d/run"
measure_flight "Sky Post" 720
