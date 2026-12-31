#!/bin/sh
set -eu
cd "$(dirname "$0")"
python generate.py
python -m ziglang cc -target wasm32-freestanding -O3 -std=c11 -fwrapv -fno-strict-aliasing -mbulk-memory -nostdlib -Wl,--no-entry -Wl,--export-memory -Wl,-z,stack-size=1048576 -Wl,--strip-all view.c -o view.wasm
