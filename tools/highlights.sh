#!/bin/bash
# All film chapters come from the shipped game and actual button sequences.
set -euo pipefail
if [[ $# -ne 1 || -e $1 ]]; then echo 'Usage: bash tools/highlights.sh NEW.mp4' >&2;exit 2;fi
root=$(cd "$(dirname "$0")/.." && pwd)
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
bash "$root/tools/mailtour.sh" "$d/mail.tsv" "$d/mail.mp4"
bash "$root/tests/check-chute-tour.sh" "$d/lamp.tsv" "$d/lamp.mp4" lantern
bash "$root/tests/skyline.sh" "$d/sky.tsv" "$d/sky.mp4"
printf "file 'lamp.mp4'\nfile 'sky.mp4'\n" >"$d/list"
ffmpeg -v error -nostdin -n -f concat -i "$d/list" -c copy "$d/tour.mp4"
{ cat "$d/lamp.tsv"; tail -n+2 "$d/sky.tsv"; } > "$d/tour.tsv"
bash "$root/tools/controls.sh" "$d/mail" "$d/tour" "$1"
