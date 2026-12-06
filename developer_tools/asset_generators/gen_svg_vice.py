#!/usr/bin/env python3
"""Generate the BeatSushi “Vice” (garish 1980s Miami Vice) interface for v4.6.1.

Same 1060×600 @gfx hit positions and real controls as the Nori / LCD /
Dusk references. Chassis, wordmark, hanko, panel trims and the waveform
go loud: electric hot-pink, blazing Miami cyan, sunset-coral and UV-violet,
plus a retro perspective grid, CRT scanlines and neon glow. Every
interactive control stays strictly neutral gray so the chrome can be
reused on other schemes. Re-run to regenerate.
"""
from __future__ import annotations

import math
import os
from xml.sax.saxutils import escape

W, H = 1060, 600
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
# Set BEATSUSHI_STATIC_PLATE=1 to emit a chassis-only plate (no controls / dynamic text).
STATIC_PLATE = os.environ.get("BEATSUSHI_STATIC_PLATE", "") == "1"
SVG_PATH = os.path.join(OUT_DIR, "beatsushi_vice_preview.svg")
if STATIC_PLATE and os.environ.get("BEATSUSHI_STATIC_OUT"):
    SVG_PATH = os.environ["BEATSUSHI_STATIC_OUT"]


# Vice: midnight navy chassis, electric hot-pink / Miami cyan / sunset-coral.
# Interactive chrome (buttons, knobs, steppers, faders, slots, icons)
# stays strictly achromatic so it can be reused on other schemes.
P = dict(
    bg="#0A0718",          # midnight navy-violet (fallback; fill uses viceBg)
    plate="#12102A",
    bezel="#0C0C0E",       # achromatic — used by stepper/fader wells
    oled="#03040C",
    ink="#F4F6FF",         # icy off-white (non-interactive labels)
    ink2="#A8B4D4",
    ink3="#7A8298",
    dark="#1A1A1A",        # text on light-gray keys
    on_ink="#F2F2F2",      # text on charcoal/on keys
    wave="#3CFFF8",        # electric Miami cyan waveform
    sel="#FF2D9A",         # hot-magenta selected slice
    pink="#FF3EB5",
    pink2="#FF6EC8",
    cyan="#00F0E8",
    cyan2="#5CFFFF",
    magenta="#FF2D9A",
    coral="#FF6B4A",       # sunset coral
    violet="#9B4DFF",      # UV-violet
    control="#E4E4E4",     # light gray key face
    control_dk="#3A3A3A",
    silver="#D0D0D0",      # knob ticks / pointers / stepper carets
    chrome="#E8E8E8",      # lock / shirt strokes (must stay achromatic)
    accent="#FF3EB5",
    shadow="#000000",
    trig="#00FFC8",        # neon-turquoise MIDI flash
    rev="#FF5AD6",
    err="#FF2D9A",
    ok="#00F0E8",          # status lamps (non-interactive)
    lcd="#121212",
    read="#E0E0E0",        # stepper digits (neutral)
    edge="#2A1848",
    highlight="#3A3A42",
    plate_pink="#FF3EB5",  # loud neon bento-trim
    plate_cyan="#00E8F0",
)

SANS = "Inter, 'IBM Plex Sans', Arial, Helvetica, sans-serif"
SANS_TIGHT = "'Inter Tight', Inter, 'IBM Plex Sans', Arial, sans-serif"
MONO = "'IBM Plex Mono', 'Courier New', Courier, monospace"

out: list[str] = []
depth = [0]


def w(s: str) -> None:
    out.append("  " * depth[0] + s)


def q(v) -> str:
    return escape(str(v), {"\"": "&quot;"})


def attrs(d: dict) -> str:
    parts = []
    for k, v in d.items():
        if v is None:
            continue
        k = k.rstrip("_").replace("_", "-")
        parts.append(f'{k}="{q(v)}"')
    return " ".join(parts)


def g_open(id_, label=None, **a) -> None:
    d = {"id": id_}
    if label:
        d["inkscape:label"] = label
    d.update(a)
    w("<g " + " ".join(f'{k}="{q(v)}"' for k, v in d.items()) + ">")
    depth[0] += 1


def g_close() -> None:
    depth[0] -= 1
    w("</g>")


def el(tag, id_=None, text=None, **a) -> None:
    if id_ is not None:
        a = {"id": id_, **a}
    if text is None:
        w(f"<{tag} {attrs(a)}/>")
    else:
        w(f"<{tag} {attrs(a)}>{escape(text)}</{tag}>")


def f(v) -> str:
    if isinstance(v, float):
        s = f"{v:.2f}".rstrip("0").rstrip(".")
        return s if s else "0"
    return str(v)


def rect(id_, x, y, w_, h, fill, stroke=None, rx=None, sw=None, **k) -> None:
    el("rect", id_, x=f(x), y=f(y), width=f(w_), height=f(h),
       rx=f(rx) if rx is not None else None, fill=fill, stroke=stroke,
       stroke_width=sw, **k)


def circle(id_, cx, cy, r, fill, stroke=None, sw=None, **k) -> None:
    el("circle", id_, cx=f(cx), cy=f(cy), r=f(r), fill=fill,
       stroke=stroke, stroke_width=sw, **k)


def line(id_, x1, y1, x2, y2, stroke, sw=1, **k) -> None:
    el("line", id_, x1=f(x1), y1=f(y1), x2=f(x2), y2=f(y2),
       stroke=stroke, stroke_width=sw, **k)


def path(id_, d, fill="none", stroke=None, sw=None, **k) -> None:
    el("path", id_, d=d, fill=fill, stroke=stroke, stroke_width=sw, **k)


def text(id_, x, y, s, size=11, fill=None, anchor="start", bold=False,
         mono=False, weight=None, baseline="alphabetic", ls=None,
         family=None, **k) -> None:
    if fill is None:
        fill = P["ink"]
    if weight is None:
        weight = "600" if bold else "500"
    el("text", id_, s, x=f(x), y=f(y),
       font_family=family or (MONO if mono else SANS),
       font_size=size, font_weight=weight, fill=fill, text_anchor=anchor,
       dominant_baseline=baseline, letter_spacing=ls, **k)


