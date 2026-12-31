#!/bin/sh
set -eu
cd "$(dirname "$0")/game"
exec sh Play.sh "$@"
