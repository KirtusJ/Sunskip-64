#!/bin/sh
# Recompute the evidence and compare all rows, including the failing
# diagnostics if a new renderer puts a surface in front of the player.
set -eu
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
trap 'exit 1' HUP INT TERM
sh tests/sight.sh 8 > "$d/fixed"
sh tests/moving-view.sh > "$d/moving"
gzip -dc review/sight.txt.gz > "$d/ref"
cmp "$d/ref" "$d/fixed"
gzip -dc review/moving-view.txt.gz > "$d/ref"
cmp "$d/ref" "$d/moving"
awk 'BEGIN { m=99999 }
  NF != 5 || $5 <= 0 { exit 1 }
  $5 < m { m=$5 }
  END { if (NR!=39168 || m!=676) exit 1; print "PASS",NR,"static poses, minimum ratio",m,"per thousand" }
' "$d/fixed"
awk 'BEGIN { m=99999; left=640; top=360 }
  NF != 8 || $6 <= 0 { exit 1 }
  $6 < m { m=$6 }
  $7 < left { left=$7 } $7 > right { right=$7 }
  $8 < top { top=$8 } $8 > bottom { bottom=$8 }
  END { if (NR!=15312 || m!=667 || left!=308 || right!=332 || top!=99 || bottom!=290) exit 1
        print "PASS",NR,"moving poses, minimum ratio",m,"per thousand" }
' "$d/moving"