def text_top(id_, x, y_top, s, size=11, fill=None, anchor="start",
             bold=False, mono=False, **k) -> None:
    y = y_top + size * 0.78
    text(id_, x, y, s, size=size, fill=fill, anchor=anchor,
         bold=bold, mono=mono, **k)


def text_mid(id_, x, y, s, size=11, fill=None, anchor="middle",
             bold=False, mono=False, **k) -> None:
    text(id_, x, y, s, size=size, fill=fill, anchor=anchor, bold=bold,
         mono=mono, baseline="middle", **k)


# ---------------------------------------------------------------------------
# Hardware chrome
# ---------------------------------------------------------------------------

def chamfer_btn(id_, x, y, w_, h, fill="url(#btnFace)", rx=3) -> None:
    """Raised chamfered hardware key: dark underside, gradient face, top edge."""
    rect(f"{id_}_under", x, y + 1.2, w_, h, "#0A0908", rx=rx, fill_opacity=0.85)
    rect(id_, x, y, w_, h, fill, rx=rx, stroke="#000000", sw=0.4, stroke_opacity=0.35)
    # Top highlight and bottom shade — short inset lines, not a second box.
    inset = max(2.2, rx * 0.7)
    line(f"{id_}_hi", x + inset, y + 1.1, x + w_ - inset, y + 1.1,
         "#FFFFFF", sw=0.7, stroke_opacity=0.28, stroke_linecap="round")
    line(f"{id_}_lo", x + inset, y + h - 1.15, x + w_ - inset, y + h - 1.15,
         "#000000", sw=0.7, stroke_opacity=0.22, stroke_linecap="round")


def btn(id_, x, y, w_, h, label, lit=False, disabled=False, size=10,
        rec=False) -> None:
    if disabled:
        fill, ink = "#2A2A2A", "#8A8A8A"
    elif rec:
        # Idle REC is a normal gray key — no coloured transport affordance.
        fill, ink = "url(#btnFace)", P["dark"]
    elif lit:
        fill, ink = "url(#btnOn)", P["on_ink"]
    else:
        fill, ink = "url(#btnFace)", P["dark"]
    chamfer_btn(id_, x, y, w_, h, fill=fill, rx=min(3.2, h / 3))
    text_mid(f"{id_}_label", x + w_ / 2, y + h / 2 + 0.2, label,
             size=size, fill=ink, bold=True)


def pill_toggle(id_, x, y, w_, h, label, on=False, lamp=True, size=10) -> None:
    fill = "url(#btnOn)" if on else "url(#btnFace)"
    ink = P["on_ink"] if on else P["dark"]
    chamfer_btn(id_, x, y, w_, h, fill=fill, rx=min(3.5, h / 2.4))
    if lamp:
        # On = bright silver LED; off = dim mid-gray. No colour tints.
        lamp_col = "#F0F0F0" if on else "#6A6A6A"
        circle(f"{id_}_lamp", x + 10, y + h / 2, 2.7, lamp_col)
        text_mid(f"{id_}_label", x + w_ / 2 + 5, y + h / 2 + 0.2, label,
                 size=size, fill=ink, bold=True)
    else:
        text_mid(f"{id_}_label", x + w_ / 2, y + h / 2 + 0.2, label,
                 size=size, fill=ink, bold=True)


def segmented(id_, x, y, w_, h, left, right, right_on=False, size=10) -> None:
    mid = x + w_ / 2
    chamfer_btn(f"{id_}_body", x, y, w_, h, fill="url(#btnFace)", rx=min(3.5, h / 2.4))
    if right_on:
        rect(f"{id_}_on", mid, y + 1, w_ / 2 - 1, h - 2, "url(#btnOn)",
             rx=min(3, h / 2.6))
    else:
        rect(f"{id_}_on", x + 1, y + 1, w_ / 2 - 1, h - 2, "url(#btnOn)",
             rx=min(3, h / 2.6))
    text_mid(f"{id_}_l", x + w_ * 0.25, y + h / 2 + 0.2, left,
             size=size, fill=P["on_ink"] if not right_on else P["dark"], bold=True)
    text_mid(f"{id_}_r", x + w_ * 0.75, y + h / 2 + 0.2, right,
             size=size, fill=P["on_ink"] if right_on else P["dark"], bold=True)


def stepper(id_, x, y, w_, h, value, size=11) -> None:
    """Recessed OLED readout with chamfered caret flanks."""
    # Outer bezel
    rect(f"{id_}_bez", x, y, w_, h, P["bezel"], rx=3, stroke="#3A3A3A", sw=0.8)
    # Inner well
    rect(f"{id_}_well", x + 1, y + 1, w_ - 2, h - 2, P["lcd"], rx=2.2)
    # Neutral silver chevrons in the well — reusable gray chrome.
    cy = y + h / 2
    path(f"{id_}_left",
         f"M {f(x+9)} {f(cy)} L {f(x+16)} {f(y+6.2)} L {f(x+16)} {f(y+h-6.2)} Z",
         fill=P["silver"])
    path(f"{id_}_right",
         f"M {f(x+w_-9)} {f(cy)} L {f(x+w_-16)} {f(y+6.2)} L {f(x+w_-16)} {f(y+h-6.2)} Z",
         fill=P["silver"])
    text_mid(f"{id_}_val", x + w_ / 2, cy + 0.3, value, size=size,
             fill=P["read"], mono=True, bold=True)


