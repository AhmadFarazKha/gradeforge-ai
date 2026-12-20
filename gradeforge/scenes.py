"""Scene-list input: parsing and strict validation.

Input JSON (a dict with ``scenes`` or a bare list)::

    {
      "title": "Neon Monsoon",
      "synthetic": true,
      "scenes": [
        {"id": "S01", "duration_s": 6.0, "mood": "golden_hour",
         "intent": "opening rooftop at dusk",
         "exposure_ev": 0.2, "white_balance_k": 5800,
         "mean_luma": 0.46, "highlight_clip_pct": 1.2,
         "shadow_clip_pct": 0.8, "skin_present": true,
         "skin_hue_deviation_deg": 4.0}
      ]
    }

Exposure / white-balance / clip figures are *estimates supplied upstream*
(e.g. by an AI-video generator's metadata or a frame analyser). GradeForge
never opens footage; it compiles the grade those estimates imply.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from .presets import resolve_mood


@dataclass
class Scene:
    id: str
    duration_s: float
    mood: str                 # canonical preset name
    intent: str = ""
    exposure_ev: float = 0.0          # + = overexposed, - = underexposed
    white_balance_k: float = 6500.0   # estimated scene illuminant
    mean_luma: float = 0.45
    highlight_clip_pct: float = 0.0
    shadow_clip_pct: float = 0.0
    skin_present: bool = False
    skin_hue_deviation_deg: float = 0.0


@dataclass
class Film:
    title: str
    scenes: list[Scene]
    synthetic: bool = False
    source: str = "scene-list-json"

    @property
    def total_duration_s(self) -> float:
        return round(sum(s.duration_s for s in self.scenes), 3)


def _num(raw: dict, key: str, default: float, scene_id: str) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"scene {scene_id}: {key} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"scene {scene_id}: {key} must be finite")
    return float(value)


def parse_film(data) -> Film:
    if isinstance(data, list):
        data = {"scenes": data}
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        raise ValueError("input must be a JSON object with a 'scenes' list "
                         "(or a bare list of scenes)")
    raw_scenes = data["scenes"]
    if not raw_scenes:
        raise ValueError("scene list is empty")
    scenes: list[Scene] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_scenes):
        if not isinstance(raw, dict):
            raise ValueError(f"scene #{i + 1} must be an object")
        sid = str(raw.get("id") or f"S{i + 1:02d}").strip()
        if not sid:
            raise ValueError(f"scene #{i + 1} has an empty id")
        if sid in seen:
            raise ValueError(f"duplicate scene id {sid!r}")
        seen.add(sid)
        if "mood" not in raw:
            raise ValueError(f"scene {sid}: missing 'mood'")
        mood = resolve_mood(raw["mood"]).name
        duration = _num(raw, "duration_s", 0.0, sid)
        if duration <= 0:
            raise ValueError(f"scene {sid}: duration_s must be > 0")
        scene = Scene(
            id=sid,
            duration_s=duration,
            mood=mood,
            intent=str(raw.get("intent", "")),
            exposure_ev=_num(raw, "exposure_ev", 0.0, sid),
            white_balance_k=_num(raw, "white_balance_k", 6500.0, sid),
            mean_luma=_num(raw, "mean_luma", 0.45, sid),
            highlight_clip_pct=_num(raw, "highlight_clip_pct", 0.0, sid),
            shadow_clip_pct=_num(raw, "shadow_clip_pct", 0.0, sid),
            skin_present=bool(raw.get("skin_present", False)),
            skin_hue_deviation_deg=_num(
                raw, "skin_hue_deviation_deg", 0.0, sid),
        )
        if not 1000.0 <= scene.white_balance_k <= 20000.0:
            raise ValueError(f"scene {sid}: white_balance_k out of range")
        if not 0.0 <= scene.mean_luma <= 1.0:
            raise ValueError(f"scene {sid}: mean_luma must be within 0..1")
        for key in ("highlight_clip_pct", "shadow_clip_pct"):
            if not 0.0 <= getattr(scene, key) <= 100.0:
                raise ValueError(f"scene {sid}: {key} must be within 0..100")
        scenes.append(scene)
    return Film(title=str(data.get("title", "Untitled film")),
                scenes=scenes,
                synthetic=bool(data.get("synthetic", False)),
                source=str(data.get("source", "scene-list-json")))


def load_film(path: str | Path) -> Film:
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON ({exc})") from exc
    return parse_film(data)
