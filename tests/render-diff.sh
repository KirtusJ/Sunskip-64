#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp Heliograph/shared/{scene,hud}.txt game/*.txt "$d"
echo 'fn shot_begin(m,n) { _begin_course(m,n) }' >> "$d/motion.txt"
cat >"$d/sweep.txt" <<'HB'
use sun
fn main(pack,steps,room) {
    a = sk_new(pack)
    m = a[SK_M] s = a[SK_SCENE]
    for j in number(room) .. number(room)+1 {
        shot_begin(m,j)
        sk_level(a)
        for i in 0 .. number(steps) {
            m[M_ORBIT] = (i*73) & 1023
            m[M_ZOOM] = i%3
            m[M_CLEAR] = i%8
            if j != 2 {
                k = i%len(m[M_ROAD]) p = m[M_ROAD][k]
                m[M_X] = p[0] m[M_Z] = p[2] m[M_Y] = p[1]+i%11*100
                m[M_FLOOR] = k m[M_LAST] = k
            }
            sk_follow(a,m,1)
            f = sk_frame(a)
            put(s[10],hg_counts(s))
        }
    }
    return 0
}
HB
n=${1:-160}
case "$n" in (*[!0-9]*|'') exit 2 ;; esac
test "$n" -gt 0 && test "$n" -le 800 || exit 2
for r in reference helio; do
    for room in 0 1 2 3 4; do
        "tools/$r" run "$d/sweep.txt" Heliograph/assets/heliograph.pack "=$n" "=$room" --allow functions --memory 400000000 --steps 1500000000000
    done | python3 -c 'import hashlib,sys
h=hashlib.sha256(); total=0
while data:=sys.stdin.buffer.read(1048576):
    total+=len(data); h.update(data)
assert total==int(sys.argv[1])*5*(460800+36),total
print(h.hexdigest(),total)' "$n" > "$d/$r.sha"
    printf '%s ' "$r"
    cat "$d/$r.sha"
done
cmp "$d/reference.sha" "$d/helio.sha"
echo "PASS $((5*n)) views across five rooms, colour, depth and renderer counters"