def knob(id_, cx, cy, fraction, label, readout, label_x=None, label_y=None,
         read_x=None, read_y=None) -> None:
    fraction = max(0.0, min(1.0, fraction))
    # Drop shadow
    circle(f"{id_}_sh", cx + 1.6, cy + 2.4, 18, P["shadow"], fill_opacity=0.55)
    # Tick ring — silver when at/under the value, dark gray otherwise.
    for i in range(17):
        a = 2.35 + i / 16 * 4.72
        on = i / 16 <= fraction + 1e-6
        x1, y1 = cx + math.cos(a) * 21.2, cy + math.sin(a) * 21.2
        x2, y2 = cx + math.cos(a) * 24.4, cy + math.sin(a) * 24.4
        line(f"{id_}_t{i}", x1, y1, x2, y2,
             P["silver"] if on else P["control_dk"], sw=1.5,
             stroke_linecap="round", stroke_opacity=1 if on else 0.85)
    # Collar
    circle(f"{id_}_collar", cx, cy, 17.6, "#2A2A2A", stroke="#0A0A0A", sw=0.8)
    circle(f"{id_}_cap", cx, cy, 15.4, "url(#knobCap)", stroke="#4A4A4A", sw=0.5)
    # Specular
    circle(f"{id_}_spec", cx - 4.2, cy - 5.0, 3.2, "#FFFFFF", fill_opacity=0.10)
    a = 2.35 + fraction * 4.72
    line(f"{id_}_ptr", cx, cy, cx + math.cos(a) * 12.2, cy + math.sin(a) * 12.2,
         P["silver"], sw=2.15, stroke_linecap="round")
    circle(f"{id_}_hub", cx, cy, 2.0, P["silver"])
    if label is not None:
        lx = label_x if label_x is not None else cx
        ly = label_y if label_y is not None else cy - 38
        text(f"{id_}_lab", lx, ly + 10 * 0.78, label, size=10,
             fill=P["ink2"], anchor="middle", bold=True)
    if readout is not None:
        rx = read_x if read_x is not None else cx
        ry = read_y if read_y is not None else cy + 30
        text(f"{id_}_val", rx, ry + 10 * 0.78, readout, size=10,
             fill=P["ink"], anchor="middle", mono=True, bold=True)


def fader(id_, x, y, w_, value, on=True, label="FADE IN", value_text="",
          value_x=None, value_y=None, off_label=None) -> None:
    h = 18
    chamfer_btn(f"{id_}_btn", x, y, 76, h,
                fill="url(#btnOn)" if on else "url(#btnFace)", rx=3)
    circle(f"{id_}_lamp", x + 11, y + h / 2, 2.7,
           "#F0F0F0" if on else "#6A6A6A")
    text_mid(f"{id_}_lab", x + 44, y + h / 2 + 0.2,
             label if on else (off_label or label),
             size=9, fill=P["on_ink"] if on else P["dark"], bold=True)
    if on:
        track_x, track_y, track_w = 120, y + 9, 180
        rect(f"{id_}_groove", track_x, track_y - 1, track_w, 6, P["bezel"], rx=1.5)
        rect(f"{id_}_track", track_x + 1, track_y, track_w - 2, 4, "#1A1A1A", rx=1)
        frac = max(0.0, min(1.0, value))
        if frac > 0:
            rect(f"{id_}_fill", track_x + 1, track_y, max(1, frac * (track_w - 2)), 4,
                 P["silver"], rx=1)
        px = track_x + frac * track_w
        rect(f"{id_}_th_sh", px - 4, y + 0.5, 8, 17, P["shadow"], rx=2, fill_opacity=0.5)
        rect(f"{id_}_th", px - 4, y - 2, 8, 17, "url(#btnFace)",
             stroke=P["dark"], sw=0.6, rx=2, stroke_opacity=0.55)
        if value_text:
            vx = value_x if value_x is not None else 319
            vy = value_y if value_y is not None else y + 10
            text_mid(f"{id_}_val", vx + 18, vy, value_text, size=10,
                     fill=P["ink"], mono=True, bold=True, anchor="start")


def lock_icon(id_, x, y, locked=False, size=24) -> None:
    s = size / 24
    body_fill = P["silver"] if locked else P["control"]
    ink = P["dark"]
    g_open(id_)
    path(f"{id_}_shackle",
         f"M {f(x+7*s)} {f(y+11*s)} "
         f"C {f(x+7*s)} {f(y+4.5*s)} {f(x+17*s)} {f(y+4.5*s)} {f(x+17*s)} {f(y+11*s)}",
         fill="none", stroke=P["chrome"], sw=2.2, stroke_linecap="round")
    rect(f"{id_}_body_sh", x + 5 * s + 1, y + 10 * s + 1.4, 14 * s, 11 * s,
         P["shadow"], rx=2.4 * s, fill_opacity=0.5)
    rect(f"{id_}_body", x + 5 * s, y + 10 * s, 14 * s, 11 * s, body_fill,
         stroke=P["dark"] if not locked else P["dark"], sw=1.15, rx=2.4 * s)
    circle(f"{id_}_key", x + 12 * s, y + 14.5 * s, 1.6 * s, ink)
    line(f"{id_}_stem", x + 12 * s, y + 14.5 * s, x + 12 * s, y + 18 * s,
         ink, sw=1.25, stroke_linecap="round")
    g_close()


def shirt_icon(id_, x, y, w_=36, h_=32) -> None:
    """Theme control — same hit box, restyled for the nori chassis."""
    ox, oy = x + 8, y + 5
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
    g_open(id_)
    path(f"{id_}_sh", body, fill=P["shadow"], fill_opacity=0.55,
         transform="translate(1.5 1.7)")
    path(f"{id_}_body", body, fill=P["control"], stroke=P["chrome"], sw=1.35,
         stroke_linejoin="round", stroke_linecap="round")
    g_close()


def piano_logo(id_, x, y) -> None:
    """Five rice-paper keys, three nori sharps — same geometry as the JSFX."""
    g_open(id_)
    for i in range(5):
        rect(f"{id_}_sh{i}", 34 + 7 * i, 20, 6, 22, P["shadow"], fill_opacity=0.45)
        rect(f"{id_}_w{i}", 32 + 7 * i, 18, 6, 22, P["control"],
             stroke="#0A0A0A", sw=0.4)
        line(f"{id_}_hi{i}", 33 + 7 * i, 18.7, 36.5 + 7 * i, 18.7,
             "#FFFFFF", sw=0.5, stroke_opacity=0.35)
    rect(f"{id_}_b0", 36, 18, 4, 12, "#1A1A1A")
    rect(f"{id_}_b1", 43, 18, 4, 12, "#1A1A1A")
    rect(f"{id_}_b2", 57, 18, 4, 12, "#1A1A1A")
    g_close()


