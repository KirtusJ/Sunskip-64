#!/bin/bash
# Render either silent host demonstration and its space-delimited
# input trace. Requires two fresh paths, FFmpeg, libx264 and ffprobe.
set -euo pipefail
if [[ ( $# != 2 && ( $# != 3 || ${3:-} != lantern ) ) || -e $1 || -e $2 || $1 == "$2" ]]; then
    echo 'Usage: bash tests/check-chute-tour.sh NEW_TRACE.tsv NEW_MOVIE.mp4 [lantern]' >&2
    exit 2
fi
village=0
frames=2040
title='Eclipse and Solstice'
if [[ ${3:-} == lantern ]]; then
    village=1
    frames=1800
    title='Lantern Run'
fi
root=$(cd "$(dirname "$0")/.." && pwd)
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp "$root"/Heliograph/shared/{scene,hud}.txt "$root"/game/*.txt \
   "$root"/tests/{chutepilot,chutecheckpilot,chutetour}.txt "$d"
printf '\nfn ch_start_room(m) { _begin_course(m,2) }\n' >>"$d/motion.txt"
"$root/tools/helio" make "$d/chutetour.txt" --output "$d/tour.hb"
render_chute() {
    "$root/tools/helio" run "$d/tour.hb" "$root/Heliograph/assets/heliograph.pack" \
       "=$1" "=$village" --allow functions --memory 512000000 --steps 20000000000
}
render_chute 10 > "$d/tour.tsv"
awk -v frames="$frames" -v village="$village" '
    NF != 13 {exit 1}
    NR > 1 {
        expected = village ? "LANTERN" : ($1 < 1033 ? "ECLIPSE" : "SOLSTICE")
        if ($1 != NR-2 || $3 != 2 || $13 != expected) exit 1
    }
    END {if (NR != frames + 1) exit 1}' "$d/tour.tsv"
{
    for i in {0..9}; do render_chute "$i"; done
} | ffmpeg -nostdin -n -loglevel error -f rawvideo -pixel_format bgr0 -video_size 640x360 -framerate 60 -i pipe:0 -an \
      -vf format=yuv420p -c:v libx264 -threads 3 -preset veryfast -crf 13 -movflags +faststart \
      -metadata title="Sunskip 64 | Aurora Chute | $title" "$d/tour.mp4"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$d/tour.mp4")" = "$frames"
cp -n "$d/tour.tsv" "$1"
cp -n "$d/tour.mp4" "$2"
echo "PASS $title, $frames frames with input trace"
