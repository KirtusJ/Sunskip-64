#!/bin/sh
# Use Blender only to inspect or rebuild the art. Players can run the disk directly.
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d "$PWD/.readback.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
blender -b --disable-autoexec Concert.blend --python-exit-code 1 -P export.py
blender -b --disable-autoexec Concert.blend --python-exit-code 1 -P export.py \
    -- --one sun-0.hg "$work/rebaked.hg"
cmp sun-0.hg "$work/rebaked.hg"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
    -P sculpt.py -- "$work/new.blend"
blender -b --disable-autoexec "$work/new.blend" --python-exit-code 1 -P export.py
python3 -B study.py

