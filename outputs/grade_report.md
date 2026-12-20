# GradeForge QC report - Neon Monsoon

- Scenes: 7  |  Runtime: 53s  |  Continuity score: **81.3/100** (max allowed jump 0.5)
- Guardrails: 4 flag(s), 5 clamp(s)
- Synthetic sample film: yes (original fictional scenes)

## Scenes

| Scene | Mood | Dur | Sat | Contrast | Vibrance | Flags |
|---|---|---:|---:|---:|---:|---|
| S01 | golden_hour | 6s | 1.15 | 1.02 | +0.30 | - |
| S02 | warm_romance | 8s | 1.08 | 0.96 | +0.18 | - |
| S03 | warm_romance | 7s | 1.08 | 0.97 | +0.18 | - |
| S04 | neon_cyberpunk | 9s | 1.08 | 1.23 | +0.14 | skin hue deviation 11 deg - saturation/vibrance capped to protect skin tones |
| S05 | cold_thriller | 8s | 0.86 | 1.18 | -0.03 | - |
| S06 | teal_orange_blockbuster | 5s | 1.11 | 1.15 | +0.19 | overexposed by +1.8 EV - gain pulled down, reshoot/regenerate advised; highlight clipping 18.0% - detail there cannot be recovered by a grade; mean luma 0.78 is very bright |
| S07 | teal_orange_blockbuster | 10s | 1.18 | 1.14 | +0.25 | - |

## Cuts (continuity)

| Cut | Jump before | Jump after | Verdict |
|---|---:|---:|---|
| S01 -> S02 | 0.198 | 0.198 | smooth already |
| S02 -> S03 | 0.120 | 0.118 | smooth already |
| S03 -> S04 | 0.520 | 0.486 | jarring - smoothed |
| S04 -> S05 | 0.556 | 0.428 | jarring - smoothed |
| S05 -> S06 | 0.775 | 0.500 | jarring - smoothed |
| S06 -> S07 | 0.393 | 0.305 | smooth already |

## ffmpeg filters

- `S01`: `lut3d=file='luts/s01_golden_hour.cube':interp=tetrahedral,eq=saturation=1.1500:contrast=1.0200,vibrance=intensity=0.3000`
- `S02`: `lut3d=file='luts/s02_warm_romance.cube':interp=tetrahedral,eq=saturation=1.0800:contrast=0.9600,vibrance=intensity=0.1800`
- `S03`: `lut3d=file='luts/s03_warm_romance.cube':interp=tetrahedral,eq=saturation=1.0804:contrast=0.9653,vibrance=intensity=0.1794`
- `S04`: `lut3d=file='luts/s04_neon_cyberpunk.cube':interp=tetrahedral,eq=saturation=1.0848:contrast=1.2322,vibrance=intensity=0.1390`
- `S05`: `lut3d=file='luts/s05_cold_thriller.cube':interp=tetrahedral,eq=saturation=0.8603:contrast=1.1753,vibrance=intensity=-0.0308`
- `S06`: `lut3d=file='luts/s06_teal_orange_blockbuster.cube':interp=tetrahedral,eq=saturation=1.1144:contrast=1.1472,vibrance=intensity=0.1924`
- `S07`: `lut3d=file='luts/s07_teal_orange_blockbuster.cube':interp=tetrahedral,eq=saturation=1.1800:contrast=1.1400,vibrance=intensity=0.2500`

> Honest scope: GradeForge compiles grades, .cube LUTs and ffmpeg filter strings from scene metadata; an ffmpeg/GPU backend applies them to footage. Mood presets are deterministic starting points, not a human colorist.
