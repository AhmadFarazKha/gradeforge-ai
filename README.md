# GradeForge AI

**Cinematic color-grade compiler for AI-generated video** — pure Python standard library, zero runtime dependencies, Python 3.10+.

GradeForge AI takes a scene list for an AI-generated film — scene id, duration, mood/intent (teal-orange blockbuster, warm romance, cold thriller, neon cyberpunk, golden hour, desaturated noir, neutral documentary) plus per-scene exposure and white-balance estimates — and compiles a complete, continuity-checked color grade: per-scene lift/gamma/gain + saturation/contrast/vibrance parameters, continuity smoothing across every cut, skin-tone and exposure guardrails, a real `.cube` 3D LUT per scene, ready-to-run ffmpeg `lut3d` + `eq` + `vibrance` filter strings with a concat manifest, and a QC report (JSON + Markdown) with a 0–100 continuity score.

> **Honest scope:** GradeForge *compiles* the grade; it does not render footage. An ffmpeg/GPU backend applies the generated LUTs and filters to your clips (the demo verifies a generated LUT really renders through ffmpeg). Mood presets are deterministic starting points, not a human colorist — they give every AI-generated scene a consistent, defensible grade that a colorist can then refine. The bundled sample film is an original fictional scene list, labelled synthetic everywhere it appears.

> Built by **Ahmad Faraz Khan**, Senior Full-Stack AI Engineer, based in Islamabad, Pakistan, working with teams in Rawalpindi, across Pakistan, and remote worldwide.

![Continuity across cuts, before vs after smoothing](outputs/continuity_chart.png)

![Per-scene grade swatches](outputs/grade_swatches.png)

![CLI output](outputs/cli_output.png)

## The problem

AI video generators produce scenes one clip at a time, and every clip arrives with its own exposure, white balance and colour mood. Stitched together, the film strobes: a warm romantic close-up cuts to a magenta neon alley, then to a blown-out rooftop. Most local AI-video portfolio projects stop at generating clips and never touch this post-production layer. The useful engineering is a *compiler* for the grade: mood intent in, mathematically consistent per-scene parameters out, with the jump across every cut measured and limited, skin tones protected, and broken scenes (overexposure, clipping) flagged instead of silently graded over. GradeForge is that layer, implemented transparently so every preset, clamp and smoothing step can be read, tested and tuned.

- **Mood presets, not random filters** — seven deterministic cinematic looks in ASC-CDL style lift/gamma/gain, each documented in `gradeforge/presets.py`.
- **Continuity smoothing** — the parameter distance ("jump") across each cut is measured in a normalised 12-dimension space; neighbours are pulled toward each other iteratively until no cut exceeds the 0.50 limit, so mood direction survives but the slam does not.
- **Guardrails that speak up** — exposure/white-balance correction, hard parameter clamps, skin-tone saturation caps when skin hue already deviates, and explicit flags for overexposure and highlight/shadow clipping. Nothing is silently changed; every clamp is recorded.
- **Real deliverables** — `.cube` 3D LUTs (17³ by default, 33³ on request) with the lift/gamma/gain baked mathematically, ffmpeg filter strings carrying saturation/contrast/vibrance, a concat manifest, and JSON + Markdown QC reports.
- **Zero dependencies** — the maths is `math.sqrt` and a power curve. It runs anywhere Python runs, in front of any ffmpeg/GPU render farm.

## Features

| Area | What it does |
|---|---|
| Input | JSON scene list: `id`, `duration_s`, `mood`, `intent`, `exposure_ev`, `white_balance_k`, `mean_luma`, clip percentages, skin presence/hue deviation; strict validation with clear errors |
| Mood presets | `teal_orange_blockbuster`, `warm_romance`, `cold_thriller`, `neon_cyberpunk`, `golden_hour`, `desaturated_noir`, `neutral_documentary` (+ friendly aliases) |
| Corrections | Half-strength exposure compensation via gain (`2^(-0.5·EV)`), gentle white-balance gain nudge toward 6500 K |
| Guardrails | Parameter range clamps; skin saturation/vibrance caps (hard cap at ≥8° hue deviation); over/underexposure, clipping and extreme-luma flags |
| Continuity | Normalised jump per cut before/after, iterative neighbour smoothing to the 0.50 limit, continuity score 0–100 |
| LUTs | Adobe `.cube` 3D LUT per scene (lift/gamma/gain baked; red-fastest ordering; parse-back verified in tests) |
| ffmpeg | `lut3d=...:interp=tetrahedral,eq=saturation=...:contrast=...,vibrance=intensity=...` per scene + `ffmpeg_manifest.json` + `concat.txt` |
| Reports | `grade_report.json` (full parameters before/after, flags, clamps, cuts) + `grade_report.md` |
| CLI | `gradeforge compile` and `gradeforge sample`; exit 0 compiled, 2 input error |
| Demo | Fictional 7-scene film with designed jarring cut + overexposed scene, continuity chart, grade swatches, CLI screenshot, measured numbers, ffmpeg render check |

