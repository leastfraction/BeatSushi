BeatSushi developer tools (not needed to use the plug-in)
=========================================================
Everything here runs offline, without REAPER. It checks the EEL2/Lua source; it
cannot replace a test in the host (threading of @gfx vs @sample, real fonts,
sample-accurate MIDI timing, undo/automation behaviour and the file dialogs).

Quick start
  ./build_harness.sh        # builds _bin/eel_compile, eel_run, eel_gfx (gcc; clones WDL once,
                            #  or WDL_DIR=/path/to/WDL)
  ./run_all_checks.sh       # runs everything below; prints ALL CHECKS PASSED
  python3 build_singlefile.py       # regenerate extras/BeatSushi_singlefile.jsfx
  python3 build_manifest.py         # regenerate ../BUILD_MANIFEST.json (SHA-256 of every file)

Tools
  check_compile.sh [jsfx]   compiles every section (imports first, then @init ... @gfx) with
                            WDL's portable EEL2 compiler. Catches syntax errors, undefined
                            functions, wrong argument counts of user functions and wrong
                            import order. Does NOT check JSFX built-in arities.
  check_names.py            EEL2 names are case-insensitive: finds identifiers that differ
                            only in case (e.g. a CONSTANT and a local variable of the same
                            name silently alias each other).
  memory_map_check.py       reads every *_BASE constant from the JSFX, applies the size table
                            in the script, checks overlaps, maxmem and the FFT block rule.
                            Add a size when you add a region (it fails on unknown regions).
  run_tests.py + tests/     runtime tests in the EEL2 VM: skip/compact logic, slice-count guard,
                            limiter (ramp, 0 dBFS, clock beyond 2^32, no drift), save/load
                            round trip of the format-1 state, damaged slot, foreign data.
  run_gfx_tests.py          runs the REAL @gfx code with scripted mouse input (eel_gfx records
                            every gfx_* call): eye toggle, compact-view hit testing, empty
                            Slice State slot, notices, key-map bridge.
  gfx_preview.py OUTDIR     renders Vice/Dusk x collapsed view off/on to PNG from the same
                            recording (Pillow; Liberation fonts stand in for Arial/Courier New,
                            so text metrics differ slightly from REAPER).
  run_lua_tests.py          mock-REAPER test of the companion's route naming (needs lupa).
  build_singlefile.py       generates the single-file build (library code at the top of @init).
  build_manifest.py         SHA-256 manifest of all shipped files.
  asset_generators/         gen_svg_vice.py, gen_svg_synthwave.py (Dusk), gen_asset_pack.py:
                            rebuild the plates (bg_vice.png, bg_dusk.png, no baked version text)
                            and controls_neutral_0.png + manifest (ids 0-73 pixel-identical to
                            the approved atlas, 74-77 = view-toggle eye). Needs cairosvg,
                            Pillow, numpy and headless Chrome; output goes to _assetbuild/
                            (env BEATSUSHI_ASSET_OUT); copy the results into BeatSushi_assets/.

Harness notes
  - prep.py rewrites slider(x)/spl(x) calls and drops text before the first section, so keep
    code inside sections (the single-file build puts the library at the top of @init).
  - UI_*_BASE constants are defined inside @gfx; the tests define them in a prelude.
  - file_string is a stub; file_var/file_mem/file_avail are backed by a float stream, which also
    mimics REAPER's float storage (values must stay below 2^24 to be exact).
  - time_precise() returns a constant, so notices never expire in the harness.
