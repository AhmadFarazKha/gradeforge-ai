"""Deterministic cinematic mood presets (ASC-CDL style lift/gamma/gain).

A preset is a *starting point* chosen by mood/intent, not a human colorist.
Values are deliberately moderate so the guardrails and the continuity
smoother have something sane to work with.

Parameter semantics (all applied per channel unless noted):
  lift     additive offset in the shadows            [-0.08, 0.08]
  gamma    midtone exponent divisor; >1 brightens    [0.70, 1.40]
  gain     multiplicative slope in the highlights     [0.75, 1.35]
  saturation  global saturation multiplier           [0.60, 1.60]
  contrast    slope around a 0.5 pivot                [0.80, 1.35]
  vibrance    saturation boost weighted to dull pixels [-0.50, 0.80]
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GradeParams:
    lift: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gamma: tuple[float, float, float] = (1.0, 1.0, 1.0)
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)
    saturation: float = 1.0
    contrast: float = 1.0
    vibrance: float = 0.0

    def vector(self) -> list[float]:
        return [*self.lift, *self.gamma, *self.gain,
                self.saturation, self.contrast, self.vibrance]

    @classmethod
    def from_vector(cls, v: list[float]) -> "GradeParams":
        if len(v) != 12:
            raise ValueError(f"grade vector needs 12 values, got {len(v)}")
        return cls(lift=(v[0], v[1], v[2]), gamma=(v[3], v[4], v[5]),
                   gain=(v[6], v[7], v[8]), saturation=v[9],
                   contrast=v[10], vibrance=v[11])

    def copy(self) -> "GradeParams":
        return GradeParams.from_vector(self.vector())

    def to_dict(self) -> dict:
        return {
            "lift": [round(x, 4) for x in self.lift],
            "gamma": [round(x, 4) for x in self.gamma],
            "gain": [round(x, 4) for x in self.gain],
            "saturation": round(self.saturation, 4),
            "contrast": round(self.contrast, 4),
            "vibrance": round(self.vibrance, 4),
        }


# Per-dimension normalisation scales for the continuity "jump" distance:
# a 0.10 lift shift is as jarring as a 0.30 gamma shift, etc.
VECTOR_SCALES = [0.10, 0.10, 0.10, 0.30, 0.30, 0.30,
                 0.30, 0.30, 0.30, 0.40, 0.30, 0.40]

# Hard guardrail ranges; anything outside is clamped and flagged.
PARAM_RANGES = {
    "lift": (-0.08, 0.08),
    "gamma": (0.70, 1.40),
    "gain": (0.75, 1.35),
    "saturation": (0.60, 1.60),
    "contrast": (0.80, 1.35),
    "vibrance": (-0.50, 0.80),
}


@dataclass(frozen=True)
class MoodPreset:
    name: str
    description: str
    params: GradeParams = field(default_factory=GradeParams)


PRESETS: dict[str, MoodPreset] = {
    "teal_orange_blockbuster": MoodPreset(
        "teal_orange_blockbuster",
        "Teal shadows, warm skin-friendly highlights, punchy contrast.",
        GradeParams(lift=(-0.015, 0.010, 0.025), gamma=(0.98, 1.00, 1.03),
                    gain=(1.10, 1.02, 0.92), saturation=1.18,
                    contrast=1.14, vibrance=0.25)),
    "warm_romance": MoodPreset(
        "warm_romance",
        "Soft warm glow, lifted shadows, gentle contrast for intimacy.",
        GradeParams(lift=(0.030, 0.015, -0.010), gamma=(1.08, 1.04, 0.98),
                    gain=(1.08, 1.00, 0.90), saturation=1.08,
                    contrast=0.96, vibrance=0.18)),
    "cold_thriller": MoodPreset(
        "cold_thriller",
        "Desaturated blue-green dread, crushed blacks, hard contrast.",
        GradeParams(lift=(-0.030, -0.010, 0.015), gamma=(0.94, 0.97, 1.02),
                    gain=(0.90, 0.98, 1.10), saturation=0.78,
                    contrast=1.18, vibrance=-0.10)),
    "neon_cyberpunk": MoodPreset(
        "neon_cyberpunk",
        "Magenta/cyan neon separation, saturated night-city energy.",
        GradeParams(lift=(0.035, -0.040, 0.060), gamma=(1.06, 0.92, 1.14),
                    gain=(1.20, 0.86, 1.28), saturation=1.42,
                    contrast=1.24, vibrance=0.55)),
    "golden_hour": MoodPreset(
        "golden_hour",
        "Amber highlights and honeyed mids for late-evening exteriors.",
        GradeParams(lift=(0.025, 0.010, -0.025), gamma=(1.10, 1.03, 0.94),
                    gain=(1.14, 1.02, 0.84), saturation=1.15,
                    contrast=1.02, vibrance=0.30)),
    "desaturated_noir": MoodPreset(
        "desaturated_noir",
        "Near-monochrome silver contrast for noir / flashback beats.",
        GradeParams(lift=(-0.020, -0.020, -0.015), gamma=(0.96, 0.96, 0.97),
                    gain=(1.04, 1.04, 1.03), saturation=0.45,
                    contrast=1.28, vibrance=-0.25)),
    "neutral_documentary": MoodPreset(
        "neutral_documentary",
        "Honest, near-identity grade for documentary / interview scenes.",
        GradeParams(lift=(0.0, 0.0, 0.0), gamma=(1.0, 1.0, 1.0),
                    gain=(1.0, 1.0, 1.0), saturation=1.02,
                    contrast=1.03, vibrance=0.05)),
}

# Friendly aliases a scene list might use.
ALIASES = {
    "teal-orange": "teal_orange_blockbuster",
    "teal_orange": "teal_orange_blockbuster",
    "blockbuster": "teal_orange_blockbuster",
    "romance": "warm_romance",
    "warm": "warm_romance",
    "thriller": "cold_thriller",
    "cold": "cold_thriller",
    "neon": "neon_cyberpunk",
    "cyberpunk": "neon_cyberpunk",
    "golden-hour": "golden_hour",
    "sunset": "golden_hour",
    "noir": "desaturated_noir",
    "neutral": "neutral_documentary",
    "documentary": "neutral_documentary",
}


def resolve_mood(mood: str) -> MoodPreset:
    key = str(mood).strip().lower().replace(" ", "_")
    key = ALIASES.get(key, key)
    if key not in PRESETS:
        raise ValueError(
            f"unknown mood {mood!r}; known moods: {sorted(PRESETS)}")
    return PRESETS[key]