### Guardrail ranges

| Parameter | Safe range | Parameter | Safe range |
|---|---:|---|---:|
| lift (per channel) | −0.08 … 0.08 | saturation | 0.60 … 1.60 |
| gamma (per channel) | 0.70 … 1.40 | contrast | 0.80 … 1.35 |
| gain (per channel) | 0.75 … 1.35 | vibrance | −0.50 … 0.80 |

Skin guardrail: with skin present, saturation ≤ 1.25 and vibrance ≤ 0.35; if skin hue deviation ≥ 8°, saturation ≤ 1.10 and vibrance ≤ 0.15, with a flag.

## Architecture

```mermaid
flowchart TD
    A["AI video generator / editor<br/>scene list + exposure/WB estimates"] --> B["Scene list JSON<br/>id · duration · mood · intent"]
    B --> C["Validation<br/>ids · ranges · finite values"]
    C --> D["Mood preset<br/>lift/gamma/gain + sat/contrast/vibrance"]
    D --> E["Corrections<br/>exposure EV · white balance"]
    E --> F["Guardrails<br/>clamps · skin caps · clipping flags"]
    F --> G["Continuity smoothing<br/>limit jump across every cut"]
    G --> H[".cube 3D LUT per scene"]
    G --> I["ffmpeg lut3d + eq + vibrance<br/>+ concat manifest"]
    G --> J["QC report JSON + Markdown<br/>continuity score 0-100"]
```

## Measured results (bundled fictional sample)

Sample: original fictional 7-scene film "Neon Monsoon" (53 s) from `gradeforge/sample.py`, with designed ground truth — a jarring warm-romance → neon-cyberpunk cut, an overexposed rooftop scene (+1.8 EV, 18% highlight clipping), and a neon scene with 11° skin-hue deviation. Numbers below are from `outputs/measured.json`, produced by `scripts/run_demo.py`, and reproduce exactly.

**Continuity score 81.3/100 · 3 jarring cuts smoothed · worst jump 0.775 → 0.500**

| Cut | Jump before | Jump after | Verdict |
|---|---:|---:|---|
| S01 golden_hour → S02 warm_romance | 0.198 | 0.198 | smooth already |
| S02 → S03 warm_romance | 0.120 | 0.118 | smooth already |
| S03 warm_romance → S04 neon_cyberpunk | 0.520 | 0.486 | jarring — smoothed |
| S04 neon_cyberpunk → S05 cold_thriller | 0.556 | 0.428 | jarring — smoothed |
| S05 cold_thriller → S06 teal_orange | 0.775 | 0.500 | jarring — smoothed |
| S06 → S07 teal_orange_blockbuster | 0.393 | 0.305 | smooth already |

| Metric | Measured |
|---|---|
| Guardrails | 4 flags (skin-hue cap on S04; overexposure + highlight clipping + bright luma on S06), 5 clamps |
| Skin protection | S04 neon saturation capped 1.42 → 1.10, vibrance 0.55 → 0.15 before smoothing |
| LUTs | 7 × `.cube`, 17³ = 4,913 entries each, 930,002 bytes total |
| ffmpeg verification | Generated S04 LUT + filter string rendered through real ffmpeg (`lut3d` tetrahedral + `eq` + `vibrance`) — pass |
| Compile runtime (7 scenes incl. LUT writing) | ~150 ms (exact value in `measured.json`) |
| Runtime dependencies | 0 |
| Tests | 54 passing (`python -m unittest discover -s tests`) |

On data where the ground truth is designed in, the compiler catches exactly the intended problems: every jarring cut is brought to the limit, the overexposed scene is flagged rather than hidden, and clean scenes pass with no flags.

## Setup

Requires Python 3.10+. The package itself has **zero runtime dependencies**; `Pillow` is only needed to regenerate the demo charts/CLI image, and `ffmpeg` only to apply grades to footage.

### Linux / macOS

```bash
git clone https://github.com/AhmadFarazKha/gradeforge-ai.git
cd gradeforge-ai
python3 -m gradeforge compile --input examples/neon_monsoon_scenes.json --out-dir outputs
```

### Windows (PowerShell)

```powershell
git clone https://github.com/AhmadFarazKha/gradeforge-ai.git
cd gradeforge-ai
py -m gradeforge compile --input examples\neon_monsoon_scenes.json --out-dir outputs
```

### Demo images + measured numbers (optional)

```bash
pip install Pillow   # demo only, not a runtime dependency
python3 scripts/run_demo.py
```

Windows PowerShell: `py -m pip install Pillow` then `py scripts\run_demo.py`.

### Tests

```bash
python3 -m unittest discover -s tests -v
```

## Usage

