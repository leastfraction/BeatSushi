#!/usr/bin/env python3
"""Build the BeatSushi v4.5.1 Vice / Dusk 2x asset pack on the box."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
PKG = HERE.parent.parent                      # package root (BeatSushi.jsfx lives here)
ROOT = HERE                                   # generators sit next to this file
ASSETS = PKG / "BeatSushi_assets"
# Output folder for a build (default: scratch folder, review before copying
# into BeatSushi_assets). Override with BEATSUSHI_ASSET_OUT.
PACK = Path(os.environ.get("BEATSUSHI_ASSET_OUT", str(PKG / "_assetbuild")))
SRC_MANIFEST = ASSETS / "controls_atlas_manifest.json"   # the 52 classic sprites
KNOB_UNI = ASSETS / "knob_neutral_unipolar_65f.png"
KNOB_BI = ASSETS / "knob_neutral_bipolar_65f.png"
PREVIEW = PACK / "asset_pack_preview.png"
ZIP_PATH = PACK / "asset_pack.zip"
VENV_PY = Path(os.environ.get("BEATSUSHI_PYTHON", sys.executable))

SANS = "Inter, 'IBM Plex Sans', Arial, Helvetica, sans-serif"
MONO = "'IBM Plex Mono', 'Courier New', Courier, monospace"

# Original 52 placements, copied verbatim for drop-in ids 0-51.
ORIG = json.loads(SRC_MANIFEST.read_text())

# ---------------------------------------------------------------------------
# Tiny SVG builder
# ---------------------------------------------------------------------------

out: list[str] = []
depth = [0]


def reset_svg() -> None:
    out.clear()
    depth[0] = 0


def w(s: str) -> None:
    out.append("  " * depth[0] + s)


def q(v) -> str:
    return escape(str(v), {"\"": "&quot;"})


def f(v) -> str:
    if isinstance(v, float):
        s = f"{v:.2f}".rstrip("0").rstrip(".")
        return s if s else "0"
    return str(v)


def attrs(d: dict) -> str:
    parts = []
    for k, v in d.items():
        if v is None:
            continue
        k = k.rstrip("_").replace("_", "-")
        parts.append(f'{k}="{q(v)}"')
    return " ".join(parts)


def el(tag, id_=None, text=None, **a) -> None:
    if id_ is not None:
        a = {"id": id_, **a}
    if text is None:
        w(f"<{tag} {attrs(a)}/>")
    else:
        w(f"<{tag} {attrs(a)}>{escape(text)}</{tag}>")


def g_open(id_=None, **a) -> None:
    d = dict(a)
    if id_ is not None:
        d = {"id": id_, **d}
    w("<g " + attrs(d) + ">")
    depth[0] += 1


def g_close() -> None:
    depth[0] -= 1
    w("</g>")


def rect(id_, x, y, w_, h, fill, stroke=None, rx=None, sw=None, **k) -> None:
    el("rect", id_, x=f(x), y=f(y), width=f(w_), height=f(h),
       rx=f(rx) if rx is not None else None, fill=fill, stroke=stroke,
       stroke_width=f(sw) if sw is not None else None, **k)


def line(id_, x1, y1, x2, y2, stroke, sw=1, **k) -> None:
    el("line", id_, x1=f(x1), y1=f(y1), x2=f(x2), y2=f(y2),
       stroke=stroke, stroke_width=f(sw), **k)


def circle(id_, cx, cy, r, fill, stroke=None, sw=None, **k) -> None:
    el("circle", id_, cx=f(cx), cy=f(cy), r=f(r), fill=fill,
       stroke=stroke, stroke_width=f(sw) if sw is not None else None, **k)


def path(id_, d, **k) -> None:
    el("path", id_, d=d, **k)


def text_mid(id_, x, y, s, size=11, fill="#1A1A1A", anchor="middle",
             bold=True, mono=False, ls=None) -> None:
    el("text", id_, s, x=f(x), y=f(y),
       font_family=MONO if mono else SANS,
       font_size=size, font_weight="700" if bold else "500",
       fill=fill, text_anchor=anchor, dominant_baseline="middle",
       letter_spacing=ls)


def defs_chrome() -> None:
    w("<defs>")
    depth[0] += 1
    w('<linearGradient id="btnFace" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#EEEEEE"/>')
    w('  <stop offset="100%" stop-color="#C4C4C4"/>')
    w("</linearGradient>")
    w('<linearGradient id="btnFaceHover" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#F6F6F6"/>')
    w('  <stop offset="100%" stop-color="#D2D2D2"/>')
    w("</linearGradient>")
    w('<linearGradient id="btnFacePressed" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#C8C8C8"/>')
    w('  <stop offset="100%" stop-color="#A8A8A8"/>')
    w("</linearGradient>")
    w('<linearGradient id="btnOn" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#4A4A4A"/>')
    w('  <stop offset="100%" stop-color="#2A2A2A"/>')
    w("</linearGradient>")
    w('<linearGradient id="btnOnHot" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#5A5A5A"/>')
    w('  <stop offset="100%" stop-color="#2E2E2E"/>')
    w("</linearGradient>")
    depth[0] -= 1
    w("</defs>")


def svg_start(width, height) -> None:
    reset_svg()
    w('<?xml version="1.0" encoding="UTF-8"?>')
    w(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
    )
    depth[0] += 1
    defs_chrome()


def svg_end() -> str:
    depth[0] = 0
    w("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Chrome primitives in layout (1x) units, typically inside scale(2)
# ---------------------------------------------------------------------------

def chamfer_btn(id_, x, y, w_, h, fill="url(#btnFace)", rx=3) -> None:
    rect(f"{id_}_under", x, y + 1.2, w_, h, "#0A0908", rx=rx, fill_opacity=0.85)
    rect(id_, x, y, w_, h, fill, rx=rx, stroke="#000000", sw=0.4, stroke_opacity=0.35)
    inset = max(2.2, rx * 0.7)
    line(f"{id_}_hi", x + inset, y + 1.1, x + w_ - inset, y + 1.1,
         "#FFFFFF", sw=0.7, stroke_opacity=0.28, stroke_linecap="round")
    line(f"{id_}_lo", x + inset, y + h - 1.15, x + w_ - inset, y + h - 1.15,
         "#000000", sw=0.7, stroke_opacity=0.22, stroke_linecap="round")


def face_for(state: str, on: bool = False) -> str:
    if on:
        return "url(#btnOnHot)" if state == "rec" else "url(#btnOn)"
    return {
        "hover": "url(#btnFaceHover)",
        "pressed": "url(#btnFacePressed)",
    }.get(state, "url(#btnFace)")


def ink_for(on: bool = False) -> str:
    return "#EFEFEF" if on else "#1E1E1E"


def paint_push(id_, lw, lh, label, size, state="normal", rx=None) -> None:
    """Push button in layout units, origin (0,0)."""
    fill = face_for(state)
    ink = "#1E1E1E"
    dx = dy = 0
    if state == "pressed":
        dx, dy = 0.8, 1.0
    chamfer_btn(id_, dx, dy, lw, lh, fill=fill, rx=rx if rx is not None else min(3.2, lh / 3))
    text_mid(f"{id_}_lab", dx + lw / 2, dy + lh / 2 + 0.2, label, size=size, fill=ink)


def paint_toggle(id_, lw, lh, label, size, on=False, lamp=True) -> None:
    fill = face_for("normal", on=on)
    ink = ink_for(on)
    chamfer_btn(id_, 0, 0, lw, lh, fill=fill, rx=min(3.5, lh / 2.4))
    if lamp:
        lamp_col = "#F0F0F0" if on else "#6A6A6A"
        circle(f"{id_}_lamp", 10, lh / 2, 2.7, lamp_col)
        text_mid(f"{id_}_lab", lw / 2 + 5, lh / 2 + 0.2, label, size=size, fill=ink)
    else:
        text_mid(f"{id_}_lab", lw / 2, lh / 2 + 0.2, label, size=size, fill=ink)


def paint_segmented(id_, lw, lh, left, right, right_on, size) -> None:
    mid = lw / 2
    chamfer_btn(f"{id_}_body", 0, 0, lw, lh, fill="url(#btnFace)", rx=min(3.5, lh / 2.4))
    if right_on:
        rect(f"{id_}_on", mid, 1, lw / 2 - 1, lh - 2, "url(#btnOn)", rx=min(3, lh / 2.6))
    else:
        rect(f"{id_}_on", 1, 1, lw / 2 - 1, lh - 2, "url(#btnOn)", rx=min(3, lh / 2.6))
    text_mid(f"{id_}_l", lw * 0.25, lh / 2 + 0.2, left, size=size,
             fill=ink_for(not right_on))
    text_mid(f"{id_}_r", lw * 0.75, lh / 2 + 0.2, right, size=size,
             fill=ink_for(right_on))


def paint_stepper_well(id_, x, y, w_, h) -> None:
    """Recessed OLED stepper chrome, no value text."""
    rect(f"{id_}_bez", x, y, w_, h, "#0C0C0E", rx=3, stroke="#484848", sw=0.8)
    rect(f"{id_}_well", x + 1, y + 1, w_ - 2, h - 2, "#121212", rx=2.2)
    cy = y + h / 2
    path(f"{id_}_left",
         f"M {f(x+9)} {f(cy)} L {f(x+16)} {f(y+6.2)} L {f(x+16)} {f(y+h-6.2)} Z",
         fill="#D0D0D0")
    path(f"{id_}_right",
         f"M {f(x+w_-9)} {f(cy)} L {f(x+w_-16)} {f(y+6.2)} L {f(x+w_-16)} {f(y+h-6.2)} Z",
         fill="#D0D0D0")


def paint_limiter(id_, lw, lh, kind: str) -> None:
    on = kind != "off"
    fill = face_for("normal", on=on)
    ink = ink_for(on)
    chamfer_btn(id_, 0, 0, lw, lh, fill=fill, rx=min(3.2, lh / 3))
    # Two lamps, matching the existing LCD atlas layout (left + right).
    # Strictly achromatic: dim gray, silver, or hot white — never red.
    left = "#F0F0F0" if on else "#6A6A6A"
    if kind == "on_hot":
        right = "#FFFFFF"
    elif kind == "on_idle":
        right = "#6A6A6A"
    else:
        right = "#6A6A6A"
    circle(f"{id_}_lamp_l", 11, lh / 2, 2.7, left)
    if kind == "on_hot":
        # Slightly larger, brighter right lamp (gain-reduction / hot).
        circle(f"{id_}_lamp_r_g", lw - 11, lh / 2, 4.2, "#FFFFFF", fill_opacity=0.35)
        circle(f"{id_}_lamp_r", lw - 11, lh / 2, 2.9, "#FFFFFF")
    else:
        circle(f"{id_}_lamp_r", lw - 11, lh / 2, 2.7, right)
    text_mid(f"{id_}_lab", lw / 2, lh / 2 + 0.2, "LIMIT", size=9, fill=ink)


def paint_fade(id_, kind: str, which: str) -> None:
    """Fade composite in sprite pixel space (already 2x). kind=base/off/thumb."""
    label = "FADE IN" if which == "in" else "FADE OUT"
    # Layout blit origin is (32, 516/542). Button is 76x18 at that origin.
    # Track lives at layout x=120, i.e. +88 from the blit origin = sprite x 176
    # after 2px origin pad. We draw in a scale(2) group translated by (2,2).
    if kind == "thumb":
        # 23x39 sprite, thumb ~8x17 layout plus shadow, 1px pad.
        # Draw in sprite pixels directly for a crisp 21x37 body.
        rect("th_sh", 3, 4, 16, 32, "#000000", rx=4, fill_opacity=0.5)
        rect("th", 2, 2, 16, 34, "url(#btnFace)", stroke="#1A1A1A", sw=1.2,
             rx=4, stroke_opacity=0.55)
        line("th_hi", 5, 4.5, 15, 4.5, "#FFFFFF", sw=1.2, stroke_opacity=0.28)
        return

    on = kind == "base"
    g_open(id_, transform="translate(2,2) scale(2)")
    chamfer_btn(f"{id_}_btn", 0, 0, 76, 18,
                fill="url(#btnOn)" if on else "url(#btnFace)", rx=3)
    circle(f"{id_}_lamp", 11, 9, 2.7, "#F0F0F0" if on else "#6A6A6A")
    text_mid(f"{id_}_lab", 44, 9.2, label, size=9, fill=ink_for(on))
    # Track relative to blit origin: layout x=120-32=88, y=9, w=180, h=6 groove
    track_x, track_y, track_w = 88, 9, 180
    rect(f"{id_}_groove", track_x, track_y - 1, track_w, 6, "#0C0C0E", rx=1.5)
    rect(f"{id_}_track", track_x + 1, track_y, track_w - 2, 4, "#1A1A1A", rx=1)
    if kind == "off":
        # Thumb parked at the start of the track (same place EEL2 starts it).
        px = track_x
        rect(f"{id_}_th_sh", px - 4, 0.5, 8, 17, "#000000", rx=2, fill_opacity=0.5)
        rect(f"{id_}_th", px - 4, -2, 8, 17, "url(#btnFace)",
             stroke="#1A1A1A", sw=0.6, rx=2, stroke_opacity=0.55)
        # "OFF" at the right of the 666-wide (2x) sprite.
        # Sprite 666px, scale(2)+translate(2,2) => layout x = (666-2)/2 = 332.
        # LCD OFF letters sit around sprite x 627-664 => layout ~312.5-331.
        text_mid(f"{id_}_off", 322, 9.2, "OFF", size=9, fill="#8A8A8A",
                 bold=True, ls="1.2")
    g_close()


def paint_increments(id_) -> None:
    # Sprite 284x51. SLICES at left (sprite x 1-72), well at x=99-282.
    # Draw in sprite pixels via scale(2) translate.
    g_open(id_, transform="translate(0,1.5) scale(2)")
    text_mid(f"{id_}_slices", 24.5, 11.2, "SLICES", size=9, fill="#C8C8C8",
             bold=True, ls="0.8")
    # well sprite 99-282 => layout 49.5-141, y slightly inset
    paint_stepper_well(id_, 49.5, 1.0, 91.5, 22)
    g_close()


def sprite_group(name, sx, sy, sw, sh, disabled=False):
    """Open a clipped sprite cell at atlas pixel coords."""
    g_open(name, transform=f"translate({sx} {sy})")
    # clip to cell so shadows can't leak into a neighbour
    w(f'<clipPath id="clip_{name}"><rect x="0" y="0" width="{sw}" height="{sh}"/></clipPath>')
    g_open(None, **{"clip-path": f"url(#clip_{name})"})
    if disabled:
        g_open(None, opacity="0.42")


def sprite_close(disabled=False):
    if disabled:
        g_close()
    g_close()  # clip
    g_close()  # translate


def layout_group(pad_x=2, pad_y=2):
    g_open(None, transform=f"translate({pad_x},{pad_y}) scale(2)")


# Layout sizes for the original 52 (1x)
LAYOUT = {
    "btn_browse_wav": (100, 24, "BROWSE WAV", 9),
    "btn_export": (84, 24, "EXPORT...", 9),
    "btn_undo": (56, 24, "UNDO", 9),
    "btn_redo": (56, 24, "REDO", 9),
    "btn_reset_even": (88, 22, "RESET EVEN", 9),
    "btn_fit_all": (62, 22, "FIT ALL", 9),
    "ctl_snap_zero": (88, 22, "SNAP 0-X", 9),
    "ctl_midi_follow": (104, 18, "MIDI FOLLOW", 8),
    "ctl_edit_all": (80, 18, "EDIT ALL", 8),
    "ctl_slice_reverse": (136, 22, "REVERSE", 10),
    "ctl_bit_reduction": (64, 22, "BIT", 9),
    "ctl_rate_reduction": (64, 22, "RATE", 9),
}

PUSH_STATES = ("normal", "hover", "pressed", "disabled")


def draw_original_sprite(name: str, sx, sy, sw, sh) -> None:
    disabled = name.endswith("__disabled")
    sprite_group(name, sx, sy, sw, sh, disabled=disabled)

    if name.startswith("btn_") and "__" in name:
        base, state = name.rsplit("__", 1)
        lw, lh, label, size = LAYOUT[base]
        layout_group()
        paint_push(name, lw, lh, label, size, state=state if state != "disabled" else "normal")
        g_close()
    elif name.startswith("ctl_snap_zero") or name.startswith("ctl_midi_follow") \
            or name.startswith("ctl_edit_all") or name.startswith("ctl_slice_reverse") \
            or name.startswith("ctl_bit_reduction") or name.startswith("ctl_rate_reduction"):
        base, state = name.rsplit("__", 1)
        lw, lh, label, size = LAYOUT[base]
        layout_group()
        paint_toggle(name, lw, lh, label, size, on=(state == "on"))
        g_close()
    elif name.startswith("ctl_limiter__"):
        kind = name.split("__", 1)[1]
        layout_group()
        paint_limiter(name, 76, 22, kind)
        g_close()
    elif name == "ctl_slice_playback__1shot":
        layout_group()
        paint_segmented(name, 136, 22, "1-SHOT", "GATE", False, 9)
        g_close()
    elif name == "ctl_slice_playback__gate":
        layout_group()
        paint_segmented(name, 136, 22, "1-SHOT", "GATE", True, 9)
        g_close()
    elif name == "ctl_ir_enable__on":
        layout_group()
        paint_segmented(name, 108, 18, "ON", "BYPASS", False, 8)
        g_close()
    elif name == "ctl_ir_enable__bypass":
        layout_group()
        paint_segmented(name, 108, 18, "ON", "BYPASS", True, 8)
        g_close()
    elif name == "ctl_increments__base_no_value":
        paint_increments(name)
    elif name in ("ctl_bit_depth__base_no_value", "ctl_sample_rate__base_no_value"):
        layout_group()
        paint_stepper_well(name, 0, 0, 104, 22)
        g_close()
    elif name == "ctl_slice_fade_in__base_no_value":
        paint_fade(name, "base", "in")
    elif name == "ctl_slice_fade_in__off":
        paint_fade(name, "off", "in")
    elif name == "ctl_slice_fade_in__thumb_only":
        paint_fade(name, "thumb", "in")
    elif name == "ctl_slice_fade_out__base_no_value":
        paint_fade(name, "base", "out")
    elif name == "ctl_slice_fade_out__off":
        paint_fade(name, "off", "out")
    elif name == "ctl_slice_fade_out__thumb_only":
        paint_fade(name, "thumb", "out")
    else:
        raise SystemExit(f"unhandled original sprite {name}")

    sprite_close(disabled=disabled)


# ---------------------------------------------------------------------------
# Extra sprites (ids 52+) packed on new rows below y=339
# ---------------------------------------------------------------------------

def pack_extras(start_y=343, width=2048, margin=4, gap=4):
    """Return list of (name, sx, sy, sw, sh, draw_cb) and atlas height."""
    extras = []

    def add(name, sw, sh, cb):
        extras.append([name, sw, sh, cb])

    # STUT stepper chrome (value drawn live by EEL2)
    add("ctl_stut__base_no_value", 278, 44,
        lambda n: (layout_group(), paint_stepper_well(n, 0, 0, 136, 18), g_close()))

    for st in PUSH_STATES:
        add(f"btn_clear__{st}", 102, 40,
            lambda n, st=st: (layout_group(),
                              paint_push(n, 48, 16, "CLEAR", 8,
                                         state=st if st != "disabled" else "normal"),
                              g_close()))

    add("ctl_input_mode__base_no_value", 194, 46,
        lambda n: (layout_group(), paint_push(n, 94, 19, "", 9), g_close()))
    add("ctl_input_thr__base_no_value", 190, 46,
        lambda n: (layout_group(), paint_push(n, 92, 19, "", 9), g_close()))

    rec_specs = [
        ("idle", "REC", "normal", False),
        ("arm", "ARM", "normal", False),
        ("rec", "REC", "rec", True),
        ("wait", "WAIT", "normal", False),
        ("stop", "STOP", "rec", True),
        ("arming", "ARMING", "normal", False),
    ]

    def paint_rec(n, label, state, on):
        layout_group()
        fill = face_for(state, on=on)
        ink = ink_for(on)
        chamfer_btn(n, 0, 0, 59, 19, fill=fill, rx=min(3.2, 19 / 3))
        if on:
            # Left lamp, bright when recording / stop
            circle(f"{n}_lamp", 8, 9.5, 2.4, "#F0F0F0")
            text_mid(f"{n}_lab", 59 / 2 + 4, 9.7, label, size=8, fill=ink)
        else:
            text_mid(f"{n}_lab", 59 / 2, 9.7, label, size=8 if label == "ARMING" else 9, fill=ink)
        g_close()

    for key, label, state, on in rec_specs:
        add(f"ctl_input_rec__{key}", 124, 46,
            lambda n, label=label, state=state, on=on: paint_rec(n, label, state, on))

    for st in PUSH_STATES:
        add(f"btn_input_cancel__{st}", 104, 46,
            lambda n, st=st: (layout_group(),
                              paint_push(n, 49, 19, "X", 9,
                                         state=st if st != "disabled" else "normal"),
                              g_close()))

    def paint_slot(n, kind):
        layout_group()
        if kind == "empty":
            rect(f"{n}_sh", 1, 1.4, 24, 22, "#000000", rx=3, fill_opacity=0.35)
            rect(n, 0, 0, 24, 22, "#121212", rx=3, stroke="#3A3A3A", sw=0.9)
        elif kind == "saved":
            rect(f"{n}_sh", 1, 1.4, 24, 22, "#000000", rx=3, fill_opacity=0.45)
            rect(n, 0, 0, 24, 22, "#E4E4E4", rx=3, stroke="#0A0A0A", sw=0.6)
        else:  # active
            rect(f"{n}_sh", 1, 1.4, 24, 22, "#000000", rx=3, fill_opacity=0.45)
            rect(n, 0, 0, 24, 22, "#F2F2F2", rx=3, stroke="#0A0A0A", sw=0.8)
            rect(f"{n}_hi", 1.5, 1.5, 21, 4, "#FFFFFF", rx=1.5, fill_opacity=0.18)
        g_close()

    add("ctl_slot__empty", 54, 52, lambda n: paint_slot(n, "empty"))
    add("ctl_slot__saved", 54, 52, lambda n: paint_slot(n, "saved"))
    add("ctl_slot__active", 54, 52, lambda n: paint_slot(n, "active"))

    def paint_merge(n, hover=False):
        layout_group(pad_x=4, pad_y=4)
        fill = "#F0F0F0" if hover else "#E4E4E4"
        circle(f"{n}_sh", 7.4, 7.6, 6.1, "#000000", fill_opacity=0.45)
        circle(n, 6, 6, 6, fill, stroke="#1A1A1A", sw=0.8)
        line(f"{n}_minus", 3, 6, 9, 6, "#1A1A1A", sw=1.25, stroke_linecap="round")
        g_close()

    add("ctl_merge_minus__normal", 36, 36, lambda n: paint_merge(n, False))
    add("ctl_merge_minus__hover", 36, 36, lambda n: paint_merge(n, True))

    # View toggle ("eye", ids 74-77): open = full waveform, closed = collapsed
    # view (skipped slices hidden). 28x26 layout key at the toolbar (600,54).
    def paint_eye(n, closed, hover):
        layout_group()
        if closed:
            chamfer_btn(n, 0, 0, 28, 26,
                        fill=face_for("rec" if hover else "normal", on=True), rx=3.2)
            ink = "#EFEFEF"
        else:
            chamfer_btn(n, 0, 0, 28, 26,
                        fill=face_for("hover" if hover else "normal"), rx=3.2)
            ink = "#1E1E1E"
        path(f"{n}_lid", "M 5.5 13 Q 14 4.2 22.5 13 Q 14 21.8 5.5 13 Z",
             fill="none", stroke=ink, stroke_width="1.5", stroke_linejoin="round")
        circle(f"{n}_pupil", 14, 13, 3.3, ink)
        if closed:
            line(f"{n}_slash_gap", 7.5, 20.5, 20.5, 5.5, "#2A2A2A", sw=3.6,
                 stroke_linecap="round")
            line(f"{n}_slash", 7.5, 20.5, 20.5, 5.5, ink, sw=1.6,
                 stroke_linecap="round")
        g_close()

    add("ctl_eye_open__normal", 62, 60, lambda n: paint_eye(n, False, False))
    add("ctl_eye_open__hover", 62, 60, lambda n: paint_eye(n, False, True))
    add("ctl_eye_closed__normal", 62, 60, lambda n: paint_eye(n, True, False))
    add("ctl_eye_closed__hover", 62, 60, lambda n: paint_eye(n, True, True))

    # pack
    placed = []
    x, y, row_h = margin, start_y, 0
    for name, sw, sh, cb in extras:
        if x + sw + margin > width:
            x = margin
            y += row_h + gap
            row_h = 0
        placed.append((name, x, y, sw, sh, cb))
        x += sw + gap
        row_h = max(row_h, sh)
    height = y + row_h + margin
    return placed, height


def build_atlas_svg(width=2048):
    extras, height = pack_extras(width=width)
    svg_start(width, height)

    placements = {}
    names = list(ORIG["names"])

    for name in ORIG["names"]:
        p = ORIG["placements"][name]
        sx, sy, sw, sh = p["sx"], p["sy"], p["sw"], p["sh"]
        placements[name] = {"id": p["id"], "page": 0, "sx": sx, "sy": sy, "sw": sw, "sh": sh}
        draw_original_sprite(name, sx, sy, sw, sh)

    next_id = 52
    for name, sx, sy, sw, sh, cb in extras:
        names.append(name)
        placements[name] = {"id": next_id, "page": 0, "sx": sx, "sy": sy, "sw": sw, "sh": sh}
        disabled = name.endswith("__disabled")
        sprite_group(name, sx, sy, sw, sh, disabled=disabled)
        cb(name)
        sprite_close(disabled=disabled)
        next_id += 1

    svg = svg_end()
    manifest = {
        "names": names,
        "placements": placements,
        "themes": ["Vice", "Dusk"],
        "atlas_size": width,
        "atlas_height": height,
        "scale": 2,
        "note": (
            "Ids 0-51 match v4.5.1 controls_atlas_manifest.json exactly "
            "(names, sx/sy/sw/sh) so UI_ATLAS_META_BASE is drop-in compatible. "
            "Ids 52+ are new shared chrome for controls that v4.5.1 still draws in EEL2."
        ),
    }
    return svg, manifest, height


# ---------------------------------------------------------------------------
# Icons (4x of 24x24 lock / 36x32 shirt)
# ---------------------------------------------------------------------------

def build_lock_svg(locked: bool) -> str:
    svg_start(96, 96)
    # Match theme0_* padding: locked bbox ~ (17,12,84,96), unlocked shackle to y=0.
    # Body sits on the bottom edge of the 96px canvas for both states.
    s = 5.0
    x = 17.0 - 5 * s   # body left = 17
    y = 96.0 - 21 * s  # body bottom = 96
    sw_shackle = 8.8
    g_open("lock")
    if locked:
        path("shackle",
             f"M {f(x+7*s)} {f(y+11*s)} "
             f"C {f(x+7*s)} {f(y+4.2*s)} {f(x+17*s)} {f(y+4.2*s)} {f(x+17*s)} {f(y+11*s)}",
             fill="none", stroke="#E8E8E8", stroke_width=f(sw_shackle),
             stroke_linecap="round")
    else:
        # Open shackle reaches y=0; right leg stops short of the body.
        path("shackle",
             f"M {f(x+5.4*s)} {f(y+10*s)} "
             f"L {f(x+5.4*s)} {f(14)} "
             f"C {f(x+5.4*s)} {f(0)} {f(x+17.2*s)} {f(0)} {f(x+17.2*s)} {f(14)} "
             f"L {f(x+17.2*s)} {f(y+7.0*s)}",
             fill="none", stroke="#E8E8E8", stroke_width=f(sw_shackle),
             stroke_linecap="round")
    body_fill = "#D0D0D0" if locked else "#E4E4E4"
    rect("body_sh", x + 5 * s + 2.0, y + 10 * s + 2.4, 14 * s, 11 * s,
         "#000000", rx=2.4 * s, fill_opacity=0.45)
    rect("body", x + 5 * s, y + 10 * s, 14 * s, 11 * s, body_fill,
         stroke="#3A3A3A", sw=4.4, rx=2.4 * s)
    circle("key", x + 12 * s, y + 14.5 * s, 1.6 * s, "#3A3A3A")
    line("stem", x + 12 * s, y + 14.5 * s, x + 12 * s, y + 18.2 * s,
         "#3A3A3A", sw=4.6, stroke_linecap="round")
    g_close()
    return svg_end()


def build_shirt_svg() -> str:
    svg_start(144, 128)
    # 4x of the 36x32 Vice/Dusk shirt_icon, nudged to similar padding
    # as theme0_shirt (bbox ~21,17,128,112).
    g_open("shirt", transform="translate(-6,-12) scale(4)")
    ox, oy = 8, 5
    body = (
        f"M {f(ox+6)} {f(oy+3)} "
        f"C {f(ox+8)} {f(oy+8)} {f(ox+16)} {f(oy+8)} {f(ox+18)} {f(oy+3)} "
        f"L {f(ox+24)} {f(oy+7)} "
        f"L {f(ox+21)} {f(oy+12)} "
        f"L {f(ox+21)} {f(oy+22)} "
        f"Q {f(ox+21)} {f(oy+24)} {f(ox+19)} {f(oy+24)} "
        f"L {f(ox+5)} {f(oy+24)} "
        f"Q {f(ox+3)} {f(oy+24)} {f(ox+3)} {f(oy+22)} "
        f"L {f(ox+3)} {f(oy+12)} "
        f"L {f(ox+0)} {f(oy+7)} Z"
    )
    path("sh", body, fill="#000000", fill_opacity=0.55,
         transform="translate(1.5 1.7)")
    path("body", body, fill="#E4E4E4", stroke="#B8B8B8", stroke_width="1.35",
         stroke_linejoin="round", stroke_linecap="round")
    g_close()
    return svg_end()


# ---------------------------------------------------------------------------
# Render helpers
# ---------------------------------------------------------------------------

def force_achromatic(path: Path) -> None:
    """Snap every pixel to R=G=B, keeping alpha untouched.

    MUST use float or int32 luma. int16 overflows: 255*2126 > 32767, which
    previously posterized this atlas into horizontal black/white zebra stripes
    and turned dark OLED wells into solid white boxes.
    """
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im)
    if a.ndim != 3 or a.shape[-1] != 4:
        raise SystemExit(f"force_achromatic expected (H, W, 4) RGBA, got {a.shape}")
    r = a[..., 0].astype(np.float64)
    g = a[..., 1].astype(np.float64)
    b = a[..., 2].astype(np.float64)
    y = np.clip(np.round(0.299 * r + 0.587 * g + 0.114 * b), 0, 255).astype(np.uint8)
    out = np.empty_like(a)
    out[..., 0] = y
    out[..., 1] = y
    out[..., 2] = y
    out[..., 3] = a[..., 3]
    Image.fromarray(out, "RGBA").save(path)


def cairosvg_png(svg_text: str, dest: Path, bg=None) -> None:

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path("/tmp") / (dest.stem + "_render.svg")
    tmp.write_text(svg_text, encoding="utf-8")
    code = (
        "import cairosvg\n"
        f"cairosvg.svg2png(url={str(tmp)!r}, write_to={str(dest)!r}, "
        f"background_color={bg!r})\n"
    )
    r = subprocess.run([str(VENV_PY), "-c", code], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"cairosvg failed for {dest}: {r.stderr}")


def render_plate(svg_path: Path, png_path: Path) -> str:
    """Chrome 2x first; fall back to cairosvg. Returns renderer used."""
    html = Path("/tmp/plates") / f"render_{png_path.stem}.html"
    html.parent.mkdir(parents=True, exist_ok=True)
    html.write_text(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:0;background:#000;width:1060px;height:600px;overflow:hidden;}"
        "img{display:block;width:1060px;height:600px;}"
        f"</style></head><body><img src='{svg_path.as_uri()}' width='1060' height='600' alt=''>"
        "</body></html>",
        encoding="utf-8",
    )
    user = Path(f"/tmp/chrome-{png_path.stem}")
    if user.exists():
        shutil.rmtree(user, ignore_errors=True)
    cmd = [
        "timeout", "25", "/usr/bin/google-chrome",
        "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
        "--virtual-time-budget=8000", "--run-all-compositor-stages-before-draw",
        "--force-device-scale-factor=2", "--window-size=1060,600",
        f"--user-data-dir={user}",
        f"--screenshot={png_path}",
        html.as_uri(),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if png_path.exists() and png_path.stat().st_size > 10000:
        from PIL import Image
        im = Image.open(png_path)
        if im.size == (2120, 1200):
            return "chrome"
        # wrong size — don't keep it
        png_path.unlink()
    # cairosvg fallback at 2x
    svg = svg_path.read_text()
    tmp = Path("/tmp") / (png_path.stem + "_cairo.svg")
    tmp.write_text(svg, encoding="utf-8")
    code = (
        "import cairosvg\n"
        f"cairosvg.svg2png(url={str(tmp)!r}, write_to={str(png_path)!r}, "
        f"output_width=2120, output_height=1200)\n"
    )
    r2 = subprocess.run([str(VENV_PY), "-c", code], capture_output=True, text=True)
    if r2.returncode != 0 or not png_path.exists():
        raise SystemExit(f"plate render failed ({png_path}): chrome={r.returncode} cairo={r2.stderr}")
    return "cairosvg"


def hex_to_f(h: str):
    h = h.lstrip("#")
    return tuple(round(int(h[i:i + 2], 16) / 255.0, 3) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(round(a[i] * (1 - t) + b[i] * t, 3) for i in range(3))


def palettes_json():
    vice = {
        "bg": "#0A0718", "ink": "#F4F6FF", "ink2": "#A8B4D4", "ink3": "#7A8298",
        "wave": "#3CFFF8", "sel": "#FF2D9A", "accent": "#FF3EB5",
        "trig": "#00FFC8", "rev": "#FF5AD6", "err": "#FF2D9A", "ok": "#00F0E8",
        "control": "#E4E4E4", "control_dk": "#3A3A3A", "lcd": "#121212",
        "shadow": "#000000", "sel_text": "#F4F6FF",
    }
    dusk = {
        "bg": "#16151C", "ink": "#E6E6EA", "ink2": "#9A9AA4", "ink3": "#6A6A74",
        "wave": "#7FB8B6", "sel": "#D494A4", "accent": "#C4859A",
        "trig": "#6A9EA8", "rev": "#C4859A", "err": "#B07090", "ok": "#7AAEB8",
        "control": "#E4E4E4", "control_dk": "#3A3A3A", "lcd": "#121212",
        "shadow": "#000000", "sel_text": "#E6E6EA",
    }

    def roles(p):
        bg, ink, lcd = hex_to_f(p["bg"]), hex_to_f(p["ink"]), hex_to_f(p["lcd"])
        return {
            "0_bg": {"rgb01": list(hex_to_f(p["bg"])), "hex": p["bg"]},
            "1_ink": {"rgb01": list(hex_to_f(p["ink"])), "hex": p["ink"],
                      "note": "status text, knob readouts, file info"},
            "2_secondary": {"rgb01": list(hex_to_f(p["ink2"])), "hex": p["ink2"],
                            "note": "static labels like GAIN/PAN if drawn by EEL2; INPUT, ZOOM"},
            "3_muted": {"rgb01": list(hex_to_f(p["ink3"])), "hex": p["ink3"],
                        "note": "+12/0/-12 pitch marks if drawn by EEL2"},
            "4_wave": {"rgb01": list(hex_to_f(p["wave"])), "hex": p["wave"]},
            "5_control": {"rgb01": list(hex_to_f(p["control"])), "hex": p["control"],
                          "note": "procedural chrome fallback; atlas/knobs already gray"},
            "6_dark_control": {"rgb01": list(hex_to_f(p["control_dk"])), "hex": p["control_dk"]},
            "7_accent": {"rgb01": list(hex_to_f(p["accent"])), "hex": p["accent"]},
            "8_shadow": {"rgb01": list(hex_to_f(p["shadow"])), "hex": p["shadow"]},
            "9_selected": {"rgb01": list(hex_to_f(p["sel"])), "hex": p["sel"],
                           "note": "selected slice + playhead"},
            "10_sel_text": {"rgb01": list(hex_to_f(p["sel_text"])), "hex": p["sel_text"]},
            "11_trigger": {"rgb01": list(hex_to_f(p["trig"])), "hex": p["trig"],
                           "note": "MIDI flash"},
            "12_reverse": {"rgb01": list(hex_to_f(p["rev"])), "hex": p["rev"],
                           "note": "reverse arrow"},
            "13_error": {"rgb01": list(hex_to_f(p["err"])), "hex": p["err"]},
            "14_ok": {"rgb01": list(hex_to_f(p["ok"])), "hex": p["ok"],
                      "note": "status LED, gate-badge may use accent/sel instead"},
            "15_lcd": {"rgb01": list(hex_to_f(p["lcd"])), "hex": p["lcd"]},
        }

    def paste(p, roles_d):
        lines = []
        for key, val in roles_d.items():
            role = int(key.split("_", 1)[0])
            r, g, b = val["rgb01"]
            lines.append(f"ui_pal({role},{r:.3f},{g:.3f},{b:.3f});")
        return " ".join(lines)

    vr, dr = roles(vice), roles(dusk)
    return {
        "roles": (
            "0 bg, 1 ink, 2 secondary, 3 muted, 4 wave, 5 control, "
            "6 dark control, 7 accent, 8 shadow, 9 selected, 10 sel text, "
            "11 trigger, 12 reverse, 13 error, 14 ok, 15 LCD"
        ),
        "vice": {
            "theme_label": "VICE",
            "hex": vice,
            "ui_pal": vr,
            "paste_into_bs_ui_jsfx_inc": paste(vice, vr),
        },
        "dusk": {
            "theme_label": "DUSK",
            "hex": dusk,
            "ui_pal": dr,
            "paste_into_bs_ui_jsfx_inc": paste(dusk, dr),
        },
        "notes": [
            "Values are RGB 0..1, 3 decimal places, ready to paste into ui_palette() in bs_ui.jsfx-inc.",
            "Existing ui_palette() derives roles 2/3/6/15 from bg/ink/lcd with a theme-0 formula. The values here are explicit theme colours (ink2/ink3/control_dk/lcd) and should be set directly rather than derived.",
            "Interactive chrome (buttons, knobs, steppers, faders, lock, shirt) is the shared achromatic atlas / filmstrip, not these palette roles.",
            "Gate badge in the SVG mockups uses magenta/sel; EEL2 can use role 9 or 7.",
        ],
    }


README = r'''BeatSushi v4.5.1 — Vice & Dusk 2x asset pack
==============================================

All artwork in this folder is 2x (coordinate-equivalent to the 1060x600
@gfx layout). Background plates are 2120x1200. The shared control atlas
uses the same scale:2 convention as v4.5.1 (ui_atlas blits at half the
sprite size). Icons are 4x of their 24x24 / 36x32 destinations, matching
theme0_locked/unlocked/shirt exactly.

Nothing in this pack was written to the developer's PC; it lives on the
build box so it can be copied in one click via the zip.

Files
-----
  bg_vice.png                      2120x1200 RGB  — static Vice chassis
  bg_dusk.png                      2120x1200 RGB  — static Dusk chassis
  controls_neutral_0.png           2048xH   RGBA — shared gray control atlas
  controls_neutral_manifest.json   placements, ids, blit coordinates
  icon_neutral_locked.png          96x96    RGBA — 4x of 24x24 dest
  icon_neutral_unlocked.png        96x96    RGBA — 4x of 24x24 dest
  icon_neutral_shirt.png           144x128  RGBA — 4x of 36x32 dest
  knob_neutral_unipolar_65f.png    120x7800 RGBA — approved 65-frame strip
  knob_neutral_bipolar_65f.png     120x7800 RGBA — approved 65-frame strip
  palettes_vice_dusk.json          ui_pal() RGB 0..1 values for both themes
  README.txt                       this file

Background plates — static vs live (EEL2)
-----------------------------------------
The plates are the exact Vice / Dusk chassis at 2x, with every dynamic or
interactive element removed. Current v4.5.1 has no background PNG and EEL2
already draws almost every label. If you blit a plate under the existing
@gfx code, BAKED labels will double up unless the listed gfx_drawstr /
gfx_printf calls are skipped (or drawn in a fully transparent colour).

BAKED on the plate (skip these EEL2 strings when a plate is used):
  - Wordmark BEAT + SUSHI, "CREATIVE SAMPLER", "v4.5.1", piano-key logo, hanko
  - Section titles and ticks: INPUT, IR, OUTPUT
  - Knob captions: GAIN, PAN, PITCH, MIX, TRIM, SATURATION, OUT GAIN
  - Pitch-zone marks +12 / 0 / -12 (Unicode minus on the plate: "−12")
  - Bento trays, top/bottom pinstripes, frames, perspective grid (Vice only)
  - Empty OLED well, bezel, scanlines (Vice), subtle zone lines + dashed
    centre/zero line (both). No waveform, no playhead, no dividers.
  - Empty IR well (fill, border, top/bottom ticks only)

LEFT BLANK on the plate (EEL2 must keep drawing these):
  - File info / "DROP A WAV TO BEGIN"          (top-right of the header)
  - DIVIDER ## and the divider time            (tool row)
  - ZOOM #.#x
  - The entire slice title: gfx_printf("SLICE %02d  -  %c%d", ...)
  - All knob / fade / IR readouts (100%, C, +0 st, ms, dB, IR filename/meta)
  - Status LED + status message line
  - Theme name ("VICE" / "DUSK") at gfx_x=ui_tx(997)-ui_theme_text_w, gfx_y=ui_ty(580)
    #ui_theme_label is drawn dynamically — do NOT bake it on the plate
  - Shirt icon, lock icon
  - Every interactive control (buttons, toggles, steppers, knobs, faders,
    slots, merge-minus, limiter, INPUT MANUAL/THR/REC/X, IR CLEAR, …)
  - Waveform silhouette, MIDI flashes, playhead, slice dividers, merge
    buttons, reverse/gate badges, slice index + note labels ("01 C4"…"08 C5")
  - IR thumbnail waveform, IR LED, "DROP IR WAV HERE"

Knobs
-----
Both strips are the already-approved artwork, copied as-is (not regenerated).

  Unipolar  (GAIN, MIX, SATURATION; also OUT GAIN — see caveat)
      65 frames, 120x120, stacked vertically = 120x7800
      Frame i = floor(fraction * 64 + 0.5), src y = i * 120
      Blit dest 60x60 at (cx-30, cy-30) in 1060x600 space
      Ticks light from far left up to the pointer.

  Bipolar   (PAN, PITCH)
      Same geometry. Tick 8 (frame 32) is 12 o'clock.
      Frames 0–32 light from the pointer in toward tick 8;
      frames 32–64 light from tick 8 out toward the pointer.
      PAN fraction = (PAN+1)/2 ; PITCH fraction = (PITCH+12)/24

  OUT GAIN caveat: range is -24..+12 dB, so 0 dB sits at 24/36 = 2/3 travel
  (~frame 43), not at 12 o'clock. Use the unipolar strip (or a dedicated
  asymmetric strip later). Do not blit the bipolar strip with
  (slider4+24)/36 and expect 0 dB at frame 32.

Atlas
-----
  controls_neutral_0.png is strictly achromatic (R=G=B) on a transparent
  RGBA background. Sprite styling matches the Vice/Dusk chamfered keys,
  charcoal "on" faces, recessed stepper wells, and fade tracks.

  Ids 0–51 are a drop-in for v4.5.1:
    same names, same sx/sy/sw/sh as controls_atlas_manifest.json
    and the hardcoded UI_ATLAS_META_BASE table.
    ui_atlas(id, x, y) already blits at (sw*ui_scale*0.5, sh*ui_scale*0.5).

  Internal sprite layout is preserved so live value text still lands:
    ctl_increments__base_no_value  — baked "SLICES" at sprite x 1–72,
                                     stepper well at x 99–282;
                                     EEL2 value at layout x=141, y=61
    ctl_bit_depth / ctl_sample_rate — well only; values at x=801, y=449/481
    fade base_no_value             — FADE IN/OUT in the ON state + empty track
                                     (track starts at layout x=120; blit at x=32)
    fade off                       — OFF-state button + thumb at track start +
                                     baked "OFF" at the right
    fade thumb_only                — 23x39 thumb, blitted at
                                     x = 115+180*value/50
    limiter on_hot                 — right lamp is bright white, never red
    disabled sprites               — same art as normal, opacity ~0.42
                                    (matches v4.5.1 median alpha ~107/255)

  Ids 52+ (new, packed on rows below y=339) cover controls v4.5.1 still
  draws procedurally. Use them when you wire those widgets to ui_atlas:

    ctl_stut__base_no_value        — recessed well + carets, no value
                                     (skip EEL2 "<" ">" when using this)
    btn_clear__normal/hover/pressed/disabled
    ctl_input_mode__base_no_value  — empty MANUAL/TRIGGER/TRANSP chrome
    ctl_input_thr__base_no_value   — empty THR chrome
    ctl_input_rec__idle/arm/rec/wait/stop/arming
                                     idle=REC, arm=ARM, rec=hot REC,
                                     wait=WAIT, plus STOP and ARMING
                                     (EEL2 currently also draws those two)
    btn_input_cancel__normal/hover/pressed/disabled   (baked "X")
    ctl_slot__empty/saved/active   — no numerals (EEL2 draws 1–5)
    ctl_merge_minus__normal/hover  — 12px-radius merge circle + minus

Icons
-----
  filename slots in v4.5.1 are themeN_unlocked / locked / shirt, blitted
  by ui_icon(theme, type, x, y, w, h) from 96x96 (types 0/1) or 144x128
  (type 2, shirt) to w*ui_scale x h*ui_scale. Swap in the neutral icons
  for Vice and Dusk, or add them as additional theme slots.

Integration reminder
--------------------
  1. Blit bg_vice.png or bg_dusk.png at (0,0) dest 1060x600 (or the scaled
     equivalent), then draw live EEL2 + atlas / knob strips / icons on top.
  2. Skip the baked label draws listed above, and skip the theme-name and
     SLICE-title areas (they are deliberately empty on the plate).
  3. Point filename:15+ at controls_neutral_0.png (shared by both themes)
     and keep UI_ATLAS_META_BASE for ids 0–51; append ids 52+ if used.
  4. Paste the ui_pal() lines from palettes_vice_dusk.json into
     bs_ui.jsfx-inc for the new theme indices.

Visual audit preview:
  write a preview next to the generated pack (no hard-coded machine path).
'''


def write_readme(manifest, plate_renderer, atlas_wh, files):
    extra = [
        "",
        "Generated file inventory (bytes and pixels)",
        "-------------------------------------------",
    ]
    for path, desc in files:
        p = Path(path)
        from PIL import Image
        if not p.exists():
            extra.append(f"  {p.name:40s}  (written below)  {desc}")
            continue
        try:
            im = Image.open(p)
            extra.append(f"  {p.name:40s}  {im.size[0]}x{im.size[1]:<5d}  {im.mode:4s}  {p.stat().st_size:9d} bytes  {desc}")
        except Exception:
            extra.append(f"  {p.name:40s}  {p.stat().st_size:9d} bytes  {desc}")
    extra += [
        "",
        f"  Atlas packed size: {atlas_wh[0]}x{atlas_wh[1]}  (well under the 8192 texture cap)",
        f"  Background plates rendered with: {plate_renderer}",
        f"  Original sprite count (ids 0-51): {len(ORIG['names'])}",
        f"  Total atlas sprites: {len(manifest['names'])}",
        "",
    ]
    (PACK / "README.txt").write_text(README + "\n".join(extra), encoding="utf-8")



def build_preview(atlas_path: Path, icons: list[Path], atlas_h: int) -> None:
    from PIL import Image, ImageDraw, ImageFont

    vice = Image.open(PACK / "bg_vice.png").convert("RGB").resize((1060, 600), Image.Resampling.LANCZOS)
    dusk = Image.open(PACK / "bg_dusk.png").convert("RGB").resize((1060, 600), Image.Resampling.LANCZOS)
    atlas = Image.open(atlas_path).convert("RGBA")

    def checker(w, h, s=8):
        im = Image.new("RGBA", (w, h), (40, 40, 44, 255))
        px = im.load()
        c1, c2 = (56, 56, 60, 255), (40, 40, 44, 255)
        for y in range(h):
            for x in range(w):
                px[x, y] = c1 if ((x // s) + (y // s)) % 2 == 0 else c2
        return im

    gap = 16
    pad = 24
    header = 56
    labels = 26
    plates_w = 1060 + gap + 1060
    atlas_row_w = max(plates_w, atlas.size[0])
    atlas_row = checker(atlas_row_w, atlas.size[1] + 8)
    atlas_row.paste(atlas, (0, 4), atlas)

    icon_h = 128 + 16
    icon_row = checker(atlas_row_w, icon_h)
    ix = 40
    for ip in icons:
        im = Image.open(ip).convert("RGBA")
        icon_row.paste(im, (ix, 8), im)
        ix += im.size[0] + 48 + 80

    W = atlas_row_w + pad * 2
    H = header + labels + 600 + gap + labels + atlas_row.size[1] + labels + icon_row.size[1] + pad
    canvas = Image.new("RGB", (W, H), (18, 18, 20))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf", 22
        )
        font_s = ImageFont.truetype(
            "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf", 15
        )
    except Exception:
        font = font_s = ImageFont.load_default()

    draw.text((pad, 16), "BeatSushi v4.5.1  —  Vice / Dusk  2x asset pack  (audit preview)",
              fill=(230, 230, 230), font=font)

    y = header
    draw.text((pad, y), "bg_vice.png  2120x1200  (shown 1/2)     static chassis, no live text or controls",
              fill=(200, 200, 200), font=font_s)
    draw.text((pad + 1060 + gap, y), "bg_dusk.png  2120x1200  (shown 1/2)     static chassis, no live text or controls",
              fill=(200, 200, 200), font=font_s)
    y += labels
    canvas.paste(vice, (pad, y))
    canvas.paste(dusk, (pad + 1060 + gap, y))
    y += 600 + gap
    draw.text((pad, y), f"controls_neutral_0.png  {atlas.size[0]}x{atlas.size[1]}  — strictly R=G=B, transparent background, ids 0-51 drop-in + extras",
              fill=(200, 200, 200), font=font_s)
    y += labels
    canvas.paste(atlas_row.convert("RGB"), (pad, y))
    y += atlas_row.size[1] + 8
    draw.text((pad, y), "icon_neutral_locked.png  96x96      icon_neutral_unlocked.png  96x96      icon_neutral_shirt.png  144x128",
              fill=(200, 200, 200), font=font_s)
    y += labels
    canvas.paste(icon_row.convert("RGB"), (pad, y))
    canvas.save(PREVIEW, optimize=True)
    print(f"wrote preview {PREVIEW} {canvas.size}")



def verify():
    from PIL import Image
    import numpy as np

    report = []
    for name in ("bg_vice.png", "bg_dusk.png"):
        im = Image.open(PACK / name)
        report.append(f"{name}: {im.size} {im.mode}")
        assert im.size == (2120, 1200), name
    atlas = Image.open(PACK / "controls_neutral_0.png")
    a = np.array(atlas)
    assert a.shape[2] == 4
    rgb, al = a[..., :3], a[..., 3]
    op = al > 8
    chroma = np.max(np.abs(rgb[op].astype(int) - rgb[op].astype(int).mean(axis=1, keepdims=True)), axis=1)
    max_ch = int(chroma.max()) if op.any() else 0
    report.append(f"atlas: {atlas.size} {atlas.mode}  max |R-G|/|G-B| chroma on opaque = {max_ch}")
    if max_ch > 2:
        # locate offenders
        yy, xx = np.where(op)
        bad = np.where(chroma > 2)[0]
        report.append(f"  WARNING non-gray pixels: {len(bad)}  e.g. {list(zip(xx[bad][:5], yy[bad][:5]))}")
    for name, sz in (("icon_neutral_locked.png", (96, 96)),
                     ("icon_neutral_unlocked.png", (96, 96)),
                     ("icon_neutral_shirt.png", (144, 128)),
                     ("knob_neutral_unipolar_65f.png", (120, 7800)),
                     ("knob_neutral_bipolar_65f.png", (120, 7800))):
        im = Image.open(PACK / name)
        arr = np.array(im)
        assert im.size == sz, (name, im.size, sz)
        assert im.mode == "RGBA"
        op = arr[..., 3] > 8
        ch = np.max(np.abs(arr[..., :3][op].astype(int) - arr[..., :3][op].astype(int).mean(axis=1, keepdims=True)), axis=1) if op.any() else np.array([0])
        report.append(f"{name}: {im.size} {im.mode}  max chroma {int(ch.max())}")
        ys, xs = np.where(op)
        if op.any():
            report.append(f"  bbox=({xs.min()},{ys.min()},{xs.max()+1},{ys.max()+1})")
    return "\n".join(report)


def main():
    PACK.mkdir(parents=True, exist_ok=True)

    # 1. Static plates
    print("== plates ==")
    env = os.environ.copy()
    env["BEATSUSHI_STATIC_PLATE"] = "1"
    plate_svg = {
        "vice": Path("/tmp/plates/bg_vice.svg"),
        "dusk": Path("/tmp/plates/bg_dusk.svg"),
    }
    plate_svg["vice"].parent.mkdir(parents=True, exist_ok=True)
    env["BEATSUSHI_STATIC_OUT"] = str(plate_svg["vice"])
    subprocess.check_call([sys.executable, str(ROOT / "gen_svg_vice.py")], env=env)
    env["BEATSUSHI_STATIC_OUT"] = str(plate_svg["dusk"])
    subprocess.check_call([sys.executable, str(ROOT / "gen_svg_synthwave.py")], env=env)

    r_v = render_plate(plate_svg["vice"], PACK / "bg_vice.png")
    r_d = render_plate(plate_svg["dusk"], PACK / "bg_dusk.png")
    plate_renderer = f"vice={r_v}, dusk={r_d}"
    print("plates:", plate_renderer)

    # 2. Atlas
    print("== atlas ==")
    svg, manifest, height = build_atlas_svg(2048)
    (PACK / "controls_neutral.svg").write_text(svg, encoding="utf-8")
    cairosvg_png(svg, PACK / "controls_neutral_0.png")
    force_achromatic(PACK / "controls_neutral_0.png")
    (PACK / "controls_neutral_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(f"atlas 2048x{height}, {len(manifest['names'])} sprites")

    # 3. Icons
    print("== icons ==")
    cairosvg_png(build_lock_svg(True), PACK / "icon_neutral_locked.png")
    cairosvg_png(build_lock_svg(False), PACK / "icon_neutral_unlocked.png")
    cairosvg_png(build_shirt_svg(), PACK / "icon_neutral_shirt.png")
    for _ic in ("icon_neutral_locked.png", "icon_neutral_unlocked.png", "icon_neutral_shirt.png"):
        force_achromatic(PACK / _ic)

    # 4. Knobs — copy approved originals, do not regenerate
    print("== knobs (copy as-is) ==")
    for _src, _name in ((KNOB_UNI, "knob_neutral_unipolar_65f.png"),
                        (KNOB_BI, "knob_neutral_bipolar_65f.png")):
        if _src.resolve() != (PACK / _name).resolve():
            shutil.copy2(_src, PACK / _name)

    # 5. Palettes + README
    pal = palettes_json()
    (PACK / "palettes_vice_dusk.json").write_text(json.dumps(pal, indent=2), encoding="utf-8")

    files = [
        (PACK / "bg_vice.png", "Vice static plate"),
        (PACK / "bg_dusk.png", "Dusk static plate"),
        (PACK / "controls_neutral_0.png", "shared gray atlas"),
        (PACK / "controls_neutral_manifest.json", "atlas manifest"),
        (PACK / "icon_neutral_locked.png", "lock icon 4x"),
        (PACK / "icon_neutral_unlocked.png", "unlock icon 4x"),
        (PACK / "icon_neutral_shirt.png", "shirt icon 4x"),
        (PACK / "knob_neutral_unipolar_65f.png", "approved unipolar strip"),
        (PACK / "knob_neutral_bipolar_65f.png", "approved bipolar strip"),
        (PACK / "palettes_vice_dusk.json", "ui_pal values"),
        (PACK / "README.txt", "pack notes"),
    ]
    write_readme(manifest, plate_renderer, (2048, height), files)

    # Don't ship the intermediate atlas SVG in the zip unless useful —
    # keep it next to the pack for iteration, but omit from the zip.
    print("== preview ==")
    build_preview(
        PACK / "controls_neutral_0.png",
        [PACK / "icon_neutral_locked.png",
         PACK / "icon_neutral_unlocked.png",
         PACK / "icon_neutral_shirt.png"],
        height,
    )

    print("== verify ==")
    print(verify())

    print("== zip ==")
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p, _ in files:
            zf.write(p, arcname=f"asset_pack_vice_dusk/{p.name}")
        zf.write(PREVIEW, arcname="asset_pack_vice_dusk_preview.png")
    print(f"wrote {ZIP_PATH} ({ZIP_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
