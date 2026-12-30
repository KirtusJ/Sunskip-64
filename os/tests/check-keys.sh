#!/bin/sh
# Exercise exactly the app input code used in the image, without needing
# a running desktop. The emulator tests check actual delivery and focus.
set -eu
here=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
runner="$here/../tools/helio"
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
trap 'exit 1' HUP INT TERM
{
    sed -n '/^data SS_SCAN = /p' "$here/keys.txt"
    sed -n -e '/^const APP_/p' -e '/^data APP_/p' -e '/^fn app_button(/,/^}/p' -e '/^fn app_keys(/,/^}/p' -e '/^fn app_context(/,/^}/p' "$here/sunskip.txt"
    cat "$here/tests/input.txt"
} > "$t/test.txt"
"$runner" run "$t/test.txt" --steps 10000000000
