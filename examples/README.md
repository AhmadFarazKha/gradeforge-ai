# Examples

`neon_monsoon_scenes.json` is an **original fictional** 7-scene film
("Neon Monsoon", 53 s) written for this project — no real footage, person
or film is referenced. It is labelled `"synthetic": true` in the JSON and
in every report GradeForge produces from it.

Designed ground truth the compiler must catch:

| Scene | Mood | Designed condition |
|---|---|---|
| S01 | golden_hour | Clean opening |
| S02–S03 | warm_romance | Clean, gentle warmth |
| S04 | neon_cyberpunk | **Jarring cut** from S03 romance; skin hue deviation 11° so the skin guardrail caps saturation/vibrance |
| S05 | cold_thriller | Cold interrogation beat |
| S06 | teal_orange_blockbuster | **Overexposed by design**: +1.8 EV, 18% highlight clipping, mean luma 0.78 — must be flagged |
| S07 | teal_orange_blockbuster | Clean finale |

Regenerate it any time with:

```bash
python3 -m gradeforge sample --out-dir examples
python3 -m gradeforge compile --input examples/neon_monsoon_scenes.json --out-dir outputs
```
