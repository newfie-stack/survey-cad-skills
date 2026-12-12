"""Evidence controls with a different page, plot style, geometry and scale per sheet."""
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.paired_precheck import PairRules, Plot, Sheet, inspect_pair
from engine.pdf_precheck import ReviewProfile
sys.path.pop(0)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.rules = PairRules(True, True, True, 0.002, Decimal("0.00005"))
        self.source = self.draw("record", origin=(150, 170), scale=2)
        self.lease = self.draw("one", origin=(210, 155), scale=3)
        self.workspace = self.draw("two", origin=(100, 110), scale=1.5)

    def draw(self, name, origin=(210, 155), scale=3, shift=(0, 0), area="0.3600 ha",
             facility="PX-41", pipe="full", extra="", raster=None, duplicate=False):
        path = self.folder / (name+".pdf")
        c = Canvas(str(path), pagesize=(700, 500), invariant=True)
        c.drawString(20, 465, "Fictional cover / Facility ID: DECOY")
        c.showPage()
        c.setFont("Helvetica", 9)
        if name.startswith("record"):
            c.drawString(455, 446, "SOURCE SITE CLSR REFERENCE: 88000991")
        else:
            c.drawString(455, 446, "SITE CLSR REFERENCE: 88000991")
        c.drawString(455, 420, "Facility ID: " + facility)
        c.drawString(455, 400, "Permanent lease: " + area)
        c.drawString(455, 380, extra)
        c.drawString(455, 100, "Legend / Pipeline R/W / E-77")
        c.drawString(30, 325, "Local grid / metres")
        # 60 m by 60 m, western boundary west of the grid origin.
        ink = (0.8, 0, 0) if name == "record" else (0, 0.2, 0.6)
        violet = (0.4, 0.1, 0.5)
        x, y = origin
        c.setStrokeColorRGB(*ink)
        c.rect(x+(-20+shift[0])*scale, y+(-10+shift[1])*scale, 60*scale, 60*scale)
        if duplicate:
            c.rect(x, y, 20, 20)
        c.setStrokeColorRGB(*violet)
        if pipe in ("full", "unlabelled", "alternate"):
            if pipe == "alternate":
                c.setStrokeColorRGB(0.7, 0.7, 0.7)
            c.rect(x-30*scale, y, 90*scale, 12*scale)
        if pipe in ("full", "label"):
            c.drawString(x-28*scale, y+5, "Pipeline R/W / E-77")
        if pipe == "line":
            c.line(x-30*scale, y, x+60*scale, y)
        if raster:
            c.drawInlineImage(Image.new("RGB", (10, 10)), *raster)
        c.save()
        profile = ReviewProfile(plan_page=2, ia_page=2, map_panel=(15, 150, 435, 460),
                                title_panel=(445, 30, 695, 140),
                                north_arrow_required=False, ia_table_required=False,
                                road_allowance_label_required=False, titleblock_notes_required=False)
        return Sheet(path, profile, Plot("Example grid", origin, scale, ink, violet))

    def review(self, **changes):
        args = dict(lease=self.lease, workspace=self.workspace, source=self.source, rules=self.rules)
        result = inspect_pair(**{**args, **changes})
        self.assertEqual(result["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
        return result

    def deferred(self, key, **changes):
        result = self.review(**changes)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")
        self.assertEqual(result["paired_checks"][key], "REVIEW_REQUIRED")

    def test_changed_layout_scale_and_palette(self):
        result = self.review()
        self.assertEqual(result["screening_status"], "BOUNDED_SCREEN_CLEAR")
        self.assertEqual(set(result["paired_checks"].values()), {"PASS"})

    def test_shifted_workspace_and_wrong_area_with_other_ids(self):
        result = self.review(workspace=self.draw("shift", shift=(-2, 3), facility="PX-14",
                                                area="0.3650 ha", pipe="absent"))
        self.assertEqual({(i["sheet"], i["page"], i["code"]) for i in result["findings"]},
                         {("Workspace", 2, code) for code in
                          ("LEASE_LIMIT_DISAGREEMENT", "FACILITY_ID_DISAGREEMENT",
                           "PERMANENT_LEASE_AREA_DISAGREEMENT", "PIPELINE_RW_MISSING")})
        self.assertFalse(result["unresolved"])
        self.assertIn("W -2, S +3, E -2, N +3", str(result["findings"]))
        self.assertIn("E-77", str(result["findings"]))

    def test_independent_limits_and_area_tolerances(self):
        near = self.draw("near", shift=(0.001, 0), area="0.36004 ha")
        self.assertEqual(self.review(lease=near)["screening_status"], "BOUNDED_SCREEN_CLEAR")
        far = self.draw("far", shift=(0.003, 0), area="0.36006 ha")
        self.assertEqual({i["code"] for i in self.review(lease=far)["findings"]},
                         {"LEASE_LIMIT_DISAGREEMENT", "PERMANENT_LEASE_AREA_DISAGREEMENT"})

    def test_missing_record_still_checks_facility(self):
        self.deferred("Lease.LIMITS", source=None)
        result = self.review(source=None, lease=self.draw("a", facility="X-09"))
        self.assertEqual([i["code"] for i in result["findings"]], ["FACILITY_ID_DISAGREEMENT"])
        self.assertEqual(result["paired_checks"]["Lease.PERMANENT_AREA"], "REVIEW_REQUIRED")

    def test_missing_workspace(self):
        self.deferred("Workspace.FACILITY", workspace=replace(self.workspace, path=self.folder/"missing.pdf"))

    def test_unconfirmed_instructions_or_amendment(self):
        changed = self.draw("new", shift=(1, 1), pipe="absent", area="0.4000 ha", facility="B")
        self.deferred("Lease.LIMITS", lease=changed, rules=PairRules())
        excluded = self.review(lease=changed, rules=PairRules(False, False, False))
        self.assertEqual(set(excluded["paired_checks"].values()), {"NOT_APPLICABLE"})
        self.assertFalse(excluded["findings"])

    def test_mixed_raster_content(self):
        self.deferred("Lease.PIPELINE", lease=self.draw("scan", pipe="absent", raster=(135, 155)))
        self.deferred("Workspace.FACILITY", lease=self.draw("title", facility="B", raster=(570, 420)))

    def test_uncertain_identity_and_area_units(self):
        self.deferred("Workspace.FACILITY", lease=self.draw("ids", extra="Facility ID: OTHER"))
        self.deferred("Workspace.FACILITY", workspace=self.draw("blank", facility=""))
        self.deferred("Lease.PERMANENT_AREA", lease=self.draw("units", area="3600 m2"))
        self.deferred("Lease.PERMANENT_AREA", lease=self.draw("areas", extra="Permanent lease: 0.8700 ha"))

    def test_unconfirmed_or_invalid_registration(self):
        for plot in (None, replace(self.lease.plot, grid="Other"),
                     replace(self.lease.plot, points_per_m=0),
                     replace(self.lease.plot, points_per_m=float("nan")),
                     replace(self.lease.plot, lease_rgb=self.lease.plot.pipeline_rgb)):
            with self.subTest(plot=plot):
                self.deferred("Lease.LIMITS", lease=replace(self.lease, plot=plot))
        self.deferred("Lease.LIMITS", rules=replace(self.rules, position_tolerance_m=None))
        self.deferred("Lease.PERMANENT_AREA", rules=replace(self.rules, area_tolerance_ha=None))

    def test_clipped_or_duplicate_lease(self):
        profile = replace(self.lease.profile, map_panel=(160, 150, 435, 460))
        self.deferred("Lease.LIMITS", lease=replace(self.lease, profile=profile))
        self.deferred("Lease.LIMITS", lease=self.draw("duplicate", duplicate=True))

    def test_incomplete_or_unsupported_pipeline(self):
        for state in ("label", "unlabelled", "alternate", "line"):
            with self.subTest(state=state):
                self.deferred("Lease.PIPELINE", lease=self.draw("ambiguous", pipe=state))
        self.deferred("Lease.PIPELINE", source=self.draw("record_missing", pipe="absent"))
        panel = replace(self.lease.profile, map_panel=(130, 150, 435, 460))
        self.deferred("Lease.PIPELINE", lease=replace(self.draw("short", pipe="absent"), profile=panel))

    def test_same_file_is_not_independent(self):
        self.deferred("Lease.LIMITS", source=self.lease)
        self.deferred("Workspace.FACILITY", workspace=self.lease)

    def test_renaming_a_pdf_cannot_make_an_independent_draft_or_record(self):
        for first, second in (("lease", "workspace"), ("workspace", "lease"),
                              ("lease", "source"), ("source", "workspace")):
            with self.subTest(first=first, second=second):
                original = getattr(self, first)
                path = self.folder / "renamed.pdf"
                path.write_bytes(original.path.read_bytes())
                result = self.review(**{second: replace(original, path=path)})
                self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")
                self.assertIn("DUPLICATE_SHEET", {i["code"] for i in result["unresolved"]})
                self.assertNotIn("PASS", result["paired_checks"].values())

    def test_draft_independence_does_not_depend_on_facility_rule(self):
        for rules in (replace(self.rules, same_facility=False), PairRules(False, False, False)):
            with self.subTest(rules=rules):
                report = self.review(workspace=self.lease, rules=rules)
                self.assertEqual(report["screening_status"], "REVIEW_REQUIRED")
                self.assertEqual(report["paired_checks"]["Workspace.FACILITY"], "NOT_APPLICABLE")
                self.assertNotIn("PASS", report["paired_checks"].values())
                self.assertIn("DUPLICATE_SHEET", {i["code"] for i in report["unresolved"]})

    def test_matching_page_with_different_file_metadata(self):
        copy = self.folder / "other.pdf"
        copy.write_bytes(self.lease.path.read_bytes() + b"\n% different export\n")
        self.deferred("Workspace.FACILITY", workspace=replace(self.lease, path=copy))

    def test_distinct_pages_of_one_document_are_still_checked(self):
        cover = replace(self.lease, profile=replace(self.lease.profile, plan_page=1))
        report = self.review(workspace=cover)
        self.assertNotIn("DUPLICATE_SHEET", {i["code"] for i in report["unresolved"]})
        self.assertEqual(report["paired_checks"]["Lease.LIMITS"], "PASS")
        self.assertEqual(report["paired_checks"]["Workspace.LIMITS"], "REVIEW_REQUIRED")
