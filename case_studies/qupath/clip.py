"""QuPath clip: one slide's work on the original QuPath 0.7.0 against build 2.

    uv run --with pillow --with imageio --with imageio-ffmpeg --with numpy \
        python case_studies/qupath/clip.py <dir with orig/ and build/> <out dir>

orig = the exam episode exam-1 of path-measure-q7_baseline (57 actions for 4 slides) and build = exam-1dn of
path-measure-q7m_rec2 (20 actions), from the run records (<records>/ohif-server/runs/), each with screens/ and
trajectory.jsonl.
- Original: slide 2, actions 21-32.
- Build: slide 2, actions 4-6 (open the slide, click it, Ctrl+Alt+M), ending on the annotation class summary window.
Every frame is a real screenshot.
"""
import json
import sys
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

D, OUT = Path(sys.argv[1]), Path(sys.argv[2])
FPS = 10
W, H = 1280, 800
TOP, BOT = 80, 150
RED, YEL, GRN = (255, 60, 60), (255, 220, 90), (140, 235, 160)
CLICKS = ("left_click", "double_click", "left_click_drag", "type", "key", "scroll")


def font(size, bold=False):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
              "/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


F_H, F_C = font(44, True), font(40, True)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=f) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + [cur]


def frame(img, title, caption, color=YEL):
    c = Image.new("RGB", (W, H + TOP + BOT), (10, 12, 16))
    c.paste(img, (0, TOP))
    d = ImageDraw.Draw(c)
    d.text((24, 16), title, font=F_H, fill=(235, 238, 242))
    for k, line in enumerate(wrap(d, caption, F_C, W - 48)[:3]):
        d.text((24, TOP + H + 18 + k * 50), line, font=F_C, fill=color)
    return c


def ring(img, xy, r=24):
    d = ImageDraw.Draw(img)
    x, y = xy
    for rr, w in ((r, 5), (r // 2, 3)):
        d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=RED, width=w)


def clicks(arm, lo, hi):
    """(screen before the action, action) for every counted action with step in [lo, hi]."""
    rows = [json.loads(l) for l in open(D / arm / "trajectory.jsonl")]
    prev, out = None, []
    for r in rows:
        a = r.get("action") or {}
        if lo <= r["step"] <= hi and a.get("name") in CLICKS and prev is not None:
            out.append((prev, a, r))
        if r.get("screenshot"):
            prev = D / arm / r["screenshot"]
    return out, prev


def last_shot(arm, step):
    rows = [json.loads(l) for l in open(D / arm / "trajectory.jsonl")]
    s = [r for r in rows if r["step"] == step and r.get("screenshot")]
    return D / arm / s[-1]["screenshot"]


out = []
# ---- original QuPath 0.7.0: slide 2, actions 21-32
seq, _ = clicks("orig", 21, 32)
for k, (shot, a, r) in enumerate(seq, 1):
    img = Image.open(shot).convert("RGB")
    xy = (a.get("args") or {}).get("coordinate")
    if xy:
        ring(img, xy)
    cap = f"One slide by hand: menus to add shape measurements, then the table. Action {k} of {len(seq)}"
    out += [frame(img, "Original Build", cap)] * 5
out += [frame(Image.open(last_shot("orig", 32)).convert("RGB"), "Original Build",
              f"{len(seq)} actions for one slide (57 for the batch of 4)", (255, 150, 140))] * 25

# ---- build 2: the new class summary command
title = "Glass Box CUA Build"
seq, _ = clicks("build", 4, 6)
labels = {"double_click": "Open the next slide", "left_click": "Click the slide",
          "key": "Press Ctrl+Alt+M: the agent's new Measure > Show annotation class summary"}
for k, (shot, a, r) in enumerate(seq, 1):
    img = Image.open(shot).convert("RGB")
    xy = (a.get("args") or {}).get("coordinate")
    if xy:
        ring(img, xy)
    out += [frame(img, title, labels.get(a.get("name"), ""))] * (12 if a.get("name") == "key" else 7)
summary = Image.open(last_shot("build", 6)).convert("RGB")
out += [frame(summary, title, "Count, largest diameter and total area for the slide, in one window")] * 35
out += [frame(summary, title, "4 actions for one slide (20 for the batch of 4). Same answers, all right.", GRN)] * 30

OUT.mkdir(parents=True, exist_ok=True)
mp4 = OUT / "qupath070_measure_highlights.mp4"
w = imageio.get_writer(mp4, fps=FPS, codec="libx264", quality=8, macro_block_size=4)
for f in out:
    w.append_data(np.asarray(f))
w.close()
gif = [f.resize((f.width // 2, f.height // 2), Image.LANCZOS) for f in out[::2]]
gif[0].save(OUT / "qupath070_measure_highlights.gif", save_all=True, append_images=gif[1:], duration=200, loop=0,
            optimize=True)
for name, i in (("orig", 20), ("key", len(out) - 70), ("summary", len(out) - 40), ("end", len(out) - 5)):
    out[i].save(OUT / f"_check_qp_{name}.png")
print(mp4, len(out), "frames", len(out) / FPS, "s")