def hanko(id_, x, y, size=26) -> None:
    """Neon seal: a maki cross-section inside a slightly stamped square.

    Decorative wordmark badge only — not a control, sits in the header gap
    between the stacked name and BROWSE WAV.
    """
    g_open(id_, transform=f"rotate(-4 {x + size/2} {y + size/2})",
           filter="url(#glowPink)")
    # Outer seal
    rect(f"{id_}_outer", x, y, size, size, "none",
         stroke=P["magenta"], sw=1.7, rx=1.2)
    rect(f"{id_}_inner", x + 2.2, y + 2.2, size - 4.4, size - 4.4, "none",
         stroke=P["magenta"], sw=0.7, rx=0.6, stroke_opacity=0.85)
    # Maki: ring, rice, hot-pink wedge, neon cyan dot
    cx, cy, r = x + size / 2, y + size / 2 + 0.3, size * 0.26
    circle(f"{id_}_nori", cx, cy, r + 2.15, "none", stroke=P["magenta"], sw=1.55)
    circle(f"{id_}_rice", cx, cy, r, "none", stroke=P["magenta"], sw=0.7,
           stroke_opacity=0.7)
    # Salmon wedge
    path(f"{id_}_sake",
         f"M {f(cx)} {f(cy)} "
         f"L {f(cx + r*0.15)} {f(cy - r*0.92)} "
         f"A {f(r)} {f(r)} 0 0 1 {f(cx + r*0.85)} {f(cy + r*0.35)} Z",
         fill=P["pink"], fill_opacity=0.95)
    # Wasabi dot
    circle(f"{id_}_wasa", cx - r * 0.42, cy + r * 0.28, 1.15, P["cyan"])
    g_close()


# ---------------------------------------------------------------------------
# Synthetic 8-slice breakbeat (same demo material as the LCD Classic frame)
# ---------------------------------------------------------------------------

def slice_envelope(local: float, kind: str) -> float:
    t = max(0.0, min(1.0, local))
    if kind == "kick":
        return min(1.0, math.exp(-t * 7.5) * 0.95 + math.exp(-t * 28) * 0.55)
    if kind == "snare":
        body = math.exp(-t * 9) * 0.72
        noise = math.exp(-t * 14) * 0.45 * (0.55 + 0.45 * math.sin(t * 80))
        return min(1.0, body + noise + (0.15 if t < 0.04 else 0))
    if kind == "hat":
        return min(1.0, math.exp(-t * 22) * 0.42 + 0.06 * (0.5 + 0.5 * math.sin(t * 140)))
    if kind == "kickhat":
        return min(1.0, max(slice_envelope(t, "kick") * 0.85,
                            slice_envelope(t, "hat") + 0.08))
    if kind == "roll":
        sub = (t * 4) % 1.0
        return min(1.0, math.exp(-sub * 14) * (0.55 - 0.08 * math.floor(t * 4)))
    return 0.08


KINDS = ["kick", "hat", "snare", "hat", "kickhat", "hat", "snare", "roll"]
N_SLICES = 8
BOUNDS = [i / N_SLICES for i in range(N_SLICES + 1)]
SELECTED = 2
REVERSED = {3}
GATED = {5}
FLASHED = {5}
NOTES = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"]


def amp_at(u: float) -> float:
    grain = 0.04 * abs(math.sin(u * 197.3) * math.sin(u * 51.7 + 1.3))
    j = min(N_SLICES - 1, int(u * N_SLICES))
    local = (u - BOUNDS[j]) * N_SLICES
    if j in REVERSED:
        local = 1.0 - local
    env = slice_envelope(local, KINDS[j])
    return min(1.0, env + grain + 0.015)


def wave_half_height(amp: float) -> float:
    return max(1.2, 104.0 * math.sqrt(max(0.0, amp)))


def waveform_points(n=960):
    xs, amps = [], []
    for i in range(n):
        u = (i + 0.5) / n
        xs.append(50 + i)
        amps.append(amp_at(u))
    return xs, amps


def silhouette_path(xs, amps, ox=0, oy=0) -> str:
    top, bot = [], []
    for x, a in zip(xs, amps):
        hgt = wave_half_height(a)
        top.append(f"{f(x+ox)} {f(224 - hgt + oy)}")
        bot.append(f"{f(x+ox)} {f(224 + hgt + oy)}")
    return "M " + " L ".join(top) + " L " + " L ".join(reversed(bot)) + " Z"


def bento_plate(id_, x, y, w_, h, stroke=None) -> None:
    """Raised tray with a neon halo — grouping, not a new panel chrome."""
    col = stroke or P["edge"]
    rect(f"{id_}_sh", x + 1, y + 2, w_, h, P["shadow"], rx=6, fill_opacity=0.4)
    rect(f"{id_}_glow", x - 1.2, y - 1.2, w_ + 2.4, h + 2.4, "none",
         stroke=col, sw=3.2, rx=7, stroke_opacity=0.32)
    rect(id_, x, y, w_, h, P["plate"], rx=6, stroke=col, sw=1.45)


# ---------------------------------------------------------------------------
# Layout — hit positions identical to BeatSushi.jsfx
# ---------------------------------------------------------------------------

