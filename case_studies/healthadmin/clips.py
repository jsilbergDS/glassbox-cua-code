"""The site's two HealthAdminBench before/after clips, made from real screenshots only.

    uv run --no-project --with pillow --with imageio --with imageio-ffmpeg --with numpy \
        python case_studies/healthadmin/clips.py RUN_RECORDS OUT_DIR

RUN_RECORDS is the run-record archive's root; the folder names are explained in case_studies/README.md.

1. hab_open4_before_after: the same Aetna (Payer A) task, emr-hard-2, from the exam pass whose numbers the site
   reports (archive folder P below), done by a black box exam agent on the original portal and on the all-apps build.
   - Original: exam-stock/emr-hard-2-051557. step_022 blank form; step_052 one diagnosis code (C18.9; the checks also
     want Z51.11) and one procedure code (96413; the checks also want 96415, J9263, J9190); step_067 "No Downloads
     Available" under Supporting Documentation; step_068 request created. Benchmark score (hab_score.json): 15 of 24
     points (outcome checks failed: Z51.11, 96415, J9263, J9190, letter of medical necessity).
   - Build: exam-open4-nonotes/emr-hard-2-051605. step_026 the import panel ("Import referral into draft"); step_028
     patient details filled; step_032 both diagnosis codes and all four procedure codes; step_034 three supporting
     documents attached; step_042 request created. Benchmark score: 20 of 24 points (every outcome check passed;
     missed: the Diagnoses and Services tab clicks and the letter view and download in the EMR).
2. hab_clinic2_before_after: the EMR-only build's note-loss change.
   - Original half: a real exam agent's run on the original EMR, from an exam pass with the same builds and the
     benchmark's zero-shot prompt without the login-location line (archive folder X below):
     exam-stock/emr-easy-3-040113 (step_013 note saved, step_018 worklist, step_025 note gone after reopening,
     step_034 the agent writes it again). No run of the reported pass on the original EMR shows this round trip.
   - Build half: case_studies/healthadmin/note_replay.py, which repeats that agent's note steps with Playwright on the
     build (archive folder C below, healthadmin@clinic2, made with
     case_studies/healthadmin/bug_check_builds.sh; replay.json: after_reopen_shown true; on the original app false).
"""
import sys
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R, OUT = Path(sys.argv[1]), Path(sys.argv[2])
FPS = 10
W, H = 1280, 800
TOP, BOT = 90, 110
PAD = 60                       # empty band under the screenshot, where the player controls sit
RED, GRN, WHITE = (255, 70, 70), (120, 230, 140), (240, 242, 245)
SEC = FPS                      # frames per second of hold


def font(size):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


F_H, F_C = font(50), font(48)
CAP = {"font": F_C, "bot": BOT}    # caption size; the insurer-portal video uses a bigger one


def shot(path, rings=(), boxes=(), scale=1.0):
    img = Image.open(path).convert("RGB")
    if img.size != (W, H):
        img = img.resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    for x, y in rings:
        x, y = int(x * scale), int(y * scale)
        for rr, w in ((34, 6), (15, 3)):
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=RED, width=w)
    for b in boxes:
        x0, y0, x1, y1 = (int(v * scale) for v in b)
        d.rectangle((x0, y0, x1, y1), outline=RED, width=6)
    return img


