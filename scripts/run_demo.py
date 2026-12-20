#!/usr/bin/env python3
"""Regenerate the bundled demo: fictional sample, report, LUTs, charts.

Sample data is an original fictional scene list (gradeforge/sample.py), so
every number in outputs/measured.json reproduces exactly. Pillow is a
demo-only dependency; the gradeforge package itself is pure stdlib.
If ffmpeg is present, the demo also verifies that a generated .cube LUT +
filter string really renders (test source, no footage involved).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from gradeforge.cli import write_outputs  # noqa: E402
from gradeforge.compiler import compile_film  # noqa: E402
from gradeforge.ffmpeg import filter_string  # noqa: E402
from gradeforge.lut import apply_grade  # noqa: E402
from gradeforge.sample import generate_sample  # noqa: E402
from gradeforge.scenes import load_film  # noqa: E402

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
BG = (10, 15, 36)
PANEL = (16, 24, 52)
TEXT = (248, 250, 252)
MUTED = (148, 163, 184)
ACCENT = (251, 191, 36)       # amber
GOOD = (52, 211, 153)
WARN = (245, 158, 11)
BAD = (244, 63, 94)


def font(size: int, bold: bool = False, mono: bool = False):
    if mono:
        name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
    else:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def continuity_chart(result, path: Path) -> None:
    """Grade jump per cut, before vs after continuity smoothing."""
    w, h = 1600, 940
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 44), "GradeForge AI — continuity across cuts",
           font=font(44, bold=True), fill=TEXT)
    d.text((60, 106),
           f"Continuity score {result.continuity_score}/100 · "
           f"jarring cuts smoothed to the {result.max_jump_limit} limit · "
           "fictional sample film",
           font=font(27), fill=MUTED)
    left, right, top, bottom = 110, 1540, 220, 780
    d.rounded_rectangle([left, top, right, bottom], 14, fill=PANEL,
                        outline=(51, 65, 105), width=2)
    y_max = 0.9

    def y_of(v):
        return bottom - (bottom - top) * v / y_max

    for v in (0.0, 0.25, 0.5, 0.75):
        d.text((left - 62, y_of(v) - 13), f"{v:.2f}", font=font(22),
               fill=MUTED)
        d.line([(left + 8, y_of(v)), (right - 8, y_of(v))],
               fill=(51, 65, 105), width=1)
    y_lim = y_of(result.max_jump_limit)
    for x in range(left + 8, right - 8, 18):
        d.line([(x, y_lim), (x + 10, y_lim)], fill=BAD, width=3)
    d.text((left + 20, y_lim - 36), "jarring limit 0.50",
           font=font(22, bold=True), fill=BAD)
    slot = (right - left) / len(result.cuts)
    for i, cut in enumerate(result.cuts):
        cx = left + slot * (i + 0.5)
        for offset, value, color in ((-52, cut.jump_before, BAD),
                                     (8, cut.jump_after, GOOD)):
            d.rounded_rectangle(
                [cx + offset, y_of(value), cx + offset + 44, bottom - 4],
                6, fill=color)
            label = f"{value:.2f}"
            d.text((cx + offset + 22 - d.textlength(
                        label, font=font(20, bold=True)) / 2,
                    y_of(value) - 30), label, font=font(20, bold=True),
                   fill=color)
        label = f"{cut.from_id}→{cut.to_id}"
        d.text((cx - d.textlength(label, font=font(23, bold=True)) / 2,
                bottom + 14), label, font=font(23, bold=True), fill=TEXT)
    d.rectangle([left + 20, top + 18, left + 44, top + 42], fill=BAD)
    d.text((left + 56, top + 16), "before smoothing", font=font(23),
           fill=TEXT)
    d.rectangle([left + 330, top + 18, left + 354, top + 42], fill=GOOD)
    d.text((left + 366, top + 16), "after smoothing", font=font(23),
           fill=TEXT)
    d.text((60, h - 58),
           "Normalised lift/gamma/gain + saturation/contrast/vibrance "
           "distance per cut · pure stdlib",
           font=font(22), fill=MUTED)
    img.save(path)


# Reference patches: skin-ish, sky, foliage, neon pink, neutral grey.
PATCHES = [(0.76, 0.57, 0.44), (0.35, 0.55, 0.85), (0.30, 0.60, 0.30),
           (0.95, 0.25, 0.65), (0.50, 0.50, 0.50)]


def swatch_chart(result, path: Path) -> None:
    """Each scene's final grade applied to the same reference patches."""
    w, h = 1600, 940
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 44), "GradeForge AI — per-scene grade swatches",
           font=font(44, bold=True), fill=TEXT)
    d.text((60, 106),
           "Same reference patches (skin · sky · foliage · neon · grey) "
           "through each scene's compiled grade",
           font=font(27), fill=MUTED)
    y = 186
    d.text((560, y), "reference", font=font(22, bold=True), fill=MUTED)
    for j in range(len(PATCHES)):
        x = 560 + j * 92
        d.rectangle([x, y + 34, x + 80, y + 74],
                    fill=tuple(int(c * 255) for c in PATCHES[j]))
    y += 128
    for grade in result.grades:
        d.text((60, y + 8), f"{grade.scene.id}  {grade.scene.mood}",
               font=font(23, bold=True), fill=TEXT)
        for j, patch in enumerate(PATCHES):
            x = 560 + j * 92
            graded = apply_grade(patch, grade.final)
            d.rectangle([x, y, x + 80, y + 52],
                        fill=tuple(int(c * 255) for c in graded))
        p = grade.final
        d.text((1040, y + 10),
               f"sat {p.saturation:.2f} · con {p.contrast:.2f} · "
               f"vib {p.vibrance:+.2f}"
               + ("  ⚑ " + str(len(grade.flags)) if grade.flags else ""),
               font=font(24), fill=WARN if grade.flags else MUTED)
        y += 76
    d.text((60, h - 58),
           "Swatches computed by gradeforge.lut.apply_grade — the same "
           "maths baked into the .cube LUTs · fictional sample",
           font=font(22), fill=MUTED)
    img.save(path)


