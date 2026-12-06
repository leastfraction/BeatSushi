#!/usr/bin/env python3
"""Run the REAL @gfx code of BeatSushi.jsfx offline and render it to PNG.

eel_gfx executes the JSFX UI with stub host functions and records every gfx_* call;
this script replays the recording with Pillow (Liberation fonts stand in for Arial /
Courier New, so text metrics are approximate). Also used by run_gfx_tests.py.

usage: gfx_preview.py OUTDIR            # Vice + Dusk, compact view off and on
"""
import json, math, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
EEL_GFX = os.path.join(HERE, "_bin", "eel_gfx")
SS = 2  # supersampling factor for the replay

FONT_SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_MONO = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"
_fc = {}
def font(mono, size):
    k = (mono, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONT_MONO if mono else FONT_SANS, max(4, int(round(size * 0.9))))
    return _fc[k]

class Scene:
    def __init__(self, jsfx=None, w=2120, h=1200):
        self.jsfx = os.path.abspath(jsfx or os.path.join(PKG, "BeatSushi.jsfx"))
        self.root = os.path.dirname(self.jsfx)
        self.w, self.h = w, h
        self.tmp = tempfile.mkdtemp(prefix="bs_gfx_")
        src = open(self.jsfx, encoding="utf-8").read()
        self.src = src
        self.images = {}
        for m in re.finditer(r"^filename:(\d+),(.+)$", src, re.M):
            path = os.path.join(self.root, m.group(2).strip())
            if os.path.exists(path):
                self.images[int(m.group(1))] = path
        self.dims = {}
        for k, p in self.images.items():
            with Image.open(p) as im: self.dims[k] = im.size
        with open(os.path.join(self.tmp, "imgs.txt"), "w") as f:
            for k, (a, b) in self.dims.items(): f.write("%d %d %d\n" % (k, a, b))
        out = os.path.join(self.tmp, "sec")
        r = subprocess.run([sys.executable, os.path.join(HERE, "prep.py"), self.jsfx, out, "g", self.root],
                           capture_output=True, text=True, check=True)
        t = r.stdout.split()
        self.secs = [(t[i], t[i + 1]) for i in range(0, len(t), 2)]
        self.n = 0
        self.prelude = self._prelude()

    def _prelude(self):
        L = ["gmem=18400000;", "gfx_w=%d;gfx_h=%d;" % (self.w, self.h), "mouse_x=-100;mouse_y=-100;mouse_cap=0;"]
        for m in re.finditer(r"^\s*(UI_[A-Z_]+_BASE)\s*=\s*(\d+)\s*;", self.src, re.M):
            L.append("%s=%s;" % (m.group(1), m.group(2)))
        for m in re.finditer(r"^slider(\d+):(-?[\d.]+)<", self.src, re.M):
            L.append("slider%s=%s;" % (m.group(1), m.group(2)))
        return self._file("\n".join(L) + "\n")

    def _file(self, text):
        self.n += 1
        p = os.path.join(self.tmp, "s%03d.eel" % self.n)
        open(p, "w").write(text)
        return p

    def sec(self, name):
        return [f for fl, f in self.secs if f.endswith("main_%s.eel" % name)][0]

    def base_args(self):
        a = []
        for fl, f in self.secs:
            if "main_init" in f: a += ["0", f]
            elif "main_" in f: continue
            else: a += [fl, f]
        return a + ["0", self.prelude]

    def run(self, setup, frames, stream=None):
        """setup: EEL text run after @init. frames: list of EEL snippets, each followed by one
        @gfx execution; the draw log of EVERY frame is returned (list of lists of ops)
        together with stdout (dbg output)."""
        args = self.base_args() + ["0", self._file(setup)]
        logs = []
        for snip in frames:
            args += ["0", self._file(snip), "10", self.sec("gfx")]
            logs.append(args[-1] + ".log")
        # the 'run' is made with a fresh process each time: state lives in the EEL VM
        env = dict(os.environ, GFX_IMGS=os.path.join(self.tmp, "imgs.txt"))
        r = subprocess.run([EEL_GFX] + args, capture_output=True, text=True, env=env)
        out = r.stdout + r.stderr
        if "FAIL" in out or "missing" in out:
            raise RuntimeError(out)
        res = []
        for lg in logs:
            ops = []
            if os.path.exists(lg):
                for line in open(lg):
                    line = line.strip()
                    if line: ops.append(json.loads(line))
            res.append(ops)
        return res, out

SAMPLE_SETUP = """
sample_frames=480000; sample_slots=480000; sample_rate=48000; srate=48000; sample_channels=1;
active_sample_base=0; init_done=1;
i=0; loop(480000, ph=(i%60000); env=exp(-ph*0.00025); (i%120000)<60000 ? env=env*1.0 : env=env*0.55;
  active_sample_base[i]=(rand(2)-1)*env*0.9*(1+sin(ph*0.02)*0.3); i+=1;);
strcpy(#sample_name,"amen_break_160bpm.wav");
slider1=8; prev_count=8; reset_even(); peak_dirty=1;
selected=2;
"""

def setup_for(theme, compact, skipped=(), selected=2, extra=""):
    s = SAMPLE_SETUP + "ui_theme=%d;\n" % theme
    for k in skipped: s += "SKIP_BASE[%d]=1;\n" % k
    s += "selected=%d;\n" % selected
    s += extra
    if compact:
        s += "ui_hide_skipped=1; ui_view_start=0; ui_view_span=1; skip_layout_update(); ui_cache_dirty=1;\n"
    return s

