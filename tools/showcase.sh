#!/bin/bash
set -euo pipefail
test "$#" = 2 || { echo 'Usage: bash tools/showcase.sh NEW.tsv NEW.mp4' >&2; exit 2; }
root=$(cd "$(dirname "$0")/.." && pwd)
test ! -e "$1" && test ! -e "$2" || exit 2
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp "$root"/game/*.txt "$root"/Heliograph/shared/{scene,hud}.txt "$root"/tests/{nests,flight2,spiral,chutepilot}.txt "$root/tools/showcase.txt" "$d/"
run_showcase() {
    "$root/tools/helio" run "$d/showcase.txt" "$root/Heliograph/assets/heliograph.pack" "=$1" --allow functions --memory 512000000 --steps 80000000000
}
run_showcase 0 > "$1"
{ for ((i=1; i<=( $(wc -l < "$1")+238 )/240; ++i)); do run_showcase "$i"; done; } | ffmpeg -nostdin -n -loglevel error -f rawvideo -pixel_format bgr0 -video_size 640x360 -framerate 60 -i pipe:0 -an -vf format=yuv420p -c:v libx264 -threads 4 -preset veryfast -crf 11 -movflags +faststart "$2"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$2")" = "$(($(wc -l < "$1")-1))"
