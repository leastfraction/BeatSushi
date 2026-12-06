#!/bin/bash
# Compile every section of a JSFX (modular or single-file) with the offline EEL2 compiler.
# usage: check_compile.sh [path/to/BeatSushi.jsfx]   (default: the modular build)
HERE="$(cd "$(dirname "$0")" && pwd)"; PKG="$(dirname "$HERE")"
JSFX="${1:-$PKG/BeatSushi.jsfx}"
OUT="$(mktemp -d)"
python3 "$HERE/prep.py" "$JSFX" "$OUT" chk "$(dirname "$JSFX")" > "$OUT/args.txt" || exit 2
"$HERE/_bin/eel_compile" $(cat "$OUT/args.txt")
RC=$?; rm -rf "$OUT"; exit $RC
