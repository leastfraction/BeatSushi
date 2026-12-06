#!/bin/bash
# Builds the offline EEL2 compiler/runtime harness into developer_tools/_bin.
# Needs gcc and (once) network access for the WDL clone, or WDL_DIR=/path/to/WDL.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
WDL_DIR="${WDL_DIR:-$HERE/_wdl}"
[ -d "$WDL_DIR/WDL/eel2" ] || git clone --depth 1 https://github.com/justinfrankel/WDL.git "$WDL_DIR"
E2="$WDL_DIR/WDL/eel2"
mkdir -p "$HERE/_bin"
SRCS="$E2/nseel-compiler.c $E2/nseel-eval.c $E2/nseel-ram.c $E2/nseel-yylex.c $E2/nseel-cfunc.c $E2/nseel-caltab.c $E2/nseel-lextab.c"
gcc -w -DEEL_TARGET_PORTABLE -I$E2 -I$E2/.. "$HERE/eel_compile.c" $SRCS -lm -o "$HERE/_bin/eel_compile"
gcc -w -DEEL_TARGET_PORTABLE -I$E2 -I$E2/.. "$HERE/eel_run.c" $SRCS -lm -o "$HERE/_bin/eel_run"
gcc -w -DEEL_TARGET_PORTABLE -I$E2 -I$E2/.. "$HERE/eel_gfx.c" $SRCS -lm -o "$HERE/_bin/eel_gfx"
echo "built $HERE/_bin/eel_compile, eel_run, eel_gfx"
