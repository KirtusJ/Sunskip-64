#!/bin/bash
# Fly the mail routes from new sessions. The regular pilot gets to
# each launch island. Only subsequent inputs are rendered here.
set -euo pipefail
if [[ $# -ne 2 || -e $1 || -e $2 || $1 == "$2" ]]; then echo 'Usage: bash tools/mailtour.sh NEW.tsv NEW.mp4' >&2;exit 2;fi
root=$(cd "$(dirname "$0")/.." && pwd)
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp "$root"/game/*.txt "$root"/Heliograph/shared/{scene,hud}.txt "$root"/tests/{mailpilot,flight2,chutepilot}.txt "$root/tools/mailtour.txt" "$d/"
emit() {
for room in 3 0 1 4;do
    "$root/tools/helio" run "$d/mailtour.txt" "$root/Heliograph/assets/heliograph.pack" "=$room" "=$1" --allow functions --memory 512000000 --steps 80000000000
done
}
echo 'frame buttonmask stage x y z yaw pitch vx vy vz floor label' > "$1"
emit 0 | awk '{$1=NR-1; print}' >> "$1"
test "$(wc -l < "$1")" = 1244
emit 1 | ffmpeg -nostdin -loglevel error -n -f rawvideo -pix_fmt bgr0 -s 640x360 -framerate 60 -i pipe:0 -c:v libx264 -threads 3 -preset veryfast -crf 12 -pix_fmt yuv420p -movflags +faststart "$2"
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$2")" = 1243
