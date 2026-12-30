#!/bin/sh
# Start Tailorbird on a private virtual LAN. The extracted image is always opened as a snapshot.
set -eu
cd "$(dirname "$0")"
QEMU=${QEMU:-}
OVMF=${OVMF:-}
if [ "$#" -ne 0 ]; then echo 'Usage: sh Play.sh' >&2; exit 2; fi
if [ -z "$QEMU" ]; then QEMU=qemu-system-x86_64; fi
if [ -z "$OVMF" ]; then
    OVMF=firmware
    if [ ! -f "$OVMF/OVMF_CODE_4M.fd" ] || [ ! -f "$OVMF/OVMF_VARS_4M.fd" ]; then
        OVMF=/usr/share/OVMF
    fi
fi
command -v "$QEMU" >/dev/null 2>&1 || { echo 'Install QEMU x86 or set QEMU to its executable path.' >&2; exit 1; }
python3 -B prepare.py
for f in Sunskip-64.iso "$OVMF/OVMF_CODE_4M.fd" "$OVMF/OVMF_VARS_4M.fd"; do
    test -f "$f" || { printf 'Missing %s\n' "$f" >&2; exit 1; }
done
echo 'Tailorbird OS   /   Open the menu, search for Sunskip, then press Enter.'
exec "$QEMU" -machine q35 -m 1024 -smp 2 -accel tcg,thread=multi -cpu max \
  -drive "if=pflash,format=raw,readonly=on,file=$OVMF/OVMF_CODE_4M.fd" \
  -drive "if=pflash,format=raw,snapshot=on,file=$OVMF/OVMF_VARS_4M.fd" \
  -drive if=none,id=d0,format=raw,snapshot=on,file=Sunskip-64.iso \
  -device virtio-blk-pci,drive=d0,bootindex=0 \
  -vga none -device VGA,edid=on,xres=1280,yres=800,vgamem_mb=64 \
  -netdev user,id=lan,restrict=on,ipv6=off -device virtio-net-pci,netdev=lan,romfile= -serial stdio