def cli_image(cli_text: str, path: Path) -> None:
    lines = cli_text.rstrip("\n").split("\n")
    fnt = font(24, mono=True)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    text_w = max(probe.textlength(line, font=fnt) for line in lines)
    w = int(text_w) + 110
    line_h = 36
    h = 96 + line_h * len(lines) + 40
    img = Image.new("RGB", (w, h), (3, 6, 18))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([14, 14, w - 14, h - 14], 18, fill=(8, 12, 30),
                        outline=(51, 65, 105), width=2)
    for i, color in enumerate([(244, 63, 94), (245, 158, 11),
                               (52, 211, 153)]):
        cx = 52 + i * 34
        d.ellipse([cx - 11, 38, cx + 11, 60], fill=color)
    d.text((170, 34), "gradeforge compile — examples/neon_monsoon_scenes.json",
           font=font(24, mono=True), fill=MUTED)
    y = 92
    for line in lines:
        color = TEXT
        if "- clean -" in line:
            color = (110, 231, 183)
        elif "jarring" in line or "flag(s)" in line and "Guardrails" not in line:
            color = (252, 211, 77)
        d.text((48, y), line, font=fnt, fill=color)
        y += line_h
    img.save(path)


def ffmpeg_check(result, outputs: Path) -> bool | None:
    """Render 5 test-source frames through a generated LUT + filter."""
    if not shutil.which("ffmpeg"):
        return None
    grade = result.grades[3]  # neon scene
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", "testsrc2=duration=1:size=320x180:rate=10",
         "-vf", filter_string(grade), "-frames:v", "5",
         str(outputs / "_ffmpeg_check.mp4")],
        cwd=outputs, capture_output=True, text=True)
    ok = proc.returncode == 0
    check = outputs / "_ffmpeg_check.mp4"
    if check.exists():
        check.unlink()
    return ok


def main() -> int:
    examples = ROOT / "examples"
    outputs = ROOT / "outputs"
    outputs.mkdir(exist_ok=True)
    sample_path = generate_sample(examples)

    start = time.perf_counter()
    result = compile_film(load_film(sample_path))
    write_outputs(result, outputs, lut_size=17)
    runtime_ms = (time.perf_counter() - start) * 1000

    proc = subprocess.run(
        [sys.executable, "-m", "gradeforge", "compile",
         "--input", "examples/neon_monsoon_scenes.json",
         "--out-dir", "outputs"],
        cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    print(proc.stdout, end="")

    continuity_chart(result, outputs / "continuity_chart.png")
    swatch_chart(result, outputs / "grade_swatches.png")
    cli_image(proc.stdout, outputs / "cli_output.png")

    lut_files = sorted((outputs / "luts").glob("*.cube"))
    measured = {
        "sample": "original fictional scene list (gradeforge/sample.py): "
                  "7 scenes, designed jarring romance->neon cut, "
                  "overexposed rooftop scene, skin-hue deviation scene",
        "scenes": len(result.grades),
        "total_duration_s": result.film.total_duration_s,
        "continuity_score": result.continuity_score,
        "max_jump_limit": result.max_jump_limit,
        "cuts": [{"cut": f"{c.from_id}->{c.to_id}",
                  "jump_before": c.jump_before,
                  "jump_after": c.jump_after,
                  "jarring_before": c.jarring_before}
                 for c in result.cuts],
        "jarring_cuts_smoothed": sum(1 for c in result.cuts
                                     if c.jarring_before),
        "max_jump_before": max(c.jump_before for c in result.cuts),
        "max_jump_after": max(c.jump_after for c in result.cuts),
        "guardrail_flags": result.flag_count,
        "guardrail_clamps": result.clamp_count,
        "lut_files": len(lut_files),
        "lut_size": 17,
        "lut_entries_each": 17 ** 3,
        "lut_bytes_total": sum(p.stat().st_size for p in lut_files),
        "ffmpeg_lut_render_verified": ffmpeg_check(result, outputs),
        "compile_runtime_ms_incl_luts": round(runtime_ms, 1),
        "runtime_dependencies": 0,
    }
    (outputs / "measured.json").write_text(
        json.dumps(measured, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(measured, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
