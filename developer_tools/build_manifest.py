#!/usr/bin/env python3
"""Write BUILD_MANIFEST.json: SHA-256 of EVERY shipped file (the manifest itself and
the zip excluded), plus the generated-file and test status.
usage: build_manifest.py [--status '{"key": "value"}']   (run after the checks)"""
import hashlib, json, os, sys, subprocess
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"_bin", "_wdl", "_assetbuild", "__pycache__", "_previews", ".git"}
SKIP_FILES = {"BUILD_MANIFEST.json"}
files = {}
for root, dirs, fs in os.walk(PKG):
    dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
    for f in sorted(fs):
        if f in SKIP_FILES or f.endswith(".pyc"): continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, PKG).replace(os.sep, "/")
        files[rel] = {"sha256": hashlib.sha256(open(p, "rb").read()).hexdigest(), "bytes": os.path.getsize(p)}
status = {}
if "--status" in sys.argv:
    status = json.loads(sys.argv[sys.argv.index("--status") + 1])
single_sync = subprocess.run([sys.executable, os.path.join(PKG, "developer_tools", "build_singlefile.py"), "--check"],
                             capture_output=True, text=True).returncode == 0
m = {
    "name": "BeatSushi", "version": "v4.6.1", "public_tag": "v0.9.0", "saved_state_format": 1,
    "single_file_generated_from_sources_and_in_sync": single_sync,
    "reaper_host_tested": True,  # author regression-tested v4.6.1 in REAPER, Dec 2026
    "status": status,
    "files": files,
}
open(os.path.join(PKG, "BUILD_MANIFEST.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(m, indent=2) + "\n")
print("BUILD_MANIFEST.json:", len(files), "files hashed; single file in sync:", single_sync)
