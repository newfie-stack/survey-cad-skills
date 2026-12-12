"""Synthetic-only tests. No asset, label or coordinate from a real case is required."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import pymupdf as pdf
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.drawing_features import inspect_drawing, ring_groups
from engine.feature_geometry import polygon
sys.path.pop(0)


def scene(c, *, scale=1, offset=40, hatch=True, contact=False, name="Log Deck",
          width=3, dimensions="16 x 48", y=None, thin=False, dashed=False):
    c.saveState()
    c.translate(offset, 80)
    c.scale(scale, scale)
    c.setLineWidth(.7 if thin else width)
    if dashed:
        c.setDash([3, 4])
    c.rect(0, 80, 176, 128)
    c.setDash([])
    c.setLineWidth(.7)
    base = y if y is not None else (48 if contact else 20)
    c.rect(42, base, 96, 32)
    if hatch:
        for x in range(46, 138, 6):
            c.line(x, base, x, base+32)
    c.setFont("Helvetica", 8)
    if name:
        c.drawString(52, base-11, dimensions + " " + name)
    c.restoreState()


class DrawingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fiction.pdf"
        self.c = Canvas(str(self.path), pagesize=(850, 680), invariant=True)

    def finish(self, ocr=False):
        self.c.save()
        original = hashlib.sha256(self.path.read_bytes()).digest()
        result = inspect_drawing(self.path, ocr=ocr)
        self.assertEqual(original, hashlib.sha256(self.path.read_bytes()).digest())
        self.assertEqual(result["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
        self.assertTrue(all(p["status"] == "REVIEW_REQUIRED" for p in result["pages"]))
        json.dumps(result, allow_nan=False)
        return result["pages"]

    def test_two_scaled_views_and_text_row_are_not_three_outlines(self):
        scene(self.c)
        scene(self.c, scale=2, offset=354)
        self.c.drawString(20, 600, "Log Deck 0.0768 ha")
        sheet, = self.finish()
        self.assertEqual(len(sheet["activities"]), 2)
        self.assertEqual(len(sheet["hatched_outlines"]), 2)
        self.assertEqual(sheet["repeat_candidates"], [{"indices": [0, 1], "scale_ratio": 2}])
        self.assertEqual(sum(l["kind"] == "area_row" for l in sheet["labels"]), 1)
        for cand in sheet["activities"]:
            self.assertEqual(cand["relationship"], "outside")
            self.assertGreaterEqual(cand["outline"]["hatch_strokes"], 10)

    def test_workspace_on_common_edge_without_hatching(self):
        scene(self.c, hatch=False, contact=True, name="Temporary Workspace")
        self.c.drawString(42, 550, "Workspace 0.050 ha 0.0268 ha 0.0768 ha")
        sheet, = self.finish()
        act, = sheet["activities"]
        self.assertEqual(act["relationship"], "contact_or_rounding")
        self.assertEqual(act["outline"]["hatch_strokes"], 0)
        row, = [l for l in sheet["labels"] if l["kind"] == "area_row"]
        self.assertEqual(row["hectares"], ["0.050", "0.0268", "0.0768"])

    def test_internal_and_straddling_are_not_exterior(self):
        for y in (64, 110):
            scene(self.c, y=y)
            self.c.showPage()
        for page in self.finish():
            act, = page["activities"]
            self.assertEqual(act["relationship"], "overlap_or_inside")

    def test_unsupported_weight_aspect_or_dashes(self):
        for kw in (dict(thin=True), dict(dashed=True), dict(dimensions="20 x 20")):
            scene(self.c, **kw)
            self.c.showPage()
        for page in self.finish():
            self.assertEqual(page["activities"], [])

    def test_unnamed_hatch_and_remote_table_do_not_classify(self):
        scene(self.c, name="")
        self.c.drawString(515, 550, "16 x 48 Log Deck")
        sheet, = self.finish()
        self.assertEqual(len(sheet["hatched_outlines"]), 1)
        self.assertFalse(sheet["activities"])

    def test_regular_linework_inside_frame_is_not_hatching(self):
        self.c.rect(10, 10, 820, 654)
        self.c.drawString(20, 640, "Title")
        for x in range(50, 800, 10):
            self.c.line(x, 110, x, 470)
        self.assertFalse(self.finish()[0]["hatched_outlines"])

    def test_two_equal_views_cannot_establish_duplicate(self):
        scene(self.c)
        scene(self.c, offset=389)
        page, = self.finish()
        self.assertEqual(len(page["activities"]), 2)
        self.assertFalse(page["repeat_candidates"])

    def test_two_names_near_one_outline_defer(self):
        scene(self.c)
        self.c.drawString(96, 68, "16 x 48 TWS")
        self.assertFalse(self.finish()[0]["activities"])

    def test_mixed_footer_does_not_remove_map(self):
        for x in (620, 80):
            scene(self.c)
            self.c.drawInlineImage(Image.new("RGB", (30, 30), "white"), x, 92, 72, 48)
            self.c.showPage()
        clear, masked = self.finish()
        self.assertEqual(clear["mode"], "mixed")
        self.assertEqual(len(clear["activities"]), 1)
        self.assertFalse(masked["activities"])

    def test_reference_placeholders_and_records_stay_separate(self):
        self.c.drawString(40, 515, "PLAN _____ CLSR")
        self.c.drawString(50, 450, "Plan 00000 CLSR")
        self.c.drawString(50, 418, "Plan 00001 LTO")
        self.c.drawString(50, 358, "15.00 P/L R/W")
        self.c.drawString(50, 286, "20.00 Road Allowance")
        ls = self.finish()[0]["labels"]
        self.assertCountEqual([l["kind"] for l in ls],
                              ["blank_reference", "record_text", "record_text", "pipeline_label", "road_label"])

    def test_scanned_page_defers_without_native_or_ocr(self):
        self.c.drawInlineImage(Image.new("RGB", (80, 30), "white"), 0, 0, 100, 50)
        sheet, = self.finish()
        self.assertEqual(sheet["mode"], "no_native_text")
        self.assertFalse(sheet["activities"])

    def test_ocr_unavailable_defers(self):
        self.c.showPage()
        with patch("engine.drawing_features.subprocess.run", side_effect=FileNotFoundError):
            page, = self.finish(ocr=True)
        self.assertTrue(any("failed" in s for s in page["notes"]))

    def test_ocr_label_and_pointer_no_vector_claim(self):
        self.c.showPage()
        tsv = b"header\n5 1 1 1 1 1 36 55 40 12 90 SEE\n5 1 2 1 1 1 22 75 44 12 94 DETAIL\n5 1 2 1 1 2 70 75 10 12 89 B"
        with patch("engine.drawing_features.subprocess.run") as mock:
            mock.return_value.stdout = tsv.replace(b" ", b"\t")
            page, = self.finish(ocr=True)
        self.assertEqual(page["mode"], "ocr")
        self.assertEqual(page["labels"][0]["text"], "SEE DETAIL B")
        self.assertFalse(page["activities"])

    def test_nearby_concentric_rings_are_one_symbol(self):
        self.c.drawString(91, 452, "GCP7")
        for x, r in [(140, 4), (140, 7)]:
            self.c.circle(x, 457, r)
        self.c.drawString(92, 246, "GCP8")
        for x in (129, 142):
            self.c.circle(x, 250, 4)
        sym = self.finish()[0]["control_symbols"]
        self.assertEqual([s["text"] for s in sym], ["GCP7"])

    def test_opposite_side_names_need_a_ticked_divider(self):
        for ticks in (False, True):
            self.c.line(240, 100, 240, 510)
            for x, s in [(228, "East Boundary of Test Reserve No. X"),
                         (260, "West Boundary of Test Reserve No. Y")]:
                self.c.saveState()
                self.c.translate(x, 160)
                self.c.rotate(90)
                self.c.drawString(0, 0, s)
                self.c.restoreState()
            if ticks:
                for y in range(180, 320, 9):
                    self.c.line(237, y - 3, 243, y + 3)
            self.c.showPage()
        a, b = self.finish()
        self.assertFalse(a["boundary_pairs"])
        self.assertEqual(len(b["boundary_pairs"]), 1)

    def test_open_path_and_concave_shape_defer(self):
        for pts in [[(0, 0), (10, 0), (4, 8)], [(0, 0), (10, 0), (4, 3), (10, 9), (0, 0)]]:
            path = dict(type="s", width=1, dashes="[] 0", closePath=False,
                        items=[("l", pdf.Point(a), pdf.Point(b)) for a, b in zip(pts, pts[1:])])
            self.assertIsNone(polygon(path))

    def test_nested_symbols_need_complete_rings_inside_outline(self):
        def arc(x, radius, sign):
            a, b = pdf.Point(x-radius, 20), pdf.Point(x+radius, 20)
            tip = pdf.Point(x, 20+sign*radius)
            return dict(type="s", rect=pdf.Rect(a, b) | tip,
                        items=[("c", a, a, tip, tip), ("c", tip, tip, b, b)])
        paths = [arc(x, r, sign) for x in (10, 60) for r in (2, 4) for sign in (-1, 1)]
        paths.extend([arc(20, 2, 1), arc(20, 2, -1), arc(20, 4, 1)])
        frame = dict(heavy=dict(vertices_pt=[[0, 0], [40, 0], [40, 40], [0, 40]]))
        self.assertEqual(ring_groups(paths, [frame]), [dict(activity_index=0, centres_pt=[[10, 20]])])

    def test_symbol_needs_caption_and_no_competitor(self):
        for count, text in [(1, "Residence"), (0, "Residence"), (1, "North"), (2, "Residence")]:
            self.c.drawString(100, 300, text)
            for x in (84, 160)[:count]:
                path = self.c.beginPath()
                path.moveTo(x+6, 310)
                for u, v in [(0, 6), (3, 6), (3, 0), (9, 0), (9, 6), (12, 6), (6, 12)]:
                    path.lineTo(x+u, 298+v)
                self.c.drawPath(path)
            self.c.showPage()
        self.assertEqual([len(p["residence_symbols"]) for p in self.finish()], [1, 0, 0, 0])

    def test_two_heavy_outlines_defer(self):
        scene(self.c)
        self.c.setLineWidth(3)
        self.c.rect(32, 156, 193, 141)
        self.assertFalse(self.finish()[0]["activities"])
