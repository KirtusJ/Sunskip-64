#!/bin/sh
# Reuse the checked kernel and Heliograph Hall from a completed base.
# Refresh the Humboldt game and screen layer in a new staging directory.
set -eu
export LC_ALL=C
if [ "$#" -ne 2 ]; then echo "Usage: sh os/repack.sh BASE_BUILD NEW_DIRECTORY" >&2; exit 2; fi
base=$(realpath "$1")
dest=$(realpath -m "$2")
here=$(CDPATH= cd "$(dirname "$0")" && pwd)
game=$(realpath "$here/../game")
hg=$(realpath "$here/../Heliograph")
h="$base/humboldt/humboldt"
mkdir "$dest"
s="$dest/os"
mkdir "$s"
(cd "$base/os" && sha256sum -c "$here/base.sha256" --quiet)
test "$(sha256sum "$h" | cut -d ' ' -f 1)" = c78645390d945f449e1641b918d857e2d8fd304234eccc57c333fe3386611294
tar -C "$base/os" --exclude='*.iso' --exclude=made.log -cf "$dest/base.tar" .
tar -C "$s" -xf "$dest/base.tar"
rm "$dest/base.tar"
cd "$s"
cmp "$hg/core/render.txt" hall/heliograph.txt
cmp "$hg/tailorbird/swift.txt" hall/swift.txt
cmp "$hg/assets/heliograph.pack" assets/heliograph.pack
cmp "$hg/shared/scene.txt" lib/scene.txt
cmp "$hg/shared/hud.txt" lib/hud.txt
"$h" run "$here/overlay.txt" "$base/os/programs/screen.txt" "$here/keys.txt" --output programs/screen.txt
cp "$here/sunskip.txt" programs/sunskip.txt
cp "$here/sunskip.icon" assets/icons/sunskip.icon
cat "$here/app.txt" >> assets/apps.txt
printf '%s\n' 'program sunskip programs/sunskip.txt' \
    'file sunskip.icon assets/icons/sunskip.icon' \
    'file programs/sunskip.txt programs/sunskip.txt' >>system.txt
for f in "$game"/*.txt; do
    name=$(basename "$f")
    if [ -e "lib/$name" ]; then echo "Name already in use by OS library: $name" >&2; exit 1; fi
    cp "$f" "lib/$name"
    printf 'file lib/%s lib/%s\n' "$name" "$name" >>system.txt
done
mkdir "$dest/check"
cp lib/*.txt programs/sunskip.txt "$dest/check/"
"$h" make "$dest/check/sunskip.txt" --output "$dest/check/game.hb"
"$h" code "$dest/check/game.hb" "$dest/check/game.eh"
"$h" run build.txt system.txt --read . --allow programs --allow log \
    --memory 1800000000 --steps 1000000000000 --output "$dest/staged.iso" > "$dest/build.log" 2>&1 ||
    { tail -6 "$dest/build.log" >&2; exit 1; }
"$h" run "$here/verify.txt" "$dest/staged.iso" "$dest/check/game.hb" "$dest/check/game.eh" \
    --memory 600000000 --read .
cd "$dest"
mv staged.iso Sunskip-64.iso
sha256sum Sunskip-64.iso | tee SHA256SUMS
