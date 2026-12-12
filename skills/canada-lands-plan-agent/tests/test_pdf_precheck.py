"""Synthetic PDF end-to-end precision/recall tests, not real-world CLS QA.

All PDF plans and independent references are generated from fictional content.
No input defect keys are given to the reviewer under test.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

from synthetic_pdf_factory import SyntheticCase, generate

SOURCE = Path(__file__).resolve().parents[1] / "engine" / "pdf_precheck.py"
SPEC = importlib.util.spec_from_file_location("canada_lands_pdf_precheck", SOURCE)
assert SPEC and SPEC.loader
PRECHECK = importlib.util.module_from_spec(SPEC)
# Python 3.13 dataclasses inspects sys.modules: register the real module first.
import sys
sys.modules[SPEC.name] = PRECHECK
SPEC.loader.exec_module(PRECHECK)


class ActualPDFReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="fictional_canada_lands_")
        cls.tmp = Path(cls.folder.name)
        cls.standard = PRECHECK.ReviewProfile(
            north_arrow_style="three_segment_vector", north_arrow_required=True,
            road_allowance_label_required=True, ia_table_required=True,
            titleblock_notes_required=True, document_type="application_survey_plan",
        )

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def run_case(self, case, profile=None, source=True):
        plan, reference = generate(case, self.tmp)
        original_plan = plan.read_bytes()
        original_ref = reference.read_bytes()
        output = PRECHECK.inspect_plan(plan, profile or self.standard,
                                        source_path=reference if source else None)
        self.assertEqual(plan.read_bytes(), original_plan, "reviewer modified the plan")
        self.assertEqual(reference.read_bytes(), original_ref, "reviewer modified the reference")
        self.assertEqual(output["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(output["coverage"]["geometry_validation"], "NOT_EXECUTED")
        self.assertEqual(output["coverage"]["regulatory_validation"], "NOT_EXECUTED")
        return output

    def test_clean_and_defect_suite_precision_recall(self):
        cases = [
            (SyntheticCase("clean_formal"), set(), self.standard),
            (SyntheticCase("north_missing", north_arrow=False), {"NORTH_ARROW_MISSING"}, self.standard),
            (SyntheticCase("bad_clsr", site_clsr="700009"), {"CLSR_REFERENCE_DISAGREEMENT"}, self.standard),
            (SyntheticCase("ia_missing", ia_table=False), {"IA_TABLE_MISSING"}, self.standard),
            (SyntheticCase("ia_wrong_total", ia_total="0.4900"), {"IA_TOTAL_MISMATCH"}, self.standard),
            (SyntheticCase("road_label_missing", map_road_label=False), {"ROAD_ALLOWANCE_MAP_LABEL_MISSING"}, self.standard),
            (SyntheticCase("legend_not_map", map_road_label=False, legend_only_road_label=True), {"ROAD_ALLOWANCE_MAP_LABEL_MISSING"}, self.standard),
            (SyntheticCase("missing_title_notes", notes=False), {"TITLEBLOCK_NOTES_MISSING"}, self.standard),
            (SyntheticCase("wrong_document_type", document_type="SURFACE PERMIT SKETCH"), {"DOCUMENT_TYPE_CONFLICT"}, self.standard),
            (SyntheticCase("combined", north_arrow=False, site_clsr="700002", map_road_label=False, ia_total="0.4900"),
             {"NORTH_ARROW_MISSING", "CLSR_REFERENCE_DISAGREEMENT", "ROAD_ALLOWANCE_MAP_LABEL_MISSING", "IA_TOTAL_MISMATCH"}, self.standard),
            # Surface Permit sketch has no IA table. This is intentional, not a defect.
            (SyntheticCase("clean_surface_permit", document_type="SURFACE PERMIT SKETCH", ia_table=False), set(),
             PRECHECK.ReviewProfile(north_arrow_style="three_segment_vector", north_arrow_required=True,
                                    road_allowance_label_required=True, ia_table_required=False,
                                    titleblock_notes_required=True, document_type="surface_permit_sketch")),
            # The IA heading is visible only outside the selected table region, so
            # missing-table correction would be an overclaim: issue must be unresolved.
            (SyntheticCase("ia_outside_panel", ia_table=False, ia_heading_wrong_region=True), set(), self.standard),
            (SyntheticCase("north_letter_legend_only", north_arrow=False, extra_title_n=True),
             {"NORTH_ARROW_MISSING"}, self.standard),
        ]
        tp = fp = fn = 0
        for case, expected, profile in cases:
            with self.subTest(case=case.name):
                actual = self.run_case(case, profile=profile)
                found = {item["code"] for item in actual["findings"]}
                tp += len(found & expected)
                fp += len(found - expected)
                fn += len(expected - found)
                self.assertSetEqual(found, expected, f"{case.name}: {actual}")
                for item in actual["findings"]:
                    self.assertIn(item["page"], (1, 2))
                    self.assertEqual(item["status"], "FAIL")
                    self.assertTrue(item["evidence"])
                if case.name == "ia_outside_panel":
                    self.assertIn("IA_TABLE_LOCATION_UNVERIFIED", {g["code"] for g in actual["unresolved"]})
        self.assertGreaterEqual(tp, 12)
        self.assertEqual(fp, 0)
        self.assertEqual(fn, 0)
        precision = tp / (tp + fp)
        recall = tp / (tp + fn)
        self.assertEqual((precision, recall), (1.0, 1.0))
        print(f"SYNTHETIC_PDF_SCORE scenarios={len(cases)} true_positive={tp} false_positive={fp} false_negative={fn} precision={precision:.3f} recall={recall:.3f}")

    def test_arrow_found_elsewhere_is_not_falsely_called_missing(self):
        case = SyntheticCase("north_elsewhere", north_arrow=False, north_arrow_elsewhere=True)
        outcome = self.run_case(case)
        self.assertNotIn("NORTH_ARROW_MISSING", {x["code"] for x in outcome["findings"]})
        self.assertIn("NORTH_ARROW_LOCATION_UNVERIFIED", {x["code"] for x in outcome["unresolved"]})

    def test_wrong_plan_type_does_not_create_a_false_ia_omission(self):
        case = SyntheticCase("wrong_type_and_no_ia", document_type="SURFACE PERMIT SKETCH", ia_table=False)
        outcome = self.run_case(case)
        self.assertEqual({x["code"] for x in outcome["findings"]}, {"DOCUMENT_TYPE_CONFLICT"})
        self.assertIn("IA_APPLICABILITY_ON_CONFLICT", {x["code"] for x in outcome["unresolved"]})

    def test_invalid_review_profile_is_rejected(self):
        plan, reference = generate(SyntheticCase("invalid_profile"), self.tmp)
        for p in (PRECHECK.ReviewProfile(plan_page=0),
                  PRECHECK.ReviewProfile(ia_page=-1),
                  PRECHECK.ReviewProfile(map_panel=(200, 20, 30, 350))):
            with self.subTest(profile=p):
                with self.assertRaises(ValueError):
                    PRECHECK.inspect_plan(plan, p, reference)

    def test_native_titleblock_with_raster_map_and_ia_is_not_false_failure(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
        plan = self.tmp / "mixed_native_and_raster.pdf"
        raster = Image.new("RGB", (300, 200), "white")
        c = canvas.Canvas(str(plan), pagesize=(1224, 792))
        for page in (1, 2):
            c.setFont("Helvetica", 10)
            c.drawString(940, 702, "DOCUMENT TYPE: APPLICATION SURVEY PLAN")
            c.drawString(940, 661, "SITE CLSR REFERENCE: 700001")
            c.drawString(940, 560, "NOTES:")
            if page == 1:
                c.drawImage(ImageReader(raster), 50, 45, 820, 695)
            else:
                c.drawImage(ImageReader(raster), 85, 150, 770, 590)
            c.showPage()
        c.save()
        out = PRECHECK.inspect_plan(plan, self.standard)
        self.assertEqual(out["findings"], [])
        gaps = {g["code"] for g in out["unresolved"]}
        self.assertIn("NORTH_ARROW_RASTER_UNVERIFIED", gaps)
        self.assertIn("ROAD_LABEL_RASTER_OR_UNREADABLE", gaps)
        self.assertIn("IA_TABLE_RASTER_UNVERIFIED", gaps)
        self.assertEqual(out["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")

    def test_missing_independent_reference_is_not_reported_as_mismatch(self):
        outcome = self.run_case(SyntheticCase("reference_absent", site_clsr="700009"), source=False)
        self.assertNotIn("CLSR_REFERENCE_DISAGREEMENT", {x["code"] for x in outcome["findings"]})
        self.assertIn("NO_SOURCE_PLAN", {x["code"] for x in outcome["unresolved"]})

    def test_unknown_vector_style_never_causes_definitive_north_arrow_error(self):
        p = PRECHECK.ReviewProfile(north_arrow_required=True, north_arrow_style=None,
                                    ia_table_required=False, road_allowance_label_required=False,
                                    titleblock_notes_required=False)
        outcome = self.run_case(SyntheticCase("unknown_arrow_style", north_arrow=False), profile=p)
        self.assertNotIn("NORTH_ARROW_MISSING", {x["code"] for x in outcome["findings"]})
        self.assertIn("NORTH_ARROW_VISUAL_REVIEW", {x["code"] for x in outcome["unresolved"]})

    def test_missing_plan_page_is_review_required_not_failure(self):
        plan, reference = generate(SyntheticCase("missing_page"), self.tmp)
        p = PRECHECK.ReviewProfile(plan_page=4, ia_table_required=False)
        out = PRECHECK.inspect_plan(plan, p, reference)
        self.assertEqual(out["findings"], [])
        self.assertIn("MAIN_PAGE_UNAVAILABLE", {x["code"] for x in out["unresolved"]})

    def test_image_only_page_requires_manual_review_not_fabricated_failure(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
        plan = self.tmp / "image_only.pdf"
        raster = Image.new("RGB", (300, 200), "white")
        c = canvas.Canvas(str(plan), pagesize=(1224, 792))
        c.drawImage(ImageReader(raster), 0, 0, 1224, 792)
        c.showPage()
        c.save()
        output = PRECHECK.inspect_plan(plan, self.standard)
        self.assertEqual(output["findings"], [])
        codes = {x["code"] for x in output["unresolved"]}
        self.assertIn("NO_NATIVE_TEXT", codes)
        self.assertIn("IA_PAGE_UNAVAILABLE", codes)
        self.assertEqual(output["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")

    def test_no_profiled_ia_requirement_no_false_table_failure(self):
        p = PRECHECK.ReviewProfile(north_arrow_style="three_segment_vector",
                                   north_arrow_required=True, road_allowance_label_required=True,
                                   ia_table_required=None, titleblock_notes_required=True,
                                   document_type="application_survey_plan")
        out = self.run_case(SyntheticCase("ia_unresolved", ia_table=False), profile=p)
        self.assertNotIn("IA_TABLE_MISSING", {x["code"] for x in out["findings"]})
        self.assertIn("IA_APPLICABILITY", {x["code"] for x in out["unresolved"]})


if __name__ == "__main__":
    unittest.main()
