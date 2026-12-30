#!/bin/bash
# Run after showcase.sh and check-chute-tour.sh. First two arguments are
# the film basenames without extensions. Third is a fresh MP4 filename.
set -euo pipefail
test "$#" = 3 || exit 2
# The school copy keeps one source pixel per pixel. The standalone film
# doubles both dimensions by nearest neighbour for full-screen playback.
size=1280:912
crf=14
if [[ ${SUNSKIP_NATIVE:-0} == 1 ]]; then size=640:456; crf=16; fi
root=$(cd "$(dirname "$0")/.." && pwd)
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp "$root"/Heliograph/shared/hud.txt "$root/tools/strip.txt" "$d/"
cat "$1.tsv" > "$d/input"
tail -n+2 "$2.tsv" >> "$d/input"
n=$(($(wc -l < "$d/input")-1))
split -l 480 <(tail -n+2 "$d/input") "$d/batch"
base=0
for i in "$d"/batch*; do
    echo 'frame buttonmask stage x y z yaw pitch vx vy vz floor label' > "$d/rows"
    cat "$i" >> "$d/rows"
    "$root/tools/helio" run "$d/strip.txt" "$d/rows" "=$(wc -l < "$i")" "=$base" "=$n" --steps 2000000000 --memory 300000000
    base=$((base+480))
done | ffmpeg -loglevel error -nostdin -n -i "$1.mp4" -i "$2.mp4" -f rawvideo -pixel_format bgr0 -video_size 640x96 -framerate 60 -i pipe:0 -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0,settb=1/60,setpts=N[game];[2:v]format=yuv420p[bar];[game][bar]vstack=inputs=2:shortest=1,settb=1/60,setpts=N,scale=$size:flags=neighbor,format=yuv420p[v]" -map '[v]' -an -r 60 -fps_mode cfr -enc_time_base 1:60 -movie_timescale 60000 -c:v libx264 -threads 5 -preset veryfast -crf "$crf" -metadata title="Sunskip 64 / Air Mail / Two-axis flight" -movflags +faststart "$3"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$3")" = "$n"
# A packet count alone can include a last frame the MP4 edit list discarded.
test "$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$3")" = "$n"
