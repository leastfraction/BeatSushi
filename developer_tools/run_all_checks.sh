#!/bin/bash
# Full offline verification. Needs gcc, python3 (+ Pillow for the gfx tests, lupa for the Lua test).
# usage: developer_tools/run_all_checks.sh
HERE="$(cd "$(dirname "$0")" && pwd)"; PKG="$(dirname "$HERE")"; cd "$HERE"
rc=0
[ -x _bin/eel_run ] || ./build_harness.sh || exit 2
echo "### 1. generated single file in sync";            python3 build_singlefile.py --check || rc=1
echo "### 2. case-insensitive name collisions";         python3 check_names.py || rc=1
echo "### 3. compile every section (modular)";          ./check_compile.sh | grep -c '^ok' ; ./check_compile.sh | grep -v '^ok' && rc=1
echo "### 4. compile every section (single file)";      ./check_compile.sh "$PKG/extras/BeatSushi_singlefile.jsfx" | grep -v '^ok' && rc=1
echo "### 5. memory map";                               python3 memory_map_check.py || rc=1
echo "### 6. runtime tests (skip, limiter, save/load)"; python3 run_tests.py | tail -3; python3 run_tests.py >/dev/null || rc=1
echo "### 7. UI tests (scripted mouse on real @gfx)";   python3 run_gfx_tests.py | tail -2; python3 run_gfx_tests.py >/dev/null || rc=1
echo "### 8. Lua companion (mock REAPER)";              python3 run_lua_tests.py | tail -2; python3 run_lua_tests.py >/dev/null || rc=1
echo "### result: $([ $rc = 0 ] && echo ALL CHECKS PASSED || echo FAILURES)"; exit $rc
