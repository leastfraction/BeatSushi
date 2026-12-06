#!/usr/bin/env python3
"""Offline runtime tests for BeatSushi (EEL2 harness, no REAPER needed).

Each test file prints `[id] 1` lines through chk(id, condition); the line's
trailing comment is the description. Needs _bin/eel_run (build_harness.sh).
usage: run_tests.py [path/to/BeatSushi.jsfx]
"""
import os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
JSFX = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(PKG, "BeatSushi.jsfx")
EEL_RUN = os.path.join(HERE, "_bin", "eel_run")
TESTS = os.path.join(HERE, "tests")
TMP = tempfile.mkdtemp(prefix="bs_tests_")

def prep():
    out = os.path.join(TMP, "sec")
    r = subprocess.run([sys.executable, os.path.join(HERE, "prep.py"), JSFX, out, "t",
                        os.path.dirname(JSFX)], capture_output=True, text=True, check=True)
    toks = r.stdout.split()
    return [(toks[i], toks[i + 1]) for i in range(0, len(toks), 2)]

SECS = prep()
SRC = open(JSFX, encoding="utf-8").read()

def write_prelude():
    p = os.path.join(TMP, "prelude.eel")
    lines = ["gmem=21990000;"]
    # UI_*_BASE constants are defined inside @gfx only; tests need them in @init scope.
    for m in re.finditer(r"^\s*(UI_[A-Z_]+_BASE)\s*=\s*(\d+)\s*;", SRC, re.M):
        lines.append("%s=%s;" % (m.group(1), m.group(2)))
    for m in re.finditer(r"^slider(\d+):(-?[\d.]+)<", SRC, re.M):
        lines.append("slider%s=%s;" % (m.group(1), m.group(2)))
    open(p, "w").write("\n".join(lines) + "\n")
    return p
PRELUDE = write_prelude()

def sec(name):
    for fl, f in SECS:
        if f.endswith("main_%s.eel" % name):
            return f
    raise KeyError(name)

def args_for(files, with_serialize=False):
    a = ["1", os.path.join(TESTS, "chk_lib.eel")]
    for fl, f in SECS:
        if "main_init" in f:
            a += ["0", f]
        elif "main_" in f:
            continue
        else:
            a += [fl, f]
    a += ["0", PRELUDE]
    for f in files:
        if f == "SERIALIZE":
            a += ["0", sec("serialize")]
        else:
            a += ["0", f if os.path.isabs(f) else os.path.join(TESTS, f)]
    return a

def run(files, stream_mode=None, stream_file=None):
    env = dict(os.environ)
    if stream_mode:
        env["STREAM_MODE"] = stream_mode
        env["STREAM_FILE"] = stream_file
    r = subprocess.run([EEL_RUN] + args_for(files), capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr

def describe(testfile):
    d = {}
    for line in open(os.path.join(TESTS, testfile), encoding="utf-8"):
        m = re.search(r"\bchk\((\d+),(.*?)(?://\s*(.*))?$", line)
        if m:
            d[int(m.group(1))] = (m.group(3) or m.group(2)).strip()
    return d

total = failed = 0
def report(name, testfile, out):
    global total, failed
    desc = describe(testfile)
    seen = {}
    for m in re.finditer(r"^\[([-\d.]+)\] ([-\d.eE+]+)$", out, re.M):
        seen[int(float(m.group(1)))] = float(m.group(2))
    bad_compile = [l for l in out.splitlines() if l.startswith(("FAIL", "missing", "cannot"))]
    for l in bad_compile:
        print("  COMPILE/RUN ERROR:", l); failed += 1; total += 1
    for tid, d in sorted(desc.items()):
        total += 1
        ok = seen.get(tid) == 1.0
        if not ok: failed += 1
        print("  %s %s.%02d %s" % ("PASS" if ok else "FAIL", name, tid, d))

def section(title):
    print("== %s ==" % title)

section("skip / compact logic")
rc, out = run(["setup_common.eel", "t_skip.eel"]); report("skip", "t_skip.eel", out)

section("limiter")
rc, out = run(["setup_common.eel", "t_limiter.eel"]); report("limiter", "t_limiter.eel", out)

section("misc invariants")
rc, out = run(["setup_common.eel", "t_misc.eel"]); report("misc", "t_misc.eel", out)

section("serialize format 1: write -> read round trip")
stream = os.path.join(TMP, "state.bin")
rc, out = run(["setup_common.eel", "t_serial_w.eel", "SERIALIZE"], "w", stream)
if "FAIL" in out: print(out)
data = open(stream, "rb").read()
floats = struct.unpack("<%df" % (len(data) // 4), data)
total += 1
hdr_ok = floats[0] == 4346709.0 and floats[1] == 1.0
print("  %s header: magic=%d format=%d, %d floats written" % ("PASS" if hdr_ok else "FAIL", floats[0], floats[1], len(floats)))
failed += 0 if hdr_ok else 1
rc, out = run(["setup_common.eel", "t_serial_r.eel", "SERIALIZE", "t_serial_post.eel"], "r", stream)
report("serial", "t_serial_post.eel", out)

section("serialize: foreign / unknown data is ignored")
bad = os.path.join(TMP, "bad.bin")
open(bad, "wb").write(struct.pack("<20f", *[12345.0, 13.0] + [1.0] * 18))
rc, out = run(["setup_common.eel", "t_serial_badmagic_r.eel", "SERIALIZE", "t_serial_badmagic_post.eel"], "r", bad)
report("badmagic", "t_serial_badmagic_post.eel", out)
open(bad, "wb").write(b"")
rc, out = run(["setup_common.eel", "t_serial_badmagic_r.eel", "SERIALIZE", "t_serial_badmagic_post.eel"], "r", bad)
report("emptystream", "t_serial_badmagic_post.eel", out)

print("\n%d checks, %d failed" % (total, failed))
sys.exit(1 if failed else 0)
