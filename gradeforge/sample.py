"""Seeded original fictional sample film: "Neon Monsoon" (7 scenes).

Designed ground truth, labelled synthetic everywhere:
  * S03 warm_romance -> S04 neon_cyberpunk is a deliberately jarring cut
    the continuity smoother must tame.
  * S06 is deliberately overexposed (+1.8 EV, 18% highlight clipping)
    and must be flagged by the guardrails.
  * S04 has skin present with a large hue deviation, so the skin-tone
    guardrail must cap its neon saturation/vibrance.
No real footage, person or film is referenced.
"""
from __future__ import annotations

import json
from pathlib import Path

SAMPLE_FILM = {
    "title": "Neon Monsoon",
    "synthetic": True,
    "source": "gradeforge/sample.py - original fictional scene list",
    "scenes": [
        {"id": "S01", "duration_s": 6.0, "mood": "golden_hour",
         "intent": "Opening: courier on a rooftop at dusk, city waking up",
         "exposure_ev": 0.2, "white_balance_k": 5600, "mean_luma": 0.48,
         "highlight_clip_pct": 1.2, "shadow_clip_pct": 0.8,
         "skin_present": True, "skin_hue_deviation_deg": 3.0},
        {"id": "S02", "duration_s": 8.0, "mood": "warm_romance",
         "intent": "Tea stall meeting, first conversation, soft warmth",
         "exposure_ev": 0.0, "white_balance_k": 4800, "mean_luma": 0.44,
         "highlight_clip_pct": 0.5, "shadow_clip_pct": 1.0,
         "skin_present": True, "skin_hue_deviation_deg": 4.0},
        {"id": "S03", "duration_s": 7.0, "mood": "warm_romance",
         "intent": "Close two-shot, promise made before the rain",
         "exposure_ev": -0.2, "white_balance_k": 5000, "mean_luma": 0.42,
         "highlight_clip_pct": 0.4, "shadow_clip_pct": 1.4,
         "skin_present": True, "skin_hue_deviation_deg": 5.0},
        {"id": "S04", "duration_s": 9.0, "mood": "neon_cyberpunk",
         "intent": "JARRING CUT BY DESIGN: neon alley chase in the rain",
         "exposure_ev": 0.3, "white_balance_k": 7200, "mean_luma": 0.38,
         "highlight_clip_pct": 2.8, "shadow_clip_pct": 3.1,
         "skin_present": True, "skin_hue_deviation_deg": 11.0},
        {"id": "S05", "duration_s": 8.0, "mood": "cold_thriller",
         "intent": "Interrogation room, one bare bulb, dread",
         "exposure_ev": -0.4, "white_balance_k": 6800, "mean_luma": 0.30,
         "highlight_clip_pct": 0.9, "shadow_clip_pct": 4.2,
         "skin_present": True, "skin_hue_deviation_deg": 6.0},
        {"id": "S06", "duration_s": 5.0, "mood": "teal_orange_blockbuster",
         "intent": "OVEREXPOSED BY DESIGN: midday rooftop escape",
         "exposure_ev": 1.8, "white_balance_k": 5900, "mean_luma": 0.78,
         "highlight_clip_pct": 18.0, "shadow_clip_pct": 0.1,
         "skin_present": True, "skin_hue_deviation_deg": 7.0},
        {"id": "S07", "duration_s": 10.0, "mood": "teal_orange_blockbuster",
         "intent": "Finale: dawn chase resolves, teal/orange hero grade",
         "exposure_ev": 0.1, "white_balance_k": 6100, "mean_luma": 0.46,
         "highlight_clip_pct": 1.6, "shadow_clip_pct": 1.1,
         "skin_present": True, "skin_hue_deviation_deg": 3.0},
    ],
}


def generate_sample(out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "neon_monsoon_scenes.json"
    path.write_text(json.dumps(SAMPLE_FILM, indent=2) + "\n",
                    encoding="utf-8")
    return path
