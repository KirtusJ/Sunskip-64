#!/bin/bash
set -euo pipefail
if [ "$#" -ne 1 ]; then echo 'Usage: bash tools/replay.sh NEW_VIDEO.mp4' >&2; exit 2; fi
size=1280:720
crf=14
if [[ ${SUNSKIP_NATIVE:-0} == 1 ]]; then size=640:360; crf=16; fi
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$root"/game/*.txt "$root"/Heliograph/shared/{scene,hud}.txt "$root/tests/"{flight2,chutepilot}.txt "$root/tools/replay.txt" "$work/"
"$root/tools/helio" make "$work/replay.txt" --output "$work/replay.hb"
{
    for i in {0..19}; do
        "$root/tools/helio" run "$work/replay.hb" "$root/Heliograph/assets/heliograph.pack" "=$i" --allow functions --memory 512000000 --steps 20000000000
    done
} | ffmpeg -nostdin -n -hide_banner -loglevel error -f rawvideo -pixel_format bgr0 -video_size 640x360 -framerate 60 -i pipe:0 -an -vf "scale=$size:flags=neighbor,format=yuv420p" -c:v libx264 -threads 4 -preset veryfast -crf "$crf" -movflags +faststart -metadata title="Sunskip 64 | Air Mail | All 40 crystals" "$1"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$1")" = 6000
