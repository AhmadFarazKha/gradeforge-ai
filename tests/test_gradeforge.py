"""GradeForge AI tests - stdlib unittest, no external dependencies."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gradeforge.compiler import (MAX_JUMP, compile_film, continuity_score,
                                 jump, smooth_continuity)
from gradeforge.ffmpeg import (concat_manifest, filter_string,
                               lut_filename, manifest_dict, scene_command)
from gradeforge.lut import apply_cdl, apply_grade, parse_cube, render_cube
from gradeforge.presets import PRESETS, GradeParams, resolve_mood
from gradeforge.report import render_json, render_markdown, report_dict
from gradeforge.sample import SAMPLE_FILM, generate_sample
from gradeforge.scenes import load_film, parse_film


def film_of(*scenes):
    return parse_film({"title": "T", "scenes": list(scenes)})


def scene(sid="S01", mood="golden_hour", **kw):
    base = {"id": sid, "duration_s": 5.0, "mood": mood}
    base.update(kw)
    return base


class TestPresets(unittest.TestCase):
    def test_seven_presets_exist(self):
        self.assertEqual(len(PRESETS), 7)

    def test_required_moods_present(self):
        for mood in ("teal_orange_blockbuster", "warm_romance",
                     "cold_thriller", "neon_cyberpunk", "golden_hour"):
            self.assertIn(mood, PRESETS)

    def test_aliases_resolve(self):
        self.assertEqual(resolve_mood("neon").name, "neon_cyberpunk")
        self.assertEqual(resolve_mood("Teal-Orange").name,
                         "teal_orange_blockbuster")
        self.assertEqual(resolve_mood("sunset").name, "golden_hour")

    def test_unknown_mood_raises(self):
        with self.assertRaises(ValueError):
            resolve_mood("sepia_dream")

    def test_neutral_preset_is_near_identity(self):
        p = PRESETS["neutral_documentary"].params
        self.assertEqual(p.lift, (0.0, 0.0, 0.0))
        self.assertEqual(p.gain, (1.0, 1.0, 1.0))

    def test_vector_round_trip(self):
        p = PRESETS["neon_cyberpunk"].params
        self.assertEqual(GradeParams.from_vector(p.vector()).vector(),
                         p.vector())

    def test_vector_wrong_length_raises(self):
        with self.assertRaises(ValueError):
            GradeParams.from_vector([1.0, 2.0])


class TestSceneParsing(unittest.TestCase):
    def test_sample_film_parses(self):
        film = parse_film(SAMPLE_FILM)
        self.assertEqual(len(film.scenes), 7)
        self.assertEqual(film.total_duration_s, 53.0)
        self.assertTrue(film.synthetic)

    def test_bare_list_accepted(self):
        film = parse_film([scene()])
        self.assertEqual(len(film.scenes), 1)

    def test_defaults_applied(self):
        s = parse_film([scene()]).scenes[0]
        self.assertEqual(s.white_balance_k, 6500.0)
        self.assertEqual(s.exposure_ev, 0.0)

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            film_of(scene("S01"), scene("S01", mood="cold_thriller"))

    def test_missing_mood_rejected(self):
        with self.assertRaises(ValueError):
            parse_film([{"id": "S01", "duration_s": 5}])

    def test_zero_duration_rejected(self):
        with self.assertRaises(ValueError):
            parse_film([scene(duration_s=0)])

    def test_empty_scene_list_rejected(self):
        with self.assertRaises(ValueError):
            parse_film({"scenes": []})

    def test_non_finite_rejected(self):
        with self.assertRaises(ValueError):
            parse_film([scene(exposure_ev=float("inf"))])

    def test_luma_range_checked(self):
        with self.assertRaises(ValueError):
            parse_film([scene(mean_luma=1.5)])

    def test_clip_range_checked(self):
        with self.assertRaises(ValueError):
            parse_film([scene(highlight_clip_pct=120)])

    def test_load_film_from_disk_and_bad_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = generate_sample(tmp)
            self.assertEqual(len(load_film(good).scenes), 7)
            bad = Path(tmp) / "bad.json"
            bad.write_text("{nope", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_film(bad)


class TestCompiler(unittest.TestCase):
    def setUp(self):
        self.result = compile_film(parse_film(SAMPLE_FILM))

    def test_all_scenes_graded(self):
        self.assertEqual(len(self.result.grades), 7)
        self.assertEqual(len(self.result.cuts), 6)

    def test_designed_jarring_cut_detected_and_smoothed(self):
        cut = next(c for c in self.result.cuts
                   if c.from_id == "S03" and c.to_id == "S04")
        self.assertTrue(cut.jarring_before)
        self.assertGreater(cut.jump_before, MAX_JUMP)
        self.assertLessEqual(cut.jump_after, MAX_JUMP + 1e-6)

    def test_no_cut_exceeds_limit_after_smoothing(self):
        for cut in self.result.cuts:
            self.assertLessEqual(cut.jump_after, MAX_JUMP + 1e-6)

    def test_max_jump_reduced(self):
        before = max(c.jump_before for c in self.result.cuts)
        after = max(c.jump_after for c in self.result.cuts)
        self.assertLess(after, before)

    def test_overexposed_scene_flagged(self):
        s06 = self.result.grades[5]
        self.assertTrue(any("overexposed" in f for f in s06.flags))
        self.assertTrue(any("highlight clipping" in f for f in s06.flags))

    def test_overexposure_pulls_gain_down(self):
        s06 = self.result.grades[5]
        preset_gain = PRESETS["teal_orange_blockbuster"].params.gain
        self.assertLess(s06.guarded.gain[0], preset_gain[0])

    def test_skin_guardrail_caps_neon(self):
        s04 = self.result.grades[3]
        self.assertLessEqual(s04.guarded.saturation, 1.10)
        self.assertLessEqual(s04.guarded.vibrance, 0.15)
        self.assertTrue(any("skin" in f for f in s04.flags))

    def test_clean_scenes_have_no_flags(self):
        self.assertEqual(self.result.grades[0].flags, [])
        self.assertEqual(self.result.grades[6].flags, [])

    def test_continuity_score_in_range(self):
        self.assertGreaterEqual(self.result.continuity_score, 0)
        self.assertLessEqual(self.result.continuity_score, 100)

    def test_single_scene_scores_100(self):
        result = compile_film(film_of(scene()))
        self.assertEqual(result.continuity_score, 100.0)
        self.assertEqual(result.cuts, [])

    def test_identical_moods_have_small_jump(self):
        result = compile_film(film_of(
            scene("S01", "warm_romance"), scene("S02", "warm_romance")))
        self.assertLess(result.cuts[0].jump_before, 0.05)

    def test_underexposure_flagged_and_lifted(self):
        result = compile_film(film_of(
            scene(exposure_ev=-1.6, mood="cold_thriller")))
        grade = result.grades[0]
        self.assertTrue(any("underexposed" in f for f in grade.flags))
        self.assertGreater(grade.guarded.gain[1],
                           PRESETS["cold_thriller"].params.gain[1])

    def test_warm_white_balance_boosts_blue_gain(self):
        warm = compile_film(film_of(scene(white_balance_k=3200))).grades[0]
        neutral = compile_film(film_of(scene(white_balance_k=6500))).grades[0]
        self.assertGreater(warm.guarded.gain[2], neutral.guarded.gain[2])
        self.assertLess(warm.guarded.gain[0], neutral.guarded.gain[0])

    def test_jump_of_identical_grades_is_zero(self):
        p = PRESETS["golden_hour"].params
        self.assertEqual(jump(p, p.copy()), 0.0)

    def test_jump_is_symmetric(self):
        a = PRESETS["warm_romance"].params
        b = PRESETS["neon_cyberpunk"].params
        self.assertAlmostEqual(jump(a, b), jump(b, a))

    def test_smoothing_preserves_mood_direction(self):
        # Neon scene must stay more saturated than the romance scene.
        grades = self.result.grades
        self.assertGreater(grades[3].final.saturation,
                           grades[2].final.saturation)

    def test_smoothing_single_and_empty(self):
        p = PRESETS["golden_hour"].params
        self.assertEqual(len(smooth_continuity([p])), 1)
        self.assertEqual(smooth_continuity([]), [])

    def test_continuity_score_empty_cuts(self):
        self.assertEqual(continuity_score([]), 100.0)

    def test_deterministic_compile(self):
        again = compile_film(parse_film(SAMPLE_FILM))
        self.assertEqual(
            [g.final.to_dict() for g in again.grades],
            [g.final.to_dict() for g in self.result.grades])


class TestLut(unittest.TestCase):
    def setUp(self):
        self.params = PRESETS["teal_orange_blockbuster"].params

    def test_identity_grade_is_identity(self):
        identity = GradeParams()
        self.assertEqual(apply_grade((0.2, 0.5, 0.8), identity),
                         (0.2, 0.5, 0.8))

    def test_apply_grade_clamps_to_unit_range(self):
        wild = GradeParams(lift=(0.08, 0.08, 0.08), gain=(1.35, 1.35, 1.35),
                           saturation=1.6, contrast=1.35, vibrance=0.8)
        for value in apply_grade((0.95, 0.05, 0.5), wild):
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)

    def test_warm_grade_warms_neutral_grey(self):
        r, g, b = apply_grade((0.5, 0.5, 0.5),
                              PRESETS["golden_hour"].params)
        self.assertGreater(r, b)

    def test_cold_grade_cools_neutral_grey(self):
        r, g, b = apply_grade((0.5, 0.5, 0.5),
                              PRESETS["cold_thriller"].params)
        self.assertGreater(b, r)

    def test_desaturation_moves_toward_grey(self):
        colour = (0.9, 0.1, 0.1)
        out = apply_grade(colour, PRESETS["desaturated_noir"].params)
        self.assertLess(max(out) - min(out), max(colour) - min(colour))

    def test_cube_header_and_size(self):
        text = render_cube(self.params, size=17, title="T")
        self.assertIn("LUT_3D_SIZE 17", text)
        self.assertIn('TITLE "T"', text)
        size, entries = parse_cube(text)
        self.assertEqual(size, 17)
        self.assertEqual(len(entries), 17 ** 3)

    def test_cube_33_size(self):
        size, entries = parse_cube(render_cube(self.params, size=33))
        self.assertEqual(len(entries), 33 ** 3)

    def test_cube_entries_match_cdl_maths(self):
        size, entries = parse_cube(render_cube(self.params, size=5))
        # Entry order: red fastest. Index of (r=1,g=0,b=0) is 4 at size 5.
        expected = apply_cdl((1.0, 0.0, 0.0), self.params)
        for got, want in zip(entries[4], expected):
            self.assertAlmostEqual(got, want, places=5)
        # First entry is black through the CDL (lift visible).
        expected_black = apply_cdl((0.0, 0.0, 0.0), self.params)
        for got, want in zip(entries[0], expected_black):
            self.assertAlmostEqual(got, want, places=5)

    def test_cube_invalid_size_raises(self):
        with self.assertRaises(ValueError):
            render_cube(self.params, size=1)


class TestFfmpegAndReport(unittest.TestCase):
    def setUp(self):
        self.result = compile_film(parse_film(SAMPLE_FILM))

    def test_filter_string_shape(self):
        f = filter_string(self.result.grades[0])
        self.assertIn("lut3d=file='luts/s01_golden_hour.cube'", f)
        self.assertIn("interp=tetrahedral", f)
        self.assertIn("eq=saturation=", f)
        self.assertIn("vibrance=intensity=", f)

    def test_lut_filename(self):
        self.assertEqual(lut_filename(self.result.grades[3]),
                         "s04_neon_cyberpunk.cube")

    def test_scene_command(self):
        cmd = scene_command(self.result.grades[0])
        self.assertTrue(cmd.startswith("ffmpeg -i s01_input.mp4"))
        self.assertIn("s01_graded.mp4", cmd)

    def test_concat_manifest_order(self):
        text = concat_manifest(self.result)
        positions = [text.index(f"s0{i}_graded.mp4") for i in range(1, 8)]
        self.assertEqual(positions, sorted(positions))

    def test_manifest_dict(self):
        manifest = manifest_dict(self.result)
        self.assertEqual(len(manifest["scenes"]), 7)
        self.assertEqual(manifest["total_duration_s"], 53.0)

    def test_report_json_round_trip(self):
        data = json.loads(render_json(self.result))
        self.assertEqual(data["scene_count"], 7)
        self.assertEqual(data["cuts"][2]["from"], "S03")
        self.assertTrue(data["cuts"][2]["jarring_before"])

    def test_report_markdown_content(self):
        md = render_markdown(self.result)
        self.assertIn("Continuity score", md)
        self.assertIn("S03 -> S04", md)
        self.assertIn("not a human colorist", md)

    def test_report_dict_honest_scope(self):
        self.assertIn("ffmpeg", report_dict(self.result)["honest_scope"])


if __name__ == "__main__":
    unittest.main()
