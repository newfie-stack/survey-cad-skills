"""Fictional alternative panels for partial, duplicate and malformed evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

from PIL import Image, ImageDraw
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.pdf_precheck import ReviewProfile, inspect_plan
sys.path.pop(0)


class PanelTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plan = Path(tmp.name) / "draft.pdf"
        self.record = Path(tmp.name) / "independent.pdf"

    def inspect(self, *, totals=("0.3500",), second="TWS B 0.1000 ha",
                raster=None, arms=(-12, 12), draft="000001", source="000001", document_type=None):
        def raster_text(x, y, value):
            image = Image.new("RGB", (180, 20), "white")
            ImageDraw.Draw(image).text((1, 1), value, fill="black")
            c.drawInlineImage(image, x, y, 180, 20)

        c = Canvas(str(self.plan), pagesize=(1224, 792))
        c.drawString(950, 660, "SITE CLSR REFERENCE: " + draft)
        if document_type:
            c.drawString(950, 620, "DOCUMENT TYPE: SURFACE PERMIT SKETCH")
        if raster == "notes":
            raster_text(950, 580, "NOTES:")
        else:
            c.drawString(950, 580, "NOTES:")
        c.line(100, 650, 100, 700)
        for dx in arms:
            c.line(100+dx, 680, 100, 700)
        c.showPage()
        c.drawString(120, 350, "INCIDENTAL ACTIVITIES")
        c.drawString(120, 315, "TWS A 0.2500 ha")
        if raster == "row":
            raster_text(120, 280, second)
        else:
            c.drawString(120, 280, second)
        for i, total in enumerate(totals):
            c.drawString(120, 245-i*25, "TOTAL TWS " + total + " ha")
        c.save()
        if source is not None:
            c = Canvas(str(self.record))
            c.drawString(55, 605, "SOURCE SITE CLSR REFERENCE: " + source)
            c.save()
        profile = ReviewProfile(north_arrow_style="three_segment_vector",
                                north_arrow_required=True, road_allowance_label_required=False,
                                ia_table_required=True, titleblock_notes_required=True,
                                document_type=document_type)
        return inspect_plan(self.plan, profile, self.record)

    def assert_deferred(self, report, code):
        self.assertEqual(report["screening_status"], "REVIEW_REQUIRED")
        self.assertEqual(report["findings"], [])
        self.assertIn(code, {gap["code"] for gap in report["unresolved"]})

    def test_opposed_arrow_arms_required(self):
        self.assertEqual(self.inspect()["screening_status"], "BOUNDED_SCREEN_CLEAR")
        for arms in ((-12, -12), (11, 14), (-12,)):
            with self.subTest(arms=arms):
                self.assertEqual([i["code"] for i in self.inspect(arms=arms)["findings"]],
                                 ["NORTH_ARROW_MISSING"])

    def test_mixed_panels_do_not_issue_false_corrections(self):
        self.assert_deferred(self.inspect(raster="notes"), "TITLEBLOCK_RASTER_UNVERIFIED")
        self.assert_deferred(self.inspect(raster="row"), "IA_TABLE_RASTER_UNVERIFIED")
        report = self.inspect(raster="row", arms=())
        self.assertEqual([i["code"] for i in report["findings"]], ["NORTH_ARROW_MISSING"])

    def test_mixed_title_cannot_trigger_a_plan_specific_ia_failure(self):
        self.assert_deferred(self.inspect(raster="notes", document_type="application_survey_plan",
                                          totals=()), "IA_TITLE_UNVERIFIED")

    def test_total_order_duplicates_and_unreadable_rows(self):
        for totals in (("0.9000", "0.3500"), ("0.3500", "0.9000"), ("0.3500",)*2):
            with self.subTest(totals=totals):
                self.assert_deferred(self.inspect(totals=totals), "IA_TABLE_AMBIGUOUS")
        for second in ("TWS A 0.1000 ha", "TWS B 1000 m2", "TWS B illegible"):
            with self.subTest(second=second):
                self.assert_deferred(self.inspect(second=second), "IA_TABLE_AMBIGUOUS")

    def test_complete_clsr_field_required_on_both_documents(self):
        for invalid in ("000001A", "000001 2", "000001-7", "00000123456"):
            for key in ("draft", "source"):
                with self.subTest(invalid=invalid, key=key):
                    self.assert_deferred(self.inspect(**{key: invalid}), "CLSR_REFERENCE_UNVERIFIED")
        self.assertEqual(self.inspect(draft="000002")["findings"][0]["code"],
                         "CLSR_REFERENCE_DISAGREEMENT")

    def test_missing_source_path_keeps_local_review_available(self):
        self.assert_deferred(self.inspect(source=None), "NO_SOURCE_PLAN")
        self.assertEqual(self.inspect(source=None, totals=("0.4500",))["findings"][0]["code"],
                         "IA_TOTAL_MISMATCH")
