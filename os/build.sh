#!/bin/sh
# Create a reusable base, complete with the checked Heliograph Hall.
set -eu
if [ "$#" -ne 4 ]; then
    echo "Usage: sh os/build.sh TAILORBIRD_OS HUMBOLDT CANARY NEW_DIRECTORY" >&2
    exit 2
fi
os=$(realpath "$1")
hb=$(realpath "$2")
cn=$(realpath "$3")
dest=$(realpath -m "$4")
check_rev() {
    test "$(git -C "$1" rev-parse HEAD)" = "$2" || {
        echo "Expected revision $2 in $1" >&2
        exit 1
    }
}
check_rev "$os" 8af82692479d54d6aa11be3a46fb4cc280439885
check_rev "$hb" 32e42db79d6a222f8ee434e8cf417022855d6b6c
check_rev "$cn" 40454ed08d8c0da3f647e7894f0ff05c27acad36
cd "$(dirname "$0")/../Heliograph"
project=$PWD
mkdir "$dest"
# Use tracked bytes even when the caller has pending edits or local builds.
unpack() {
    mkdir "$dest/$2"
    git -C "$1" archive --format=tar HEAD > "$dest/source.tar"
    tar -xf "$dest/source.tar" -C "$dest/$2"
    rm "$dest/source.tar"
}
unpack "$os" os
unpack "$hb" humboldt
unpack "$cn" canary
s="$dest/os"
"$dest/humboldt/humboldt" run tailorbird/stage.txt "$s/system.txt" \
    "$s/assets/apps.txt" "$s/build.txt" --read . --write "$s"
cd "$s"
sh tools/make.sh ../humboldt ../canary
./hall.humboldt functions | grep '^helio_validate('
./hall.humboldt functions | grep '^helio_draw('
cd "$project/.."
sh os/repack.sh "$dest" "$dest/sunskip"
