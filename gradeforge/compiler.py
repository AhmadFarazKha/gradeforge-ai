"""The grade compiler: preset -> corrections -> guardrails -> continuity.

Pipeline per scene:
  1. Start from the mood preset.
  2. Exposure correction: pull gain down/up against the estimated EV error
     (half-strength, so a stylistic exposure choice is respected, not erased).
  3. White-balance correction: nudge gain channels toward a 6500 K neutral.
  4. Guardrails: clamp every parameter to its safe range; cap saturation /
     vibrance when skin is present and its hue already deviates; flag
     over/underexposure and clipped highlights/shadows. Every clamp or
     flag is recorded — nothing is silently changed.
  5. Continuity smoothing across cuts: iteratively pull neighbouring
     scenes toward each other until no adjacent parameter "jump" exceeds
     the limit, so a cut never slams the viewer between two grades while
     each scene keeps most of its intended mood.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .presets import PARAM_RANGES, VECTOR_SCALES, GradeParams, resolve_mood
from .scenes import Film, Scene

MAX_JUMP = 0.50          # largest allowed normalised jump across a cut
EXPOSURE_STRENGTH = 0.5  # fraction of the EV error we compensate
NEUTRAL_K = 6500.0


@dataclass
class SceneGrade:
    scene: Scene
    raw: GradeParams                 # preset + corrections, pre-guardrail
    guarded: GradeParams             # after guardrail clamps
    final: GradeParams               # after continuity smoothing
    flags: list[str] = field(default_factory=list)
    clamps: list[str] = field(default_factory=list)


@dataclass
class Cut:
    from_id: str
    to_id: str
    jump_before: float
    jump_after: float
    jarring_before: bool


@dataclass
class CompileResult:
    film: Film
    grades: list[SceneGrade]
    cuts: list[Cut]
    continuity_score: float
    max_jump_limit: float = MAX_JUMP

    @property
    def flag_count(self) -> int:
        return sum(len(g.flags) for g in self.grades)

    @property
    def clamp_count(self) -> int:
        return sum(len(g.clamps) for g in self.grades)


def jump(a: GradeParams, b: GradeParams) -> float:
    """Normalised RMS distance between two grades (0 = identical)."""
    va, vb = a.vector(), b.vector()
    return math.sqrt(sum(((x - y) / s) ** 2
                         for x, y, s in zip(va, vb, VECTOR_SCALES))
                     / len(va))


def _correct(scene: Scene, params: GradeParams) -> GradeParams:
    p = params.copy()
    # Exposure: gain multiplier 2^(-strength * EV). Overexposed (+EV)
    # scenes get pulled down; underexposed scenes get lifted.
    factor = 2.0 ** (-EXPOSURE_STRENGTH * scene.exposure_ev)
    gain = [g * factor for g in p.gain]
    # White balance: warm illuminant (<6500K) needs blue gain up / red down,
    # and vice versa. Strength is gentle (max ~ +/-12%) so mood survives.
    warmth = max(-1.0, min(1.0, (NEUTRAL_K - scene.white_balance_k) / 3500.0))
    gain[0] *= 1.0 - 0.12 * warmth
    gain[2] *= 1.0 + 0.12 * warmth
    p.gain = (gain[0], gain[1], gain[2])
    return p


def _guard(scene: Scene, params: GradeParams) -> tuple[GradeParams, list[str], list[str]]:
    p = params.copy()
    flags: list[str] = []
    clamps: list[str] = []

    def clamp(name: str, value: float) -> float:
        lo, hi = PARAM_RANGES[name]
        if value < lo or value > hi:
            clamps.append(f"{name} {value:.3f} clamped to "
                          f"{max(lo, min(hi, value)):.3f}")
            return max(lo, min(hi, value))
        return value

    p.lift = tuple(clamp("lift", v) for v in p.lift)      # type: ignore
    p.gamma = tuple(clamp("gamma", v) for v in p.gamma)   # type: ignore
    p.gain = tuple(clamp("gain", v) for v in p.gain)      # type: ignore
    p.saturation = clamp("saturation", p.saturation)
    p.contrast = clamp("contrast", p.contrast)
    p.vibrance = clamp("vibrance", p.vibrance)

    if scene.exposure_ev >= 1.0:
        flags.append(f"overexposed by {scene.exposure_ev:+.1f} EV - "
                      "gain pulled down, reshoot/regenerate advised")
    elif scene.exposure_ev <= -1.0:
        flags.append(f"underexposed by {scene.exposure_ev:+.1f} EV - "
                      "gain lifted, shadow noise will rise")
    if scene.highlight_clip_pct >= 5.0:
        flags.append(f"highlight clipping {scene.highlight_clip_pct:.1f}% - "
                      "detail there cannot be recovered by a grade")
    if scene.shadow_clip_pct >= 5.0:
        flags.append(f"shadow clipping {scene.shadow_clip_pct:.1f}% - "
                      "crushed blacks cannot be recovered by a grade")
    if scene.mean_luma >= 0.75:
        flags.append(f"mean luma {scene.mean_luma:.2f} is very bright")
    elif scene.mean_luma <= 0.12:
        flags.append(f"mean luma {scene.mean_luma:.2f} is very dark")

    # Skin-tone guardrail: saturated grades push skin orange/green. If skin
    # is present and already off-hue, cap saturation/vibrance hard.
    if scene.skin_present:
        cap_sat, cap_vib = 1.25, 0.35
        if scene.skin_hue_deviation_deg >= 8.0:
            cap_sat, cap_vib = 1.10, 0.15
            flags.append(
                f"skin hue deviation {scene.skin_hue_deviation_deg:.0f} deg "
                "- saturation/vibrance capped to protect skin tones")
        if p.saturation > cap_sat:
            clamps.append(f"saturation {p.saturation:.3f} capped to "
                          f"{cap_sat:.2f} (skin guardrail)")
            p.saturation = cap_sat
        if p.vibrance > cap_vib:
            clamps.append(f"vibrance {p.vibrance:.3f} capped to "
                          f"{cap_vib:.2f} (skin guardrail)")
            p.vibrance = cap_vib
    return p, flags, clamps


def smooth_continuity(params: list[GradeParams],
                      max_jump: float = MAX_JUMP,
                      iterations: int = 400) -> list[GradeParams]:
    """Pull neighbours together until every adjacent jump <= max_jump.

    Each violating pair moves symmetrically toward its midpoint by exactly
    the amount needed; iterating lets the correction propagate along the
    timeline instead of dumping it all on one scene. Mood ordering is
    preserved: scenes keep the direction of their preset, only the size
    of the step across each cut is limited.
    """
    vectors = [p.vector() for p in params]
    if len(vectors) < 2:
        return [GradeParams.from_vector(v) for v in vectors]
    for _ in range(iterations):
        worst = 0.0
        for i in range(len(vectors) - 1):
            a, b = vectors[i], vectors[i + 1]
            d = jump(GradeParams.from_vector(a), GradeParams.from_vector(b))
            worst = max(worst, d)
            if d > max_jump:
                # Fraction of the gap to close, split between both scenes.
                t = 0.5 * (1.0 - max_jump / d)
                for k in range(12):
                    delta = (b[k] - a[k]) * t
                    a[k] += delta
                    b[k] -= delta
        if worst <= max_jump + 1e-9:
            break
    return [GradeParams.from_vector(v) for v in vectors]


def continuity_score(cuts: list[Cut]) -> float:
    """0-100: penalises mean jump and any jump still above the limit."""
    if not cuts:
        return 100.0
    mean_jump = sum(c.jump_after for c in cuts) / len(cuts)
    excess = max(0.0, max(c.jump_after for c in cuts) - MAX_JUMP)
    score = 100.0 - 55.0 * mean_jump - 60.0 * excess
    return round(max(0.0, min(100.0, score)), 1)


def compile_film(film: Film, max_jump: float = MAX_JUMP) -> CompileResult:
    grades: list[SceneGrade] = []
    for scene in film.scenes:
        raw = _correct(scene, resolve_mood(scene.mood).params)
        guarded, flags, clamps = _guard(scene, raw)
        grades.append(SceneGrade(scene=scene, raw=raw, guarded=guarded,
                                 final=guarded.copy(), flags=flags,
                                 clamps=clamps))
    smoothed = smooth_continuity([g.guarded for g in grades], max_jump)
    for grade, final in zip(grades, smoothed):
        grade.final = final
    cuts = []
    for a, b in zip(grades, grades[1:]):
        before = jump(a.guarded, b.guarded)
        after = jump(a.final, b.final)
        cuts.append(Cut(from_id=a.scene.id, to_id=b.scene.id,
                        jump_before=round(before, 4),
                        jump_after=round(after, 4),
                        jarring_before=before > max_jump))
    return CompileResult(film=film, grades=grades, cuts=cuts,
                         continuity_score=continuity_score(cuts),
                         max_jump_limit=max_jump)
