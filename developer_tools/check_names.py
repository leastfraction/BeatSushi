#!/usr/bin/env python3
"""EEL2 variable names are case-insensitive: flag identifiers that differ only by case
(e.g. a CONSTANT and a local variable that would silently alias each other)."""
import re, glob, collections, os, sys
pkg = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = ""
for f in [os.path.join(pkg, "BeatSushi.jsfx")] + sorted(glob.glob(os.path.join(pkg, "BeatSushi_lib", "*"))):
    t = open(f, encoding="utf-8").read()
    t = "\n".join(l for l in t.split("\n") if not l.startswith(("slider", "desc:", "in_pin", "out_pin", "filename", "options", "tags", "import")))
    src += t + "\n"
src = re.sub(r"//.*", "", src)
src = re.sub(r'"[^"\n]*"', '""', src)
ids = set(re.findall(r"(?<![\w.#$])[A-Za-z_][A-Za-z_0-9]*", src))
g = collections.defaultdict(set)
for i in ids:
    if len(i) > 1: g[i.lower()].add(i)
bad = {k: v for k, v in g.items() if len(v) > 1}
for k, v in sorted(bad.items()):
    print("case collision:", sorted(v))
print("case-insensitive name check:", "FAILED" if bad else "OK (%d identifiers)" % len(ids))
sys.exit(1 if bad else 0)
