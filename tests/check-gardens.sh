#!/bin/sh
# Exercise both slopes from a fresh scene using only the game's input interface.
set -eu
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
cp game/*.txt Heliograph/shared/hud.txt Heliograph/shared/scene.txt tools/gardens.txt "$d/"
tools/helio run "$d/gardens.txt" Heliograph/assets/heliograph.pack =0 --allow functions --memory 512000000 --steps 140000000000 > "$d/out"
cmp review/measure/lawns.tsv "$d/out"
awk 'NF!=9 || ($1!=1 && $1!=2) || $2<4 || $2>26 || $3<15 || $3>44 || seen[$1,$2,$3]++ {exit 1}
  $7==24+3*$1 {win[$1]++; if($2==10 && $3==21 && $5==2000) nominal++}
  $7==17 && $2==10 && $3==44 {late++}
  $1==1 {x[$2,$3]=$4; t[$2,$3]=$9}
  $1==2 && ($4!=-x[$2,$3] || $9!=t[$2,$3]) {exit 1}
  END {if(NR!=1380 || nominal!=2 || late!=2 || win[1]!=258 || win[2]!=258)exit 1
       print "PASS",NR,"garden approaches,",win[1],"west and",win[2],"east bell landings. Both late flaps missed."}
' "$d/out"
