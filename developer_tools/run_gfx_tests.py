#!/usr/bin/env python3
"""UI behaviour tests: drive the real @gfx code with scripted mouse input (eel_gfx harness).
usage: run_gfx_tests.py"""
import re, sys
sys.argv = sys.argv[:1]
from gfx_preview import Scene, setup_for

total = failed = 0
def result(name, out, expect):
    global total, failed
    vals = {int(float(a)): float(b) for a, b in re.findall(r"^\[([-\d.]+)\] ([-\d.eE+]+)$", out, re.M)}
    for k, (desc, want) in sorted(expect.items()):
        total += 1
        got = vals.get(k)
        ok = got is not None and abs(got - want) < 1e-6
        if not ok: failed += 1
        print("  %s %s.%d %s%s" % ("PASS" if ok else "FAIL", name, k, desc, "" if ok else "  (got %r, want %r)" % (got, want)))

def click(x, y, scale=2, shift=0):
    pos = "mouse_x=%d;mouse_y=%d;" % (x * scale, y * scale)
    sh = "ui_shift_forced=%d;" % shift
    return [pos + "mouse_cap=0;", pos + "mouse_cap=%d;" % (1 + (8 if shift else 0)), pos + "mouse_cap=0;", "mouse_cap=0;mouse_x=-50;mouse_y=-50;"]

def scenario(setup, clicks, check):
    sc = Scene()
    frames = [""]
    for c in clicks: frames += click(*c)
    frames += check if isinstance(check, list) else [check]
    logs, out = sc.run(setup, frames)
    return logs, out

print("== eye toggle / compact view ==")
logs, out = scenario(setup_for(5, 0, (1, 4, 5), 4), [(614, 67)],
    "dbg2(1,ui_hide_skipped); dbg2(2,selected); dbg2(3,ui_notice); dbg2(4,slider1);")
result("eye", out, {1: ("click on the eye enters the compact view", 1), 2: ("selected skipped slice 5 -> nearest playable (slot 4 -> 3)", 3),
                    3: ("notice 35 shown", 35), 4: ("slice count untouched", 8)})
logs, out = scenario(setup_for(6, 0, (1, 4, 5), 4), [(614, 67), (614, 67)],
    "dbg2(1,ui_hide_skipped); dbg2(2,selected); dbg2(3,ui_notice);")
result("eye2", out, {1: ("second click leaves the compact view", 0), 3: ("notice 36 shown", 36)})

print("== compact view: selection and hidden controls ==")
setup = setup_for(5, 1, (1, 4, 5), 0)
# visible slots 0,2,3,6,7 each take 20% of the 960px waveform: x = 50 + 960*(0.1 + 0.2*k)
logs, out = scenario(setup, [(50 + 960 * 0.3, 200)], "dbg2(1,selected); dbg2(2,ui_hide_skipped);")
result("hit", out, {1: ("click in 2nd visible region selects slot 2", 2), 2: ("still compact", 1)})
logs, out = scenario(setup, [(50 + 960 * 0.7, 200)], "dbg2(1,selected);")
result("hit2", out, {1: ("click in 4th visible region selects slot 6", 6)})
# a click exactly where the hidden (full-view) divider between slot 0/1 would be: no drag, no split
b = 0.125
logs, out = scenario(setup, [(50 + 960 * b, 340)], "dbg2(1,BOUND_BASE[1]*1000); dbg2(2,slider1); dbg2(3,ui_notice);")
result("hidden", out, {1: ("hidden divider position untouched", 125), 2: ("count untouched", 8)})
logs, out = scenario(setup, [(50 + 960 * 0.3, 200)], "dbg2(1,slider1);")
# empty Slice State slot in compact view: must not save+reset
logs, out = scenario(setup, [(695, 67)], "dbg2(1,slice_state_valid(0)); dbg2(2,ui_notice); dbg2(3,BOUND_BASE[2]*1000);")
result("emptyslot", out, {1: ("no snapshot saved in compact view", 0), 2: ("notice 34 (not available in compact view)", 34), 3: ("geometry untouched", 250)})
setup_full = setup_for(5, 0, (1, 4, 5), 0)
logs, out = scenario(setup_full, [(695, 67)], "dbg2(1,slice_state_valid(0)); dbg2(2,ui_notice);")
result("emptyslot_full", out, {1: ("full view: empty slot saves", 1), 2: ("notice 12", 12)})

print("== notices ==")
# an old error must not hide a newer notice on the status line
logs, out = scenario(setup_full, [], ["load_error=3;", "ui_note(14);", "dbg2(1,ui_msg);"])
result("notice", out, {1: ("newest notice wins over a stale load error", 14)})
logs, out = scenario(setup_full, [], ["ui_note(14);", "load_error=3;", "dbg2(1,ui_msg);"])
result("notice2", out, {1: ("a NEW load error is shown (the error clears the notice)", 0)})

print("== key-map bridge (route names follow the compact mapping) ==")
logs, out = scenario(setup_for(5, 0, (1, 4, 5), 0), [],
    ["runtime_token=5; gmem[3131]=5; gmem[3130]=1;",
     "dbg2(1,gmem[3132]); dbg2(2,gmem[3135]); dbg2(3,gmem[3136]); dbg2(4,gmem[3137]-NOTE_BASE[1]); dbg2(5,gmem[3138]-NOTE_BASE[2]); dbg2(6,gmem[3141]-NOTE_BASE[3]); dbg2(7,gmem[3142]-NOTE_BASE[4]); dbg2(8,gmem[3143]);"])
result("keymap", out, {1: ("reply seq echoed", 1), 2: ("slot 1 -> first key", 60), 3: ("skipped slot 2 -> -1", -1), 4: ("slot 3 -> 2nd key", 0),
                       5: ("slot 4 -> 3rd key", 0), 6: ("slot 7 -> 4th playable key", 0), 7: ("slot 8 -> 5th playable key", 0), 8: ("slots beyond the count -> -1", -1)})
logs, out = scenario(setup_for(5, 0, (1, 4, 5), 0), [],
    ["runtime_token=5; gmem[3131]=9; gmem[3130]=1;", "dbg2(1,gmem[3132]);"])
result("keymap_other", out, {1: ("request for another instance's token is ignored", 0)})

print("\n%d checks, %d failed" % (total, failed))
sys.exit(1 if failed else 0)
