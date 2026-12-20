"""Command-line interface: ``gradeforge compile`` and ``gradeforge sample``.

Exit codes: 0 = compiled (or sample written), 2 = input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compiler import MAX_JUMP, compile_film
from .ffmpeg import concat_manifest, lut_filename, manifest_dict
from .lut import render_cube
from .report import render_json, render_markdown
from .sample import generate_sample
from .scenes import load_film


def write_outputs(result, out_dir: Path, lut_size: int = 17) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    lut_dir = out_dir / "luts"
    lut_dir.mkdir(exist_ok=True)
    for grade in result.grades:
        (lut_dir / lut_filename(grade)).write_text(
            render_cube(grade.final, size=lut_size,
                        title=f"GradeForge {grade.scene.id} "
                              f"{grade.scene.mood}"),
            encoding="utf-8")
    (out_dir / "grade_report.json").write_text(
        render_json(result), encoding="utf-8")
    (out_dir / "grade_report.md").write_text(
        render_markdown(result), encoding="utf-8")
    (out_dir / "ffmpeg_manifest.json").write_text(
        json.dumps(manifest_dict(result), indent=2) + "\n",
        encoding="utf-8")
    (out_dir / "concat.txt").write_text(
        concat_manifest(result), encoding="utf-8")
    return {"luts": len(result.grades), "out_dir": str(out_dir)}


def _cmd_compile(args: argparse.Namespace) -> int:
    try:
        film = load_film(args.input)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = compile_film(film, max_jump=args.max_jump)
    out_dir = Path(args.out_dir)
    write_outputs(result, out_dir, lut_size=args.lut_size)

    label = " (fictional sample)" if film.synthetic else ""
    print(f"GradeForge AI - {film.title}{label}")
    print(f"Scenes: {len(result.grades)}  runtime: "
          f"{film.total_duration_s:g}s  continuity score: "
          f"{result.continuity_score}/100")
    print(f"Guardrails: {result.flag_count} flag(s), "
          f"{result.clamp_count} clamp(s)")
    print()
    print(f"{'Scene':>5} {'Mood':<26} {'Sat':>5} {'Con':>5} {'Vib':>6}  Flags")
    for g in result.grades:
        p = g.final
        flags = f"{len(g.flags)} flag(s)" if g.flags else "- clean -"
        print(f"{g.scene.id:>5} {g.scene.mood:<26} {p.saturation:>5.2f} "
              f"{p.contrast:>5.2f} {p.vibrance:>+6.2f}  {flags}")
    print()
    print("Cuts (jump before -> after smoothing):")
    for c in result.cuts:
        mark = "  <-- jarring, smoothed" if c.jarring_before else ""
        print(f"  {c.from_id} -> {c.to_id}: {c.jump_before:.3f} -> "
              f"{c.jump_after:.3f}{mark}")
    print()
    print(f"Wrote {out_dir}/grade_report.json, grade_report.md, "
          f"ffmpeg_manifest.json, concat.txt and "
          f"{len(result.grades)} .cube LUTs in {out_dir}/luts/")
    return 0


def _cmd_sample(args: argparse.Namespace) -> int:
    path = generate_sample(args.out_dir)
    print(f"Wrote fictional sample scene list: {path}")
    print("(Original fictional film - labelled synthetic, no real footage.)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gradeforge",
        description="Cinematic color-grade compiler for AI-generated "
                    "video: mood presets, continuity smoothing, "
                    "guardrails, .cube LUTs, ffmpeg filters, QC report.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_co = sub.add_parser("compile", help="compile a scene-list JSON")
    p_co.add_argument("--input", required=True,
                      help="scene list JSON (id, duration, mood, estimates)")
    p_co.add_argument("--out-dir", default="outputs",
                      help="where to write report, manifest and LUTs")
    p_co.add_argument("--lut-size", type=int, default=17,
                      help=".cube LUT size per axis (default 17, try 33)")
    p_co.add_argument("--max-jump", type=float, default=MAX_JUMP,
                      help="max allowed grade jump across a cut")
    p_co.set_defaults(func=_cmd_compile)
    p_sa = sub.add_parser("sample", help="regenerate the fictional example")
    p_sa.add_argument("--out-dir", default="examples")
    p_sa.set_defaults(func=_cmd_sample)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
