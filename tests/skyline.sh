#!/bin/bash
# Reproduce the input trace and optionally render the 12-second circuit.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
if (( $# > 2 || $# == 1 )); then echo 'Usage: bash tests/skyline.sh [new.tsv new.mp4]' >&2; exit 2; fi
if (( $# == 2 )); then test ! -e "$1" && test ! -e "$2" || exit 2; fi
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp "$root"/game/*.txt "$root"/Heliograph/shared/{scene,hud}.txt "$root"/tests/{check-skyline,skyline,spiral}.txt "$d/"
run_skyline() {
    "$root/tools/helio" run "$d/check-skyline.txt" "$root/Heliograph/assets/heliograph.pack" "=$1" --allow functions --memory 512000000 --steps 80000000000
}
run_skyline 0 > "$d/skyline.tsv"
cmp "$d/skyline.tsv" "$root/tests/skyline.tsv"
echo 'PASS nine landings, both bells and the rooftop seal, three dives, 720 updates from a fresh session'
if (( $# == 0 )); then exit 0; fi
cp "$d/skyline.tsv" "$1"
{ for i in 1 2 3; do run_skyline "$i"; done; } |
    ffmpeg -nostdin -n -loglevel error -f rawvideo -pixel_format bgr0 -video_size 640x360 -framerate 60 -i pipe:0 -an -vf format=yuv420p -c:v libx264 -threads 4 -preset veryfast -crf 11 -movflags +faststart "$2"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$2")" = 720