# ---- replay -----------------------------------------------------------------------
def render(scene, ops, out_png=None, bg=(0, 0, 0)):
    W, H = scene.w * SS, scene.h * SS
    canvas = Image.new("RGBA", (W, H), bg + (255,))
    imgs = {}
    def img(slot):
        if slot not in imgs:
            imgs[slot] = Image.open(scene.images[slot]).convert("RGBA")
        return imgs[slot]
    def col(o):
        r, g, b, a = o["c"]
        return (int(max(0, min(1, r)) * 255 + .5), int(max(0, min(1, g)) * 255 + .5),
                int(max(0, min(1, b)) * 255 + .5), int(max(0, min(1, a)) * 255 + .5))
    def layer(x0, y0, x1, y1, fn, c):
        x0 = max(0, int(math.floor(x0)) - 2); y0 = max(0, int(math.floor(y0)) - 2)
        x1 = min(W, int(math.ceil(x1)) + 3); y1 = min(H, int(math.ceil(y1)) + 3)
        if x1 <= x0 or y1 <= y0: return
        lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        fn(ImageDraw.Draw(lay), -x0, -y0)
        canvas.alpha_composite(lay, (x0, y0))
    for o in ops:
        k = o["o"]; a = [v * SS for v in o.get("a", [])]; c = col(o) if "c" in o else None
        if k == "rect":
            x, y, w, h = a[:4]; fill = int(o["a"][4]) != 0 if len(a) > 4 else True
            if fill: layer(x, y, x + w, y + h, lambda d, ox, oy: d.rectangle([x + ox, y + oy, x + w + ox - 1, y + h + oy - 1], fill=c), c)
            else: layer(x, y, x + w, y + h, lambda d, ox, oy: d.rectangle([x + ox, y + oy, x + w + ox - 1, y + h + oy - 1], outline=c, width=SS), c)
        elif k == "line":
            x1, y1, x2, y2 = a[:4]
            layer(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), lambda d, ox, oy: d.line([x1 + ox, y1 + oy, x2 + ox, y2 + oy], fill=c, width=SS), c)
        elif k == "circle":
            x, y, r = a[:3]; fill = int(o["a"][3]) != 0
            layer(x - r, y - r, x + r, y + r, lambda d, ox, oy: d.ellipse([x - r + ox, y - r + oy, x + r + ox, y + r + oy], fill=c if fill else None, outline=None if fill else c, width=SS), c)
        elif k == "roundrect":
            x, y, w, h, r = a[:5]
            layer(x, y, x + w, y + h, lambda d, ox, oy: d.rounded_rectangle([x + ox, y + oy, x + w + ox - 1, y + h + oy - 1], radius=max(0, r), outline=c, width=SS), c)
        elif k == "arc":
            x, y, r, a1, a2 = a[:5]; a1, a2 = o["a"][3], o["a"][4]
            d1 = math.degrees(a1) - 90; d2 = math.degrees(a2) - 90
            layer(x - r, y - r, x + r, y + r, lambda d, ox, oy: d.arc([x - r + ox, y - r + oy, x + r + ox, y + r + oy], d1, d2, fill=c, width=SS), c)
        elif k == "poly":
            pts = a[:6]
            xs = pts[0::2]; ys = pts[1::2]
            layer(min(xs), min(ys), max(xs), max(ys), lambda d, ox, oy: d.polygon([(px + ox, py + oy) for px, py in zip(xs, ys)], fill=c), c)
        elif k == "blit":
            slot = int(o["a"][0])
            if slot not in scene.images: continue
            sx, sy, sw, sh = [int(round(v)) for v in o["a"][3:7]]
            dx, dy, dw, dh = a[7:11] if len(a) >= 11 else (a[7], a[8], sw * SS, sh * SS)
            src = img(slot).crop((sx, sy, sx + sw, sy + sh))
            dw_i, dh_i = max(1, int(round(dw))), max(1, int(round(dh)))
            src = src.resize((dw_i, dh_i), Image.LANCZOS)
            if c[3] < 255:
                al = src.getchannel("A").point(lambda v: v * c[3] // 255); src.putalpha(al)
            x0, y0 = int(round(dx)), int(round(dy))
            if x0 < W and y0 < H and x0 + dw_i > 0 and y0 + dh_i > 0:
                tmpl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                canvas.alpha_composite(src, (max(0, x0), max(0, y0)), (max(0, -x0), max(0, -y0)))
        elif k == "str":
            size = o["size"] * SS; f = font(o["mono"], size)
            x, y = o["x"] * SS, o["y"] * SS
            lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0)) if False else None
            d = ImageDraw.Draw(canvas, "RGBA")
            # text on its own layer so alpha blends correctly
            tw = int(f.getlength(o["s"])) + 4; th = int(size * 1.4) + 4
            lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((0, 0), o["s"], font=f, fill=c)
            canvas.alpha_composite(lay, (max(0, int(x)), max(0, int(y))), (max(0, -int(x)), max(0, -int(y))))
    out = canvas.convert("RGB").resize((scene.w, scene.h), Image.LANCZOS)
    if out_png: out.save(out_png)
    return out

def snapshot(theme, compact, name, outdir, skipped=(1, 4, 5), selected=2, scale=1):
    sc = Scene()
    logs, out = sc.run(setup_for(theme, compact, skipped, selected), ["", ""])
    im = render(sc, logs[1])
    if scale != 1: im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    path = os.path.join(outdir, name)
    im.save(path)
    return path, logs[1]

if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PKG, "_previews")
    os.makedirs(outdir, exist_ok=True)
    for theme, tn in ((5, "vice"), (6, "dusk")):
        for compact in (0, 1):
            p, ops = snapshot(theme, compact, "%s_compact_%s.png" % (tn, "on" if compact else "off"), outdir)
            print(p, len(ops), "draw ops")