def defs() -> None:
    w("<defs>")
    depth[0] += 1
    # Interactive chrome — strictly achromatic, identical to Dusk.
    w('<linearGradient id="btnFace" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#EEEEEE"/>')
    w('  <stop offset="100%" stop-color="#C4C4C4"/>')
    w("</linearGradient>")
    w('<linearGradient id="btnOn" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#4A4A4A"/>')
    w('  <stop offset="100%" stop-color="#2A2A2A"/>')
    w("</linearGradient>")
    w('<radialGradient id="knobCap" cx="38%" cy="32%" r="70%">')
    w('  <stop offset="0%" stop-color="#3A3A3A"/>')
    w('  <stop offset="100%" stop-color="#141414"/>')
    w("</radialGradient>")
    # Decorative chassis / display only from here.
    w('<linearGradient id="oledBezel" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#1A1028"/>')
    w('  <stop offset="55%" stop-color="#0C0A16"/>')
    w('  <stop offset="100%" stop-color="#07060E"/>')
    w("</linearGradient>")
    w('<linearGradient id="viceBg" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#2A0A3A"/>')
    w('  <stop offset="16%" stop-color="#120824"/>')
    w('  <stop offset="48%" stop-color="#0A0718"/>')
    w('  <stop offset="100%" stop-color="#080614"/>')
    w("</linearGradient>")
    w('<linearGradient id="horizonWash" x1="0" y1="0" x2="0" y2="1">')
    w('  <stop offset="0%" stop-color="#9B4DFF" stop-opacity="0"/>')
    w('  <stop offset="40%" stop-color="#FF2D9A" stop-opacity="0.28"/>')
    w('  <stop offset="52%" stop-color="#FF6B4A" stop-opacity="0.34"/>')
    w('  <stop offset="64%" stop-color="#00F0E8" stop-opacity="0.18"/>')
    w('  <stop offset="100%" stop-color="#00F0E8" stop-opacity="0"/>')
    w("</linearGradient>")
    w('<clipPath id="oledClip">')
    w('  <rect x="50" y="104" width="960" height="240" rx="2"/>')
    w("</clipPath>")
    w(f'<clipPath id="gridClip"><rect x="0" y="388" width="{W}" height="{H - 388}"/></clipPath>')
    w('<pattern id="scanlines" x="0" y="0" width="4" height="3" patternUnits="userSpaceOnUse">')
    w('  <rect width="4" height="1.15" fill="#00F0E8" opacity="0.08"/>')
    w("</pattern>")
    w('<filter id="waveGlow" x="-4%" y="-14%" width="108%" height="128%">')
    w('  <feGaussianBlur stdDeviation="1.8" result="blur"/>')
    w('  <feMerge><feMergeNode in="blur"/><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>')
    w("</filter>")
    w('<filter id="glowCyan" x="-30%" y="-50%" width="160%" height="200%">')
    w('  <feGaussianBlur stdDeviation="1.7" result="blur"/>')
    w('  <feMerge><feMergeNode in="blur"/><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>')
    w("</filter>")
    w('<filter id="glowPink" x="-30%" y="-50%" width="160%" height="200%">')
    w('  <feGaussianBlur stdDeviation="1.7" result="blur"/>')
    w('  <feMerge><feMergeNode in="blur"/><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>')
    w("</filter>")
    w('<filter id="ledGlow" x="-80%" y="-80%" width="260%" height="260%">')
    w('  <feGaussianBlur stdDeviation="1.6" result="blur"/>')
    w('  <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>')
    w("</filter>")
    depth[0] -= 1
    w("</defs>")


def vice_grid() -> None:
    """Retro perspective grid + sunset wash. Decorative only, behind the plates."""
    g_open("vice_grid", "Sunset grid")
    vx, hy = 530.0, 388.0
    el("rect", "horizon_wash", x=0, y=f(hy - 22), width=W, height=52,
       fill="url(#horizonWash)")
    line("horizon", 0, hy, W, hy, P["coral"], sw=1.2, stroke_opacity=0.75)
    line("horizon_cyan", 0, hy + 1.5, W, hy + 1.5, P["cyan"], sw=0.85,
         stroke_opacity=0.6)
    ground = H - hy
    for i in range(1, 16):
        t = (i / 16) ** 1.55
        y = hy + ground * t
        # Keep the status line (y≈576–591) free of a grid bar sitting under the type.
        if y >= 572:
            continue
        op = 0.24 * (1 - t * 0.5)
        col = P["cyan"] if i % 2 == 0 else P["magenta"]
        line(f"grid_h_{i}", 0, y, W, y, col, sw=0.7, stroke_opacity=f(op))
    g_open("grid_vert", clip_path="url(#gridClip)")
    for i in range(-18, 19):
        x_bot = vx + i * 56
        col = P["cyan"] if i % 2 == 0 else P["magenta"]
        op = 0.20 if abs(i) < 14 else 0.11
        line(f"grid_v_{i}", vx, hy, x_bot, H, col, sw=0.7, stroke_opacity=op)
    g_close()
    g_close()


