#!/bin/sh
# Emit the same 6,000 poses used in the host film, with button masks.
set -eu
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp game/*.txt Heliograph/shared/scene.txt Heliograph/shared/hud.txt tests/flight2.txt tests/chutepilot.txt "$d/"
sed 's/if i >= n\*300 { write_view(a) }/log_step(m,keys)/' tools/replay.txt > "$d/trace.txt"
cat >> "$d/trace.txt" <<'HUMBOLDT'
fn log_step(m,b) {
    if m[M_STAGE] == 2 {
        y = ch_value(ch_path(m),m[CH_POS],m[CH_EDGE],1)+m[CH_AIR]
        if m[M_Y] != y { stop("Off the surveyed chute") }
    }
    put(decimal(b)," ",decimal(m[M_STAGE])," ",decimal(m[M_FLOOR])," ",decimal(m[M_TICK])," ")
    put(decimal(m[M_X])," ",decimal(m[M_Y])," ",decimal(m[M_Z])," ",decimal(m[M_ORBIT])," ")
    put(decimal(m[M_AIR])," ",decimal(m[M_MODE])," ",decimal(m[M_FLAP])," ",decimal(m[M_SPRING])," ",decimal(m[M_BELLS])," ",decimal(m[M_FORM])," ",decimal(m[CH_STARS])," ",decimal(m[CH_SPEED]),"\n")
}
HUMBOLDT
./tools/helio run "$d/trace.txt" Heliograph/assets/heliograph.pack =19 --allow functions --memory 256000000 --steps 20000000000