```bash
# Compile a scene list into LUTs, ffmpeg filters and a QC report
python3 -m gradeforge compile --input my_film_scenes.json --out-dir outputs

# Bigger LUTs, stricter continuity
python3 -m gradeforge compile --input my_film_scenes.json --lut-size 33 --max-jump 0.4

# Regenerate the bundled fictional example
python3 -m gradeforge sample --out-dir examples
```

Then grade each clip with the generated filter (see `outputs/ffmpeg_manifest.json` for every scene's command) and join:

```bash
ffmpeg -i s01_input.mp4 -vf "lut3d=file='luts/s01_golden_hour.cube':interp=tetrahedral,eq=saturation=1.1500:contrast=1.0200,vibrance=intensity=0.3000" -c:a copy s01_graded.mp4
ffmpeg -f concat -safe 0 -i concat.txt -c copy final.mp4
```

Input format:

```json
{
  "title": "My AI short film",
  "scenes": [
    {"id": "S01", "duration_s": 6.0, "mood": "golden_hour",
     "intent": "opening rooftop at dusk",
     "exposure_ev": 0.2, "white_balance_k": 5600, "mean_luma": 0.48,
     "highlight_clip_pct": 1.2, "shadow_clip_pct": 0.8,
     "skin_present": true, "skin_hue_deviation_deg": 3.0}
  ]
}
```

Library use:

```python
from gradeforge import load_film, compile_film, render_cube

result = compile_film(load_film("my_film_scenes.json"))
print(result.continuity_score, result.flag_count)
for grade in result.grades:
    print(grade.scene.id, grade.final.to_dict(), grade.flags)
lut_text = render_cube(result.grades[0].final, size=33)
```

## Project structure

```
gradeforge-ai/
├── gradeforge/        # package: presets, scenes, compiler, lut, ffmpeg, report, sample, cli
├── tests/             # 54 stdlib unittest tests (presets, validation, smoothing, LUT maths, ffmpeg)
├── examples/          # fictional 7-scene film + notes
├── scripts/run_demo.py
├── outputs/           # QC report JSON/MD, manifest, concat, LUTs, charts, CLI shot, measured.json
├── pyproject.toml
└── README.md
```

## Limitations (read this)

- **Compiler, not renderer.** GradeForge never opens footage. Exposure/white-balance/clip figures are estimates supplied upstream; garbage estimates in = a confidently wrong grade out. The QC report surfaces every flag so weak input is visible.
- **Presets are starting points, not a colorist.** Seven deterministic moods cannot replace shot-by-shot human judgement, secondary corrections, qualifiers or power windows. They exist to make AI-generated scenes consistent and reviewable fast.
- **Continuity smoothing trades mood for smoothness.** Pulling neighbours together necessarily dilutes extreme looks near a cut; `--max-jump` lets you choose the trade-off, and parameters before smoothing are kept in the report.
- **Clipped detail is gone.** Highlight/shadow clipping is flagged, not recovered — no LUT can invent detail the generator never produced.
- **LUT/eq split.** The `.cube` bakes lift/gamma/gain only; saturation/contrast/vibrance live in the ffmpeg `eq`/`vibrance` filters so they stay tweakable. Using the LUT alone in another tool gives a partial grade — use the full filter string.
- **Fictional demo data.** The sample proves the compiler logic against designed ground truth; it says nothing about any particular video generator's output quality.

## Roadmap

- Frame-analyser adapter that estimates exposure/WB/clipping from real clips (ffmpeg signalstats) to feed the scene list automatically
- Per-scene animated grade ramps (parameter keyframes across a scene, not just per-cut steps)
- Show-LUT / OCIO config export for DaVinci Resolve and Premiere pipelines
- Reference-still matching: derive a preset from a target still's colour statistics
- HTML QC report with before/after swatch strips per scene

## Credits and licenses

- Sample film "Neon Monsoon" is an original fictional scene list written for this project (`gradeforge/sample.py`); no real footage, person or film is used anywhere.
- Lift/gamma/gain follows the ASC CDL (American Society of Cinematographers Color Decision List) convention; `.cube` is Adobe's LUT format. No third-party LUTs or presets are bundled.
- Demo charts and CLI image rendered with [Pillow](https://python-pillow.org) (HPND license); not a runtime dependency. ffmpeg filter names (`lut3d`, `eq`, `vibrance`) refer to the FFmpeg project (LGPL/GPL); ffmpeg itself is not bundled.
- This project is released under the MIT License — see [LICENSE](LICENSE).

## Author

**Ahmad Faraz Khan** — Senior Full-Stack AI Engineer specialising in generative AI, AI video generation pipelines, computer vision, and LLM/RAG systems. Based in Islamabad, Pakistan, collaborating with teams in Rawalpindi and across Pakistan, and open to remote roles worldwide.

GitHub: https://github.com/AhmadFarazKha/gradeforge-ai
