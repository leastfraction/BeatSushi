#!/usr/bin/env python3
"""BeatSushi memory-map check.

Reads every NAME_BASE=<number> constant out of BeatSushi.jsfx, matches it with the
size table below (sizes from reading the code; update both when a region
changes), and verifies: no overlaps, everything fits in maxmem, every *_BASE in
the source is accounted for, and the 65536-slot block rule for the FFT scratch.
usage: memory_map_check.py [path/to/BeatSushi.jsfx]
"""
import re, sys, os
here = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "BeatSushi.jsfx")
src = open(path, encoding="utf-8").read()
consts = {}
for m in re.finditer(r"^\s*([A-Z0-9_]+_BASE)\s*=\s*(\d+)\s*;", src, re.M):
    consts[m.group(1)] = int(m.group(2))
m = re.search(r"maxmem=(\d+)", src)
MAXMEM = int(m.group(1))

MS = 32
SIZES = {  # name: number of slots
 "STAGING_SAMPLE_BASE": 3600000, "PEAK_BASE": 1024,
 "NOTE_BASE": MS, "GAIN_BASE": MS, "PAN_BASE": MS, "POS_BASE": MS, "VEL_BASE": MS,
 "ACTIVE_BASE": MS, "BOUND_BASE": MS+1, "PITCH_BASE": MS, "FLASH_BASE": MS,
 "REVERSE_BASE": MS, "MODE_BASE": MS,
 "FADE_IN_BASE": MS, "FADE_OUT_BASE": MS, "FADE_IN_LAST_BASE": MS, "FADE_OUT_LAST_BASE": MS,
 "CURSOR_SEQ_BASE": MS, "BUS_L_BASE": MS, "BUS_R_BASE": MS, "HOLD_L_BASE": MS, "HOLD_R_BASE": MS,
 "RATE_PHASE_BASE": MS, "LP1_L_BASE": MS, "LP1_R_BASE": MS, "LP2_L_BASE": MS, "LP2_R_BASE": MS,
 "VOICE_ACTIVE_BASE": 16, "VOICE_SLICE_BASE": 16, "VOICE_POS_BASE": 16, "VOICE_LEN_BASE": 16,
 "VOICE_FIRST_BASE": 16, "VOICE_LAST_BASE": 16, "VOICE_STEP_BASE": 16, "VOICE_VEL_BASE": 16,
 "VOICE_REV_BASE": 16, "VOICE_SEQ_BASE": 16, "VOICE_HELD_BASE": 16, "VOICE_CHAN_BASE": 16,
 "VOICE_NOTE_BASE": 16, "VOICE_RELEASE_BASE": 16, "VOICE_PREVIEW_BASE": 16, "VOICE_BEND_BASE": 16,
 "EV_CHANNEL_BASE": 512, "EV_TYPE_BASE": 512, "EV_VALUE_BASE": 512,
 "STUT_RATE_BASE": MS, "SKIP_BASE": MS+1, "STUT_MOD_BASE": 16, "STUT_SHIFT_KEY_BASE": 16,
 "STUT_SHIFT_CC_BASE": 16, "MIDI_BEND_BASE": 16, "VOICE_STUTTER_BASE": 64,
 "STUT_REMAIN_BASE": 64, "STUT_AGE_BASE": 64, "STUT_INTERVAL_BASE": 64,
 "HIST_BASE": None, "STATE_BASE": None,           # sized from SNAP_STRIDE below
 "STATE_LAST_AUDIO_BASE": 64, "STATE_RELEASE_BASE": 64,
 "IR_RAW_BASE": 96000, "IR_HSPEC_BASE": 2*192*1024, "IR_XSPEC_BASE": 64*192*1024,
 "IR_AGE_BASE": 64*192, "IR_INPUT_BASE": 64*256, "IR_OUTPUT_BASE": 64*256, "IR_DRY_BASE": 64*256,
 "IR_OVERLAP_BASE": 64*256, "IR_ACTIVITY_BASE": 64, "IR_FFT_BASE": 1024, "IR_SUM_BASE": 1024,
 "LIM_AUDIO_BASE": MS*1024*2, "LIM_QINDEX_BASE": MS*1024, "LIM_QPEAK_BASE": MS*1024,
 "LIM_HEAD_BASE": MS, "LIM_TAIL_BASE": MS, "LIM_GAIN_BASE": MS, "LIM_SUM_BASE": MS,
 "LIM_RED_BASE": MS, "LIM_WANT_BASE": MS*1024,
 "REC_PRE_BASE": 8192*2,
 "UI_PAL_BASE": 16*3, "UI_MAG_BASE": 960, "UI_SLICE_BASE": 960, "UI_IR_PREVIEW_BASE": 88,
 "UI_COMPACT_START_BASE": MS, "UI_COMPACT_END_BASE": MS, "UI_ATLAS_META_BASE": 78*4,
}
def const(name):
    m = re.search(r"^\s*%s\s*=\s*(\d+)\s*;" % name, src, re.M)
    return int(m.group(1))
stride = const("SNAP_STRIDE")
SIZES["HIST_BASE"] = const("HIST_MAX") * stride
SIZES["STATE_BASE"] = const("STATE_COUNT") * stride
# SAMPLE bank 0 starts at 0 (active bank) and has the same size as the staging bank.
regions = [("SAMPLE_BANK0", 0, const("MAX_SLOTS"))]
bad = 0
for k, v in sorted(consts.items()):
    if k not in SIZES:
        print("UNKNOWN region (add a size):", k, v); bad += 1; continue
    regions.append((k, v, SIZES[k]))
for k in SIZES:
    if k not in consts:
        print("size table entry has no constant in source:", k); bad += 1
regions.sort(key=lambda r: r[1])
for a, b in zip(regions, regions[1:]):
    if a[1] + a[2] > b[1]:
        print("OVERLAP", a, "with", b); bad += 1
top = max(r[1] + r[2] for r in regions)
print("regions", len(regions), "problems", bad, "highest slot", top, "maxmem", MAXMEM,
      "OK" if top <= MAXMEM else "EXCEEDS")
if top > MAXMEM: bad += 1
for name in ("IR_FFT_BASE", "IR_SUM_BASE"):
    s = consts[name]; e = s + SIZES[name] - 1
    same = s // 65536 == e // 65536
    print(name, "65536-block", s // 65536, e // 65536, "same block" if same else "CROSSES")
    if not same: bad += 1
# record-state bound: 33 BOUND entries, 32 slices; bank 0 must not hit staging
sys.exit(1 if bad else 0)
