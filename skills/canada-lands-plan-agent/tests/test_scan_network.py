"""Invented scan geometry. The published tests do not depend on any survey sheet."""
from math import cos, dist, radians, sin, sqrt
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
import pymupdf as pdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.drawing_features import inspect_page
from engine.scan_annotations import _centre, _match, _window, arm_text, end_text
from engine.scan_network import Arm, Edge, compare_arrows, network
sys.path.pop(0)


def layout(angle=0, move=0, arm_count=3, cap=True, weight=7, through=False, heavy=True):
    im = Image.new("L", (1320, 1200), 255)
    draw = ImageDraw.Draw(im)

    def rotate(x, y):
        a = radians(angle)
        return round(630+move+x*cos(a)-y*sin(a)), round(600+x*sin(a)+y*cos(a))

    span = 52
    for k in range(arm_count):
        a = radians(k*120)
        for sign in (-1, 1):
            h = span*sign/2
            draw.line([rotate(t*cos(a)-h*sin(a), t*sin(a)+h*cos(a))
                       for t in (span/sqrt(12), 440)], 0, 3)
    x = span/sqrt(12)

    def slant(d, h):
        a = radians(22)
        return rotate(x+d*cos(a)-h*sin(a), span/2+d*sin(a)+h*cos(a))

    p, q = slant(0, 0), slant(-18, span)
    if heavy:
        for a, b in [(0, 0), (-18, span)]:
            draw.line([slant(-465, b), slant(a+int(through)*90, b)], 0, 7)
        if cap:
            draw.line([p, q], 0, weight)
    return im, p, q


class Network(unittest.TestCase):
    def scan(self, **kw):
        image, p, q = layout(**kw)
        unchanged = image.tobytes()
        with patch("engine.scan_annotations._read", return_value=[]):
            out = network(image, 1)
        self.assertEqual(unchanged, image.tobytes())
        self.assertEqual(out["status"], "REVIEW_REQUIRED")
        return out["views"], p, q

    def test_rotated_translated_and_reverse_approaches(self):
        for angle in (0, 20, 35, 85, 112, 140, 185, 270, 320):
            with self.subTest(angle=angle):
                (view,), p, q = self.scan(angle=angle, move=80)
                self.assertEqual(len(view["arms"]), 3)
                end, = view["heavy_ends"]
                for actual, expected in zip(end["segment_pt"], (p, q)):
                    self.assertLess(dist(actual, expected), 3)
                self.assertIsNone(end["decimal_candidate"])

    def test_two_arms_insufficient(self):
        self.assertFalse(self.scan(arm_count=2)[0])

    def test_three_arms_do_not_imply_a_fourth_strip(self):
        (view,), _, _ = self.scan(heavy=False)
        self.assertFalse(view["heavy_ends"])

    def test_missing_thin_or_continuing_ends(self):
        for change in [dict(cap=False), dict(weight=2), dict(through=True)]:
            with self.subTest(change=change):
                (view,), _, _ = self.scan(**change)
                self.assertFalse(view["heavy_ends"])

    def test_competing_ends_are_withheld(self):
        with patch("engine.scan_network._ends", return_value=[None, None]):
            (view,), _, _ = self.scan()
            self.assertTrue(view["ambiguous_ends"])
            self.assertFalse(view["heavy_ends"])

    def test_no_ocr_preserves_geometry(self):
        im, p, _ = layout()
        with patch("engine.scan_annotations._read", side_effect=FileNotFoundError):
            out = network(im, 2)
        self.assertTrue(out["ocr_incomplete"])
        end, = out["views"][0]["heavy_ends"]
        self.assertLess(dist(end["segment_pt"][0], [v/2 for v in p]), 2)

    def test_opt_in_and_failure_visible(self):
        with pdf.open() as doc:
            page = doc.new_page()
            with patch("engine.scan_network.inspect_network", side_effect=ValueError) as fn:
                self.assertNotIn("network_review", inspect_page(page, False))
                fn.assert_not_called()
                item = inspect_page(page, False, junctions=True)
                self.assertIn("incomplete", item["notes"][-1])
                self.assertEqual(item["status"], "REVIEW_REQUIRED")

    def test_invalid_image_or_scale(self):
        for image, scale in [(Image.new("RGB", (8, 8)), 1), (Image.new("L", (8, 8)), 0)]:
            with self.assertRaises(ValueError):
                network(image, scale)


