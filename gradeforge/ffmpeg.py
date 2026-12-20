"""ffmpeg filter strings + concat manifest generation.

GradeForge compiles; ffmpeg (or any LUT-capable backend) applies. Per scene
the filter chain is::

    lut3d=file='<scene>.cube':interp=tetrahedral,
    eq=saturation=<s>:contrast=<c>,
    vibrance=intensity=<v>

The LUT bakes lift/gamma/gain; eq/vibrance carry the rest (see lut.py).
"""
from __future__ import annotations

from .compiler import CompileResult, SceneGrade


def lut_filename(grade: SceneGrade) -> str:
    return f"{grade.scene.id.lower()}_{grade.scene.mood}.cube"


def filter_string(grade: SceneGrade, lut_dir: str = "luts") -> str:
    p = grade.final
    path = f"{lut_dir}/{lut_filename(grade)}" if lut_dir else lut_filename(grade)
    return (f"lut3d=file='{path}':interp=tetrahedral,"
            f"eq=saturation={p.saturation:.4f}:contrast={p.contrast:.4f},"
            f"vibrance=intensity={p.vibrance:.4f}")


def scene_command(grade: SceneGrade, lut_dir: str = "luts") -> str:
    """Template command to grade one scene clip (input/output placeholders)."""
    sid = grade.scene.id.lower()
    return (f'ffmpeg -i {sid}_input.mp4 -vf "{filter_string(grade, lut_dir)}" '
            f"-c:a copy {sid}_graded.mp4")


def concat_manifest(result: CompileResult) -> str:
    """ffmpeg concat-demuxer list for the graded scene clips, in order."""
    lines = ["# GradeForge AI concat manifest - graded clips in timeline order"]
    for grade in result.grades:
        lines.append(f"file '{grade.scene.id.lower()}_graded.mp4'")
    lines.append("# Join with: ffmpeg -f concat -safe 0 -i concat.txt "
                 "-c copy final.mp4")
    return "\n".join(lines) + "\n"


def manifest_dict(result: CompileResult, lut_dir: str = "luts") -> dict:
    return {
        "title": result.film.title,
        "total_duration_s": result.film.total_duration_s,
        "continuity_score": result.continuity_score,
        "scenes": [
            {
                "id": g.scene.id,
                "mood": g.scene.mood,
                "duration_s": g.scene.duration_s,
                "lut_file": f"{lut_dir}/{lut_filename(g)}",
                "ffmpeg_filter": filter_string(g, lut_dir),
                "ffmpeg_command": scene_command(g, lut_dir),
                "flags": g.flags,
            }
            for g in result.grades
        ],
        "concat": "ffmpeg -f concat -safe 0 -i concat.txt -c copy final.mp4",
    }
