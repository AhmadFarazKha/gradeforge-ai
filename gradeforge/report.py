"""QC report rendering: JSON (machine) + Markdown (human)."""
from __future__ import annotations

import json

from .compiler import CompileResult
from .ffmpeg import filter_string, lut_filename


def report_dict(result: CompileResult) -> dict:
    film = result.film
    return {
        "title": film.title,
        "synthetic": film.synthetic,
        "source": film.source,
        "scene_count": len(result.grades),
        "total_duration_s": film.total_duration_s,
        "continuity_score": result.continuity_score,
        "max_jump_limit": result.max_jump_limit,
        "guardrail_flags": result.flag_count,
        "guardrail_clamps": result.clamp_count,
        "scenes": [
            {
                "id": g.scene.id,
                "mood": g.scene.mood,
                "intent": g.scene.intent,
                "duration_s": g.scene.duration_s,
                "exposure_ev": g.scene.exposure_ev,
                "white_balance_k": g.scene.white_balance_k,
                "params_final": g.final.to_dict(),
                "params_before_smoothing": g.guarded.to_dict(),
                "flags": g.flags,
                "clamps": g.clamps,
                "lut_file": f"luts/{lut_filename(g)}",
                "ffmpeg_filter": filter_string(g),
            }
            for g in result.grades
        ],
        "cuts": [
            {
                "from": c.from_id, "to": c.to_id,
                "jump_before": c.jump_before, "jump_after": c.jump_after,
                "jarring_before": c.jarring_before,
            }
            for c in result.cuts
        ],
        "honest_scope": (
            "GradeForge compiles grades, .cube LUTs and ffmpeg filter "
            "strings from scene metadata; ffmpeg/GPU backends apply them "
            "to footage. Mood presets are deterministic starting points, "
            "not a human colorist."),
    }


def render_json(result: CompileResult) -> str:
    return json.dumps(report_dict(result), indent=2) + "\n"


def render_markdown(result: CompileResult) -> str:
    film = result.film
    lines = [
        f"# GradeForge QC report - {film.title}",
        "",
        f"- Scenes: {len(result.grades)}  |  Runtime: "
        f"{film.total_duration_s:g}s  |  Continuity score: "
        f"**{result.continuity_score}/100** (max allowed jump "
        f"{result.max_jump_limit})",
        f"- Guardrails: {result.flag_count} flag(s), "
        f"{result.clamp_count} clamp(s)",
        "- Synthetic sample film: yes (original fictional scenes)"
        if film.synthetic else "- Synthetic sample film: no",
        "",
        "## Scenes",
        "",
        "| Scene | Mood | Dur | Sat | Contrast | Vibrance | Flags |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for g in result.grades:
        p = g.final
        flags = "; ".join(g.flags) if g.flags else "-"
        lines.append(
            f"| {g.scene.id} | {g.scene.mood} | {g.scene.duration_s:g}s "
            f"| {p.saturation:.2f} | {p.contrast:.2f} | {p.vibrance:+.2f} "
            f"| {flags} |")
    lines += ["", "## Cuts (continuity)", "",
              "| Cut | Jump before | Jump after | Verdict |",
              "|---|---:|---:|---|"]
    for c in result.cuts:
        verdict = ("jarring - smoothed" if c.jarring_before
                   else "smooth already")
        lines.append(f"| {c.from_id} -> {c.to_id} | {c.jump_before:.3f} "
                     f"| {c.jump_after:.3f} | {verdict} |")
    lines += ["", "## ffmpeg filters", ""]
    for g in result.grades:
        lines.append(f"- `{g.scene.id}`: `{filter_string(g)}`")
    lines += ["", "> Honest scope: GradeForge compiles grades, .cube LUTs "
              "and ffmpeg filter strings from scene metadata; an "
              "ffmpeg/GPU backend applies them to footage. Mood presets "
              "are deterministic starting points, not a human colorist.",
              ""]
    return "\n".join(lines)
