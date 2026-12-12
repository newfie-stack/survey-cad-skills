"""Fictional scan windows. Only drawn connectivity is tested, in image pixels."""
from pathlib import Path
import sys
import unittest

from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.strip_ends import inspect_strip_ends
sys.path.pop(0)


def scene(*, missing=None, extra=False, cross=False, continue_side=None, tips=(202, 180, 188)):
    image = Image.new("L", (310, 240), "white")
    pen = ImageDraw.Draw(image)
    corners = [(x, 38+39*i+round(x/5)) for i, x in enumerate(tips)]
    for i, p in enumerate(corners):
        pen.line([(0, 38+39*i), p], 0, 4)
        if i == continue_side:
            pen.line([p, (309, 38+39*i+62)], 0, 4)
    for j in (0, 1):
        if missing != j:
            pen.line(corners[j:j+2], 0, 4)
    if extra:
        pen.line([(0, 155), (157, 186)], 0, 4)
    if cross:
        # Cross both strips before their ends. Neither crossing is a terminus.
        pen.line([(110, 20), (110, 215)], 0, 3)
        pen.line([(135, 5), (165, 226)], 0, 3)
        pen.line([corners[1], (299, corners[1][1])], 0, 3)
    return image, corners


class StripEnds(unittest.TestCase):
    def check(self, image, expected=None):
        prior = image.tobytes()
        result = inspect_strip_ends(image)
        self.assertEqual(prior, image.tobytes())
        self.assertEqual("REVIEW_REQUIRED", result["status"])
        self.assertEqual("scan_pixels_only", result["basis"])
        if expected is None:
            self.assertIsNone(result["candidate"])
            return
        item = result["candidate"]
        self.assertIsNotNone(item, result)
        self.assertEqual(set(item), {"approach_y_px", "corners_px", "end_edges"})
        self.assertEqual([[0, 1], [1, 2]], item["end_edges"])
        self.assertEqual(len(item["corners_px"]), 3)
        for (x, y), (a, b) in zip(item["corners_px"], expected):
            self.assertAlmostEqual(a, x, delta=3)
            self.assertAlmostEqual(b, y, delta=3)

    def test_distinct_ends_share_exactly_one_corner(self):
        for tips in [(213, 198, 172), (192, 184, 204), (181, 181, 181)]:
            self.check(*scene(tips=tips))

    def test_crossings_before_the_end_and_branch_beyond(self):
        self.check(*scene(cross=True))

    def test_vertical_flip_changes_order(self):
        im, corners = scene()
        self.check(ImageOps.flip(im).convert('RGB'), [(x, im.height-1-y) for x, y in reversed(corners)])

    def test_three_lines_alone_do_not_imply_an_end(self):
        for j in (0, 1):
            self.check(scene(missing=j)[0])

    def test_continuation_blocks_a_false_stop(self):
        for j in (0, 1, 2):
            self.check(scene(continue_side=j)[0])

    def test_line_resuming_after_clear_space_needs_review(self):
        im, _ = scene(tips=(181, 181, 181))
        ImageDraw.Draw(im).line([(225, 83), (309, 100)], 0, 4)
        self.check(im)

    def test_competing_strip_pair_requires_review(self):
        self.check(scene(extra=True)[0])

    def test_empty_or_clipped_window(self):
        self.check(Image.new('L', (205, 130), 255))
        self.check(scene()[0].crop((0, 0, 180, 215)))

    def test_bad_format_and_dimensions(self):
        for image in (Image.new('L', (20, 80)), Image.new('RGBA', (120, 120)),
                      Image.new('L', (1601, 100))):
            with self.assertRaises(ValueError):
                inspect_strip_ends(image)