def frame(img, title, title_color, caption, cap_color=WHITE):
    """Title and caption both above the screenshot, so the player's controls (bottom) never cover them."""
    f_c, capband = CAP["font"], CAP["bot"]
    c = Image.new("RGB", (W, TOP + capband + H + PAD), (10, 12, 16))
    c.paste(img, (0, TOP + capband))
    d = ImageDraw.Draw(c)
    d.text((28, 18), title, font=F_H, fill=title_color)
    assert d.textlength(caption, font=f_c) <= W - 56, caption      # one line only
    d.text((28, TOP + (capband - f_c.size) // 2 - 6), caption, font=f_c, fill=cap_color)
    return c


def card(text, color, sub=""):
    """Black title card between the original and the fixed part."""
    c = Image.new("RGB", (W, TOP + CAP["bot"] + H + PAD), (0, 0, 0))
    d = ImageDraw.Draw(c)
    size = 90
    while d.textlength(text, font=font(size)) > W - 80:
        size -= 4
    big = font(size)
    tw = d.textlength(text, font=big)
    y = (c.height - 90) // 2 - (40 if sub else 0)
    d.text(((W - tw) // 2, y), text, font=big, fill=color)
    if sub:
        small = font(44)
        d.text(((W - d.textlength(sub, font=small)) // 2, y + 120), sub, font=small, fill=WHITE)
    return c


def write(name, scenes):
    out = []
    for f, secs in scenes:
        out += [f] * int(secs * SEC)
    OUT.mkdir(parents=True, exist_ok=True)
    mp4 = OUT / f"{name}.mp4"
    w = imageio.get_writer(mp4, fps=FPS, codec="libx264", quality=8, macro_block_size=4)
    for f in out:
        w.append_data(np.asarray(f))
    w.close()
    gif = [f.resize((f.width // 2, f.height // 2), Image.LANCZOS) for f in out[::2]]
    gif[0].save(OUT / f"{name}.gif", save_all=True, append_images=gif[1:], duration=200, loop=0, optimize=True)
    for k, (f, _) in enumerate(scenes):
        f.save(OUT / f"_check_{name}_{k:02d}.png")
    print(mp4, len(out) / FPS, "s,", len(scenes), "scenes")


P = R / "glassbox-openemr/runs/hab-cred-hint"  # archive folder: the reported exam pass
X = R / "glassbox/runs/hab-2026-11-25"  # archive folder: an earlier exam pass (clip 2's original half)

# ---- 1. insurer portal: original vs build, same task
S = P / "exam-stock/emr-hard-2-051557/screens"
B = P / "exam-open4-nonotes/emr-hard-2-051605/screens"
OLD, NEW = ("Original insurer portal", RED), ("Insurer portal after agent changes", GRN)
CAP.update(font=font(62), bot=130)
write("hab_open4_before_after", [
    (card("Original insurer portal", RED), 2.5),
    (frame(shot(S / "step_022.png"), *OLD, "The agent fills the form by hand"), 2.5),
    (frame(shot(S / "step_052.png", boxes=[(163, 241, 1093, 278), (163, 616, 247, 646)]), *OLD,
           "Diagnosis and procedure codes missing"), 4.5),
    (frame(shot(S / "step_067.png", boxes=[(144, 556, 1110, 644)]), *OLD, "No supporting documents"), 4.0),
    (frame(shot(S / "step_068.png"), *OLD, "Result: 15 of 24 points", RED), 2.5),
    (card("Insurer portal after agent changes", GRN), 2.5),
    (frame(shot(B / "step_026.png", boxes=[(158, 352, 366, 400)]), *NEW, "New: import the referral from the EMR"), 4.5),
    (frame(shot(B / "step_028.png", boxes=[(160, 516, 1094, 724)]), *NEW, "Patient details filled in"), 3.0),
    (frame(shot(B / "step_032.png", boxes=[(164, 296, 1092, 404), (160, 700, 520, 736)]), *NEW,
           "All diagnosis and procedure codes in"), 4.0),
    (frame(shot(B / "step_034.png", boxes=[(144, 412, 1110, 676)]), *NEW, "Supporting documents attached"), 4.0),
    (frame(shot(B / "step_042.png"), *NEW, "Result: 20 of 24 points", GRN), 3.5),
])

CAP.update(font=font(62), bot=130)

# ---- 2. EMR-only build
C = R / "glassbox/runs/hab-bugcheck-2026-11-27"  # archive folder: scripted note checks on the builds
OLD, NEW = ("Original EMR", RED), ("EMR after agent changes", GRN)
A = X / "exam-stock/emr-easy-3-040113/screens"
write("hab_clinic2_before_after", [
    (card("Original EMR", RED), 2.5),
    (frame(shot(A / "step_013.png", boxes=[(352, 343, 1250, 549)]), *OLD, "The agent saves a note"), 3.5),
    (frame(shot(A / "step_018.png", boxes=[(4, 452, 1264, 477)]), *OLD, "Then it reopens the same patient"), 3.5),
    (frame(shot(A / "step_025.png", boxes=[(352, 367, 1250, 549)]), *OLD, "The note is gone", RED), 3.5),
    (frame(shot(A / "step_034.png", boxes=[(352, 343, 1250, 549)]), *OLD, "So it needs to write a new note"), 3.5),
    (card("EMR after agent changes", GRN), 2.5),
    (frame(shot(C / "healthadmin@clinic2/replay-1-note-saved.png", boxes=[(352, 344, 1264, 550)]), *NEW,
           "Agent writes a note"), 2.5),
    (frame(shot(C / "healthadmin@clinic2/replay-2-worklist.png", boxes=[(4, 366, 1276, 391)]), *NEW,
           "Then the same patient is reopened"), 2.5),
    (frame(shot(C / "healthadmin@clinic2/replay-3-reopened.png", boxes=[(352, 466, 1264, 672)]), *NEW,
           "The note is still there", GRN), 3.5),
])
