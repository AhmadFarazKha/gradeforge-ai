"""GradeForge AI - cinematic color-grade compiler for AI-generated video.

Consumes a scene list (mood/intent + exposure/white-balance estimates per
scene) and compiles per-scene lift/gamma/gain + saturation/contrast/
vibrance grades with continuity smoothing across cuts, skin-tone/exposure
guardrails, real .cube 3D LUTs, ffmpeg filter strings and a QC report.
Pure Python stdlib; ffmpeg/GPU backends apply the grade to footage.
"""
from .compiler import CompileResult, compile_film, jump, smooth_continuity
from .lut import apply_cdl, apply_grade, parse_cube, render_cube
from .presets import PRESETS, GradeParams, resolve_mood
from .report import render_json, render_markdown
from .scenes import Film, Scene, load_film, parse_film

__version__ = "1.0.0"
__all__ = [
    "PRESETS", "CompileResult", "Film", "GradeParams", "Scene",
    "apply_cdl", "apply_grade", "compile_film", "jump", "load_film",
    "parse_cube", "parse_film", "render_cube", "render_json",
    "render_markdown", "resolve_mood", "smooth_continuity", "__version__",
]
