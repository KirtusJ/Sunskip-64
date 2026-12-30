#!/bin/bash
# Render the two lesson timelines, their controllers and the four guide stills
# under a fresh directory. No captures from an earlier build are reused.
set -euo pipefail
if [[ $# != 1 || -e $1 ]];then
  echo 'Usage: bash school/rebuild.sh NEW_DIRECTORY' >&2
  exit 2
fi
mkdir "$1"
out=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export SUNSKIP_NATIVE=1
python3 -B school/index.py >"$out/tape.js"
python3 -B school/wind.py >"$out/wind.js"
bash tools/replay.sh "$out/lesson.mp4"
bash tools/showcase.sh "$out/flight.tsv" "$scratch/flight.mp4"
bash tests/check-chute-tour.sh "$out/slide.tsv" "$scratch/slide.mp4"
cp "$out/flight.tsv" "$out/slide.tsv" "$scratch/"
bash tools/controls.sh "$scratch/flight" "$scratch/slide" "$out/sticks.mp4"
python3 -B school/sticks.py "$out" >"$out/sticks.js"
bash tools/mailtour.sh "$scratch/mail.tsv" "$scratch/mail.mp4"
bash tests/check-chute-tour.sh "$scratch/lantern.tsv" "$scratch/lantern.mp4" lantern
still(){
  ffmpeg -v error -nostdin -n -i "$scratch/$1.mp4" -vf "select=eq(n\\,$2)" -frames:v 1 -threads 1 -update 1 "$out/$3.png"
  test -s "$out/$3.png"
}
still flight 390 night
still mail 499 spur
still slide 1769 bridge
still lantern 1450 lantern
for clip in lesson sticks;do
  echo "$clip"
  ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames,width,height,avg_frame_rate -of csv=p=0 "$out/$clip.mp4"
done