class Associations(unittest.TestCase):
    def setUp(self):
        self.pair = [[(10, 10), (290, 10)], [(10, 25), (290, 25)]]
        self.side = [(10, 40), (290, 40)]
        self.view = {"arms": [dict(sides_pt=self.pair)], "corners_pt": [(10, 10), (10, 25), (23, 17)]}
        self.review = {"views": [self.view]}
        self.node = {"corners_pt": [(8, 5), (10, 26), (0, 32)]}

    def compare(self, pairs, count=1):
        compare_arrows(self.review, dict(links=[dict(sides_pt=p) for p in pairs],
                                         junctions=[self.node]*count))
        return self.view["arms"][0].get("arrow_link")

    def test_shared_edge_is_insufficient(self):
        self.assertIsNone(self.compare([[self.pair[1], self.side]]))

    def test_reordered_edges_and_unique_middle_corner(self):
        self.assertEqual(self.compare([[self.pair[1], self.side],
                                       [p[::-1] for p in reversed(self.pair)]]), 1)
        self.assertEqual(self.view["nearby_arrow_junction"], dict(corner=1, junction=0))

    def test_duplicate_references_and_nearby_corners(self):
        self.assertIsNone(self.compare([self.pair, self.pair], count=2))
        self.assertNotIn("nearby_arrow_junction", self.view)

    def test_two_arms_cannot_use_one_link(self):
        self.view["arms"].append(dict(sides_pt=self.pair))
        self.assertIsNone(self.compare([self.pair]))
        self.assertNotIn("arrow_link", self.view["arms"][1])


class Labels(unittest.TestCase):
    def setUp(self):
        self.rows = [("12m R/W", 90, 250, 0, "caption"),
                     ("224° 51’ 32”", 85, 228, -42, "angle"),
                     ("126.35", 86, 249, 42, "run")]

    def test_aligned_stack_excludes_remote_tie_and_calculated_note(self):
        rows = self.rows+[("4.20", 90, 80, -45, "tie"), ("8.90 calc.", 91, 253, 45, "calc")]
        self.assertEqual(_match(rows, 50), dict(caption="caption", bearing="angle", distance="run"))

    def test_second_width_or_distance(self):
        self.assertIsNone(_match(self.rows+[self.rows[0]], 50))
        competing = _match(self.rows+[("29.83", 92, 257, 41, "tie")], 50)
        self.assertIsNone(competing["distance"])
        self.assertIsNone(competing["bearing"])

    def test_bad_sexagesimal_punctuation_low_confidence_and_blank(self):
        for observation, confidence in [("364° 11’ 06”", 95), ("99° 60’ 43”", 95),
                                        ("79° 01° 05”", 88), ("", 100), ("9° 00’ 31”", 15)]:
            rows = self.rows.copy()
            rows[1] = observation, confidence, 232, -42, "angle"
            self.assertIsNone(_match(rows, 50)["distance"])

    def test_nearby_plan_numbers_are_complete_and_remain_unassigned(self):
        im = Image.new("L", (700, 400), 255)
        arm = Arm(Edge((110, 160), (560, 160), 3), Edge((110, 210), (560, 210), 3), 50)
        good = ["Plan 000011 CLSR", "Plan 000 0012 LTO", "Plan 0000013 LTO", "Plan 0001 (C.L.S.R.)"]
        bad = ["Plan 00 0011 CLSR", "Plan 0-0012 LTO", "Plan 00001 / 00009 CLSR"]
        rows = [(text, 95, (300, 42+k*30, 485, 60+k*30)) for k, text in enumerate(good+bad)]
        rows.append(("Plan 0000014 LTO", 35, (300, 260, 485, 275)))
        with patch("engine.scan_annotations._read", return_value=rows):
            result = arm_text(im, arm, 1)
        self.assertEqual([r["text"] for r in result["nearby_references"]], good)
        self.assertIsNone(result["inline"])

    def test_deskew_maps_back_to_original_points(self):
        im = Image.new("L", (300, 300), 255)
        for vector, mid in [((.6, .8), 30), ((-.6, -.8), 72)]:
            _, transform = _window(im, (120, 130), vector, 30, 72, 25, 2)
            self.assertEqual(_centre(transform, mid, 25, 2), [60, 65])
            self.assertEqual(_centre(transform, mid+10, 25, 2), [63, 69])

    def test_closing_value_must_agree_at_two_scales_on_one_side(self):
        im = Image.new("L", (400, 400), 255)
        a, b = ("26.74", 93, 47, 9), ("26.71", 92, 47, 9)
        for data, expected in [([None, None, a, a], "26.74"), ([a, a, b, b], None),
                               ([None, None, a, b], None), ([None, b, None, None], None)]:
            with patch("engine.scan_annotations._single", side_effect=data):
                result = end_text(im, (50, 80), (140, 92), 7, 1)
            self.assertEqual(result and result["text"], expected)


if __name__ == "__main__":
    unittest.main()