def build() -> str:
    out.clear()
    depth[0] = 0
    w('<?xml version="1.0" encoding="UTF-8"?>')
    w('<svg xmlns="http://www.w3.org/2000/svg"')
    w('     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')
    w(f'     width="{W}" height="{H}" viewBox="0 0 {W} {H}"')
    w('     font-synthesis="none">')
    depth[0] = 1
    w("<title>BeatSushi — Creative Sampler v4.6.1 (Vice)</title>")
    w("<!-- Design reference at the plugin's native 1060×600 @gfx space.")
    w("     Hit positions and control set match BeatSushi v4.6.1 exactly.")
    w("     Alternate “Vice” skin: garish 1980s Miami Vice, gray controls, OLED wave. -->")
    defs()

    # Chassis
    rect("bg", 0, 0, W, H, "url(#viceBg)")
    vice_grid()
    # Chrome-trimmed neon sunset pinstripe. Not a control.
    rect("top_inlay_cyan", 0, 0, W, 1.6, P["cyan"])
    rect("top_inlay_mag", 0, 1.6, W, 1.6, P["magenta"])
    rect("top_inlay_coral", 0, 3.2, W, 1.6, P["coral"])
    rect("top_inlay_chrome", 0, 4.8, W, 0.7, "#D8D8D8")
    # Matching kick at the floor.
    rect("bot_inlay_chrome", 0, 594.5, W, 0.7, "#D8D8D8")
    rect("bot_inlay_coral", 0, 595.2, W, 1.4, P["coral"])
    rect("bot_inlay_mag", 0, 596.6, W, 1.6, P["magenta"])
    rect("bot_inlay_cyan", 0, 598.2, W, 1.8, P["cyan"])
    # Neon double frame — magenta outer, cyan inner.
    el("rect", "chassis_frame_mag", x=2, y=6, width=1056, height=583, rx=6,
       fill="none", stroke=P["magenta"], stroke_width=1.4, stroke_opacity=0.85)
    el("rect", "chassis_frame", x=4, y=8, width=1052, height=579, rx=5,
       fill="none", stroke=P["cyan"], stroke_width=1.05, stroke_opacity=0.9)

    # ---- Header ----------------------------------------------------------
    g_open("header", "Header")
    piano_logo("logo_keys", 32, 18)
    # Split wordmark: BEAT in electric cyan, SUSHI in hot pink, neon halo.
    text_top("title_beat", 76, 16, "BEAT", size=18, fill=P["cyan2"], bold=True,
             family=SANS_TIGHT, ls="0.6", filter="url(#glowCyan)")
    # “BEAT” in Inter Tight 18px/600 is ~50 px; SUSHI starts just after.
    # BEAT ink ends ~129.5 px; start SUSHI flush so it reads as one word.
    text_top("title_sushi", 123, 16, "SUSHI", size=18, fill=P["pink2"], bold=True,
             family=SANS_TIGHT, ls="0.6", filter="url(#glowPink)")
    text_top("subtitle", 76, 37, "CREATIVE SAMPLER", size=10, fill=P["ink2"],
             bold=True, ls="0.6")
    # The version string is NOT baked into the chassis plate: BeatSushi.jsfx
    # draws it live (single VERSION constant, mono 10px at x=202,y=37, palette
    # role 4). It is only drawn into the design-time preview SVG.
    if not STATIC_PLATE:
        text_top("version", 202, 37, "v4.6.1", size=10, fill=P["cyan"],
                 mono=True, bold=True)

    hanko("hanko", 250, 16, 28)

    if not STATIC_PLATE:
        btn("btn_browse", 368, 20, 100, 24, "BROWSE WAV", size=9)
        btn("btn_export", 476, 20, 84, 24, "EXPORT…", size=9)
        btn("btn_undo", 576, 20, 56, 24, "UNDO", size=9)
        btn("btn_redo", 640, 20, 56, 24, "REDO", size=9)

        text_top("file_info", 730, 27,
                 "amen_break.wav  |  STEREO  |  44.1 kHz  |  2.74 s",
                 size=10, fill=P["ink2"], mono=True, bold=True)
    g_close()

    # ---- Waveform tool row ----------------------------------------------
    if not STATIC_PLATE:
        g_open("tool_row", "Waveform tools")
        stepper("incr", 50, 56, 142, 22, "8")
        btn("btn_reset", 200, 56, 88, 22, "RESET EVEN", size=9)
        pill_toggle("snap", 296, 56, 88, 22, "SNAP 0-X", on=True, size=9)

        text_top("div_lab", 412, 62, "DIVIDER 03", size=10, fill=P["ink2"], bold=True)
        text_top("div_time", 489, 62, "00:01.027", size=10, fill=P["ink"],
                 mono=True, bold=True)

        lock_icon("lock", 640, 55, locked=False, size=24)

        saved = {0, 2}
        for i in range(5):
            sx = 683 + 32 * i
            if i in saved:
                rect(f"state{i+1}_sh", sx + 1, 57.4, 24, 22, P["shadow"],
                     rx=3, fill_opacity=0.45)
                rect(f"state{i+1}", sx, 56, 24, 22, "#F0F0F0", rx=3,
                     stroke="#0A0A0A", sw=0.6)
                text_mid(f"state{i+1}_n", sx + 12, 67, str(i + 1), size=10,
                         fill=P["dark"], mono=True, bold=True)
            else:
                rect(f"state{i+1}", sx, 56, 24, 22, P["lcd"], rx=3,
                     stroke="#3A3A3A", sw=0.9)
                text_mid(f"state{i+1}_n", sx + 12, 67, str(i + 1), size=10,
                         fill="#8A8A8A", mono=True, bold=True)

        text_top("zoom", 882, 62, "ZOOM 1.0×", size=10, fill=P["ink2"], bold=True)
        btn("btn_fit", 948, 56, 62, 22, "FIT ALL", size=9)
        g_close()

    # ---- INPUT capture toolbar ------------------------------------------
    g_open("input_row", "Input capture")
    text_top("input_lab", 657, 88, "INPUT", size=9, fill=P["ink2"],
             mono=True, bold=True)
    if not STATIC_PLATE:
        btn("in_mode", 698, 83, 94, 19, "MANUAL", size=9)
        btn("in_thr", 797, 83, 92, 19, "THR −24dB", size=9)
        btn("in_rec", 896, 83, 59, 19, "REC", rec=True, size=9)
        btn("in_x", 961, 83, 49, 19, "X", size=9)
    g_close()

    # ---- Waveform OLED --------------------------------------------------
    g_open("waveform", "Waveform")
    text_top("pit_p12", 25, 103, "+12", size=9, fill=P["ink3"], mono=True, bold=True)
    text_top("pit_0", 34, 219, "0", size=9, fill=P["ink3"], mono=True, bold=True)
    text_top("pit_n12", 25, 336, "−12", size=9, fill=P["ink3"], mono=True, bold=True)

    # Recessed bezel around the 50,104,960×240 hit area.
    # Top lip stays at y=103 so it does not run under the INPUT row (y=83–102).
    rect("oled_bezel", 46, 103, 968, 247, "url(#oledBezel)", rx=4,
         stroke=P["cyan"], sw=1.2)
    rect("oled_bezel_outer", 44.8, 103, 970.4, 247, "none", rx=5,
         stroke=P["magenta"], sw=0.9, stroke_opacity=0.55)
    rect("oled_well", 50, 104, 960, 240, P["oled"], rx=2)
    # Inner highlight / shade so the well reads as inset glass.
    line("oled_hi", 52, 105.2, 1008, 105.2, "#FFFFFF", sw=0.7, stroke_opacity=0.07)
    line("oled_lo", 52, 342.6, 1008, 342.6, "#000000", sw=1, stroke_opacity=0.45)
    # Precision ticks along the BOTTOM bezel (under the glass, above merge buttons).
    for i in range(9):
        tx = 50 + i * 120
        line(f"bezel_tick_{i}", tx, 345.4, tx, 349.2, P["cyan"], sw=0.85,
             stroke_opacity=0.8)

    g_open("wave_clipped", clip_path="url(#oledClip)")
    # CRT scanlines + a quiet centre line belong on the static plate.
    rect("scanlines", 50, 104, 960, 240, "url(#scanlines)")
    line("zone_hi_plate", 50, 211, 1010, 211, P["ink"], sw=1, stroke_opacity=0.08)
    line("zone_lo_plate", 50, 237, 1010, 237, P["ink"], sw=1, stroke_opacity=0.08)
    g_open("zero_line")
    for i in range(140):
        line(f"z_{i}", 50 + i * 7, 224, 53 + i * 7, 224, P["ink"],
             sw=1, stroke_opacity=0.16)
    g_close()

    if not STATIC_PLATE:
        xs, amps = waveform_points(960)
        path("wf_sh", silhouette_path(xs, amps, ox=0, oy=3),
             fill="#000000", fill_opacity=0.55)

        for j in FLASHED:
            x0 = 50 + BOUNDS[j] * 960
            x1 = 50 + BOUNDS[j + 1] * 960
            rect(f"flash_{j+1}", x0, 104, x1 - x0, 240, P["trig"], fill_opacity=0.22)

        for j in range(N_SLICES):
            i0 = int(BOUNDS[j] * 960)
            i1 = int(BOUNDS[j + 1] * 960)
            col = P["sel"] if j == SELECTED else P["wave"]
            extra = {}
            if j == SELECTED:
                extra["filter"] = "url(#waveGlow)"
            path(f"wf_slice_{j+1:02d}",
                 silhouette_path(xs[i0:i1], amps[i0:i1]),
                 fill=col, **extra)

        play_t = BOUNDS[5] + 0.40 * (BOUNDS[6] - BOUNDS[5])
        play_x = 50 + play_t * 960
        line("playhead_cyan", play_x, 113, play_x, 339, P["cyan"], sw=3.2,
             stroke_opacity=0.45)
        line("playhead", play_x, 113, play_x, 339, P["sel"], sw=1.55, stroke_opacity=0.95)
    g_close()  # clip

    if not STATIC_PLATE:
        # Dividers — sit on the glass, merge buttons live on the chassis below.
        for j in range(1, N_SLICES):
            dx = 50 + BOUNDS[j] * 960
            line(f"div_{j}", dx, 104, dx, 344, P["ink"], sw=1, stroke_opacity=0.28)
            if j == 3:
                line(f"div_{j}_hot", dx, 104, dx, 344, P["cyan"], sw=1.15,
                     stroke_opacity=0.85)
            circle(f"merge_sh_{j}", dx + 1.4, 353.6, 6.1, P["shadow"], fill_opacity=0.45)
            circle(f"merge_{j}", dx, 352, 6, P["control"], stroke=P["dark"], sw=0.8)
            line(f"merge_minus_{j}", dx - 3, 352, dx + 3, 352, P["dark"], sw=1.25,
                 stroke_linecap="round")

        for j in REVERSED:
            left = 50 + BOUNDS[j] * 960
            rx = min(990, max(55, left + 13))
            path(f"rev_{j}",
                 f"M {f(rx+13)} {f(115)} L {f(rx+13)} {f(131)} L {f(rx-1)} {f(123)} Z",
                 fill=P["rev"], stroke=P["dark"], sw=0.5, stroke_opacity=0.5)
        for j in GATED:
            left = 50 + BOUNDS[j] * 960
            gx = min(989, max(52, left + 9))
            rect(f"gate_{j}", gx, 137, 16, 16, P["magenta"],
                 stroke=P["ink"], sw=0.7, rx=3, stroke_opacity=0.25)
            text_mid(f"gate_g_{j}", gx + 8, 145, "G", size=11, fill=P["ink"], bold=True)

        for j in range(N_SLICES):
            x0 = 50 + BOUNDS[j] * 960
            x1 = 50 + BOUNDS[j + 1] * 960
            cx = (x0 + x1) / 2
            col = P["sel"] if j == SELECTED else P["ink3"]
            text_top(f"sl_num_{j+1:02d}", cx - 24, 364, f"{j+1:02d}",
                     size=10, fill=col, mono=True, bold=True)
            text_top(f"sl_note_{j+1:02d}", cx + 2, 360, NOTES[j],
                     size=12, fill=col, bold=True)
    g_close()

    # ---- Lower groups: SLICE | IR | OUTPUT ------------------------------
    # Quiet bento trays — padding only, no extra controls.
    bento_plate("slice_plate", 22, 400, 386, 166, stroke=P["plate_pink"])
    bento_plate("ir_plate", 416, 400, 254, 166, stroke=P["plate_cyan"])
    bento_plate("out_plate", 678, 400, 360, 166, stroke=P["plate_pink"])

    g_open("slice_section", "Selected slice")
    rect("slice_tick", 32, 410, 4, 12, P["pink"])
    if not STATIC_PLATE:
        text_top("slice_title", 42, 409, "SLICE 03  —  E4", size=11, fill=P["pink2"],
                 bold=True)

    text_top("gain_lab", 44, 432, "GAIN", size=10, fill=P["ink2"], bold=True)
    text_top("pan_lab", 118, 432, "PAN", size=10, fill=P["ink2"], bold=True)
    text_top("pitch_lab", 188, 432, "PITCH", size=10, fill=P["ink2"], bold=True)
    if not STATIC_PLATE:
        pill_toggle("midi_follow", 200, 408, 104, 18, "MIDI FOLLOW", on=True, size=8)
        pill_toggle("edit_all", 312, 408, 80, 18, "EDIT ALL", on=False, size=8)
        knob("gain", 60, 470, 1.0 / 2, None, None)
        knob("pan", 132, 470, (0 + 1) / 2, None, None)
        knob("pitch", 204, 470, (0 + 12) / 24, None, None)
        text_top("gain_val", 43, 500, "100%", size=10, fill=P["ink"], mono=True, bold=True)
        text_top("pan_val", 124, 500, "C", size=10, fill=P["ink"], mono=True, bold=True)
        text_top("pitch_val", 190, 500, "+0 st", size=10, fill=P["ink"], mono=True, bold=True)
        pill_toggle("reverse", 256, 444, 136, 22, "REVERSE", on=False, size=10)
        segmented("playback", 256, 476, 136, 22, "1-SHOT", "GATE", right_on=False, size=9)
        stepper("stut", 256, 501, 136, 18, "STUT 1/16", size=10)
        fader("fadein", 32, 516, 180, 3.0 / 50, on=True, label="FADE IN",
              value_text="3.0 ms", value_x=319, value_y=526)
        fader("fadeout", 32, 542, 180, 3.0 / 50, on=True, label="FADE OUT",
              value_text="3.0 ms", value_x=319, value_y=550)
    g_close()

    g_open("ir_section", "IR convolution")
    rect("ir_tick", 424, 410, 4, 12, P["cyan"])
    text_top("ir_title", 434, 409, "IR", size=11, fill=P["cyan2"], bold=True)
    text_top("mix_lab", 440, 432, "MIX", size=10, fill=P["ink2"], bold=True)
    text_top("trim_lab", 510, 432, "TRIM", size=10, fill=P["ink2"], bold=True)
    if not STATIC_PLATE:
        segmented("ir_enable", 544, 408, 108, 18, "ON", "BYPASS", right_on=False, size=8)
        knob("mix", 452, 470, 100 / 100, None, None)
        knob("trim", 524, 470, (0 + 24) / 48, None, None)
        text_top("mix_val", 438, 500, "100%", size=10, fill=P["ink"], mono=True, bold=True)
        text_top("trim_val", 498, 500, "+0.0dB", size=10, fill=P["ink"], mono=True, bold=True)

    # Recessed IR slot — same 558,438,100×74 dashed file well.
    rect("ir_slot_fill", 558, 438, 100, 74, P["oled"], rx=6,
         stroke="#8A8A8A", sw=1.05, stroke_opacity=0.7)
    for i in range(10):
        line(f"ir_tick_t{i}", 563 + i * 9, 438, 568 + i * 9, 438,
             "#8A8A8A", sw=1.05, stroke_opacity=0.7)
        line(f"ir_tick_b{i}", 563 + i * 9, 512, 568 + i * 9, 512,
             "#8A8A8A", sw=1.05, stroke_opacity=0.7)

    if not STATIC_PLATE:
        ir_cy, ir_x0, ir_x1 = 470, 564, 652
        for px in range(ir_x0, ir_x1):
            u = (px - ir_x0) / max(1, ir_x1 - ir_x0)
            a = min(1.0, math.exp(-u * 5.2) * (0.35 + 0.65 * math.exp(-((u - 0.04) ** 2) * 400)))
            a *= 0.55 + 0.45 * abs(math.sin(u * 38 + 0.4))
            hgt = 23 * a
            if hgt >= 0.5:
                line(f"ir_th_{px}", px, ir_cy - hgt, px, ir_cy + hgt, P["wave"], sw=1)
        circle("ir_led", 568, 504, 3, P["ok"])
        text_top("ir_meta", 576, 499, "ST 160ms", size=9, fill=P["ink2"],
                 mono=True, bold=True)
        text_top("ir_name", 424, 525, "IR: pulse_lofi_s50.wav", size=9, fill=P["ink2"],
                 mono=True, bold=True)
        btn("ir_clear", 605, 518, 48, 16, "CLEAR", size=8)
    g_close()

    g_open("output_section", "Output")
    rect("out_tick", 692, 410, 4, 12, P["magenta"])
    text_top("out_title", 702, 409, "OUTPUT", size=11, fill=P["pink2"], bold=True)

    text_top("sat_lab", 883, 432, "SATURATION", size=10, fill=P["ink2"], bold=True)
    text_top("ogain_lab", 969, 432, "OUT GAIN", size=10, fill=P["ink2"], bold=True)
    if not STATIC_PLATE:
        pill_toggle("bit_red", 692, 444, 64, 22, "BIT", on=False, size=9)
        pill_toggle("rate_red", 692, 476, 64, 22, "RATE", on=False, size=9)
        stepper("bits", 764, 444, 104, 22, "12 BIT", size=11)
        stepper("rate", 764, 476, 104, 22, "15 kHz", size=10)
        knob("sat", 914, 470, 0 / 100, None, None)
        knob("ogain", 996, 470, (0 + 24) / 36, None, None)
        text_top("sat_val", 905, 500, "0%", size=10, fill=P["ink"], mono=True, bold=True)
        text_top("ogain_val", 973, 500, "+0.0dB", size=10, fill=P["ink"], mono=True, bold=True)
        chamfer_btn("limit", 952, 516, 76, 22, fill="url(#btnFace)", rx=3.2)
        circle("limit_lamp", 963, 527, 2.7, P["control_dk"])
        text_mid("limit_lab", 996, 527, "LIMIT", size=9, fill=P["dark"], bold=True)
    g_close()

    # ---- Status line + theme --------------------------------------------
    # Theme name, status LED/message, and shirt are drawn live by EEL2.
    if not STATIC_PLATE:
        g_open("status", "Status and theme")
        circle("status_led", 37, 583, 3.5, P["ok"], filter="url(#ledGlow)")
        text_top("status_msg", 46, 576,
                 "Loaded amen_break.wav  —  8 slices  —  slice 3 selected",
                 size=10, fill=P["ink"], mono=True, bold=True)
        text("theme_name", 993, 580 + 9 * 0.78, "VICE", size=9,
             fill=P["pink"], anchor="end", bold=True, ls="1.4")
        shirt_icon("theme_shirt", 998, 567)
        g_close()

    depth[0] = 0
    w("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    svg = build()
    with open(SVG_PATH, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"wrote {SVG_PATH} ({len(svg)} bytes, {svg.count(chr(10))} lines)")


if __name__ == "__main__":
    main()
