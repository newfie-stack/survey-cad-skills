"""Independent fictional work order and PDF. No real reserve, survey or rights."""
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.reserve_precheck import Callout, review_reserve
sys.path.pop(0)


def brief():
    # Each box is verified for one native-text callout, independently of the draft content.
    return dict(page_number=1, route="application_lease", callouts=(
        Callout("Reserve on map", (110, 105, 610, 137), ("Example Reserve No. X",), "Land register", True),
        Callout("Exterior label", (110, 143, 610, 175), ("West boundary of Example Reserve No. X",),
                "Fictional project instruction B1", True),
        Callout("Boundary evidence", (110, 181, 610, 210), ("B1 Found iron post / vertical / marked RX",),
                "Field notes B1", True),
        Callout("Section evidence", (202, 220, 630, 253),
                ("S1 Found iron post / flush / marked IV / Sec. 4",), "Field notes S1", True),
        Callout("S1 to lease NW", (348, 310, 630, 336),
                ("S1 to NW   126°52'12\"   100.00 m",), "Independent grid tie", True),
        Callout("Gate label", (453, 249, 630, 280), ("Texas gate G1",),
                "Field inventory G1 at 60 m", True, application_only=True),
        Callout("Pipeline record", (125, 438, 550, 463), ("Pipeline P-X / CLSR X-71",),
                "Pipeline register P-X", True),
        Callout("Facility", (660, 114, 975, 135), ("Compressor site A",), "Scope", True),
        Callout("Parcel", (660, 137, 975, 159), ("LSD 16 / Sec. 4 / Twp. X / Rge. Y / W4",), "Parcel index", True),
        Callout("Reserve in title", (660, 161, 975, 187), ("Example Reserve No. X / Alberta",),
                "Land register", True),
        Callout("Execution", (660, 210, 975, 278),
                ("The field survey was executed during the period of 1 June 2026 to 3 June 2026 by A. Example, C.L.S.",),
                "Addendum 1.25 and fictional field return", True),
    ), ia_panel=(660, 333, 979, 514), ia_required=True,
        ia_register={("TWS", "A"): Decimal(".08"), ("TWS", "B"): Decimal(".08"),
                     ("TEMP ACCESS", "C"): Decimal(".06")})


def draw(path, errors=()):
    c = Canvas(str(path), pagesize=(1000, 680), invariant=True)
    ink, sea, brown, plum = "#17354B", "#007165", "#96540E", "#733D69"

    def text(x, y, value, size=12, colour=ink, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.setFillColor(colour)
        c.drawString(x, 680-y, value)

    def line(x, y, a, b, colour=ink, width=1):
        c.setStrokeColor(colour)
        c.setLineWidth(width)
        c.line(x, 680-y, a, 680-b)

    def box(x, y, w, h, colour, width):
        c.setLineWidth(width)
        c.setStrokeColor(colour)
        c.rect(x, 680-y-h, w, h)

    text(36, 34, "CANADA LANDS    /    FICTIONAL APPLICATION EXCERPT    /    N.T.S.", 12, sea, True)
    text(36, 76, "Compressor site   /   Section evidence", 26, ink, True)
    line(642, 90, 642, 605, "#B4CED1")
    line(92, 110, 92, 586, sea, 2)
    text(117, 127, "Example Reserve No. Y" if "map" in errors else "Example Reserve No. X", 15, sea, True)
    text(117, 164, "West limit of Lot Q" if "boundary" in errors else "West boundary of Example Reserve No. X")
    text(117, 202, "B1 Found iron post / vertical / marked " + ("RY" if "post" in errors else "RX"))
    text(213, 245, "S1 Found iron post / flush / marked " + ("VI" if "section" in errors else "IV") + " / Sec. 4")
    line(215, 270, 375, 390)
    text(352, 328, "S1 to NW   126°52'12\"   " + ("101.00" if "tie" in errors else "100.00") + " m")
    for x, y in ((92, 198), (215, 270)):
        c.setFillColor(ink)
        c.circle(x, 680-y, 4, fill=1)
    if "gate" not in errors:
        text(462, 273, "Texas gate G1")
        line(435, 265, 445, 275)
        line(435, 275, 445, 265)
    text(125, 380, "Sec. 4   /   LSD 16", 13, ink, True)
    box(375, 390, 160, 160, sea, 3)
    text(385, 420, "Compressor site A", 13, sea, True)
    text(385, 503, "80 x 80 m", 12, sea)
    text(385, 526, "0.6400 ha", 12, sea)
    for y, char in ((390,"A"),(470,"B")):
        box(535, y, 40, 80, brown, .8)
        text(542, y+27, "TWS", 10, brown)
        text(551, y+43, char, 11, brown, True)
    box(255, 530, 120, 20, brown, .8)
    text(265, 544, "Temp access C", 10, brown)
    for y in (440, 460):
        line(112, y, 612, y, plum)
    text(133, 454, "Pipeline P-X / " + ("LTO" if "registry" in errors else "CLSR") + " X-71", 11, plum)
    text(666, 104, "01    /    PLAN OF SURVEY", 12, sea, True)
    text(666, 130, "Compressor site A", 13, ink, True)
    text(666, 153, "LSD 16 / Sec. " + ("5" if "parcel" in errors else "4") + " / Twp. X / Rge. Y / W4")
    text(666, 179, "Example Reserve No. X / Alberta")
    text(666, 228, "The " + ("" if "execution" in errors else "field ") + "survey was executed during the")
    text(666, 247, "period of 1 June 2026 to 3 June 2026")
    text(666, 266, "by A. Example, C.L.S.")
    text(666, 315, "02    /    AREA SCHEDULE", 12, sea, True)
    text(666, 350, "INCIDENTAL ACTIVITIES", 12, ink, True)
    for i, row in enumerate(["TWS A  0.0800 ha", "TWS B  0.0800 ha",
                             "TWS SUBTOTAL  " + ("0.2400" if "sum" in errors else "0.1600") + " ha",
                             "TEMP ACCESS C  0.0600 ha", "TEMP ACCESS SUBTOTAL  0.0600 ha"]):
        if "omit" in errors and i == 4:
            continue
        if "units" in errors and i == 1:
            row = "TWS B  800 m2"
        text(666, 379+i*28, row, 12, ink, "SUBTOTAL" in row)
    text(666, 555, "Legend only   /   Texas gate G1", 11)
    text(666, 580, "Legend only   /   Pipeline P-X / CLSR X-71", 11)
    text(36, 642, "TRAINING ONLY    /    Fictional labels, parcel and surveyor. Selected checks only. No legal effect.", 12, sea, True)
    if "raster" in errors:
        c.drawInlineImage(Image.new("RGB", (12, 12)), 150, 680-161, 12, 12)
    c.save()


ERRORS = {"map": "Reserve on map", "boundary": "Exterior label", "post": "Boundary evidence",
          "section": "Section evidence", "tie": "S1 to lease NW", "registry": "Pipeline record",
          "parcel": "Parcel", "execution": "Execution", "sum": "TWS subtotal", "gate": "Gate label"}


class ReserveTest(unittest.TestCase):
    def run_case(self, changes=(), **options):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.pdf"
            draw(path, changes)
            before = path.read_bytes()
            report = review_reserve(path, **{**brief(), **options})
            self.assertEqual(before, path.read_bytes())
            self.assertEqual(report["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
            return {r["feature"]: r["status"] for r in report["checks"]}

    def test_control_and_combination(self):
        clean = self.run_case()
        self.assertEqual(len(clean), 16)
        self.assertEqual(set(clean.values()), {"PASS"})
        combined = self.run_case(ERRORS)
        self.assertEqual({k for k,v in combined.items() if v != "PASS"}, set(ERRORS.values()))

    def test_individual_and_legend_decoys(self):
        for error, name in ERRORS.items():
            with self.subTest(error=error):
                result = self.run_case([error])
                self.assertEqual({k:v for k,v in result.items() if v != "PASS"},
                                 {name: "REVIEW_REQUIRED" if error == "gate" else "FAIL"})

    def test_application_layer_does_not_transfer(self):
        self.assertEqual(self.run_case(["gate"], route="clsr_lease")["Gate label"], "NOT_APPLICABLE")
        for route in ("asbuilt", "unconfirmed", "surface_permit_sketch"):
            self.assertEqual(set(self.run_case(ERRORS, route=route).values()), {"REVIEW_REQUIRED"})

    def test_source_only_controls(self):
        calls = list(brief()["callouts"])
        calls[1] = replace(calls[1], source="")
        calls[6] = replace(calls[6], alternatives=("Pipeline P-X / LTO X-71",))
        result = self.run_case(["boundary", "registry"], callouts=tuple(calls))
        self.assertEqual(result["Exterior label"], "REVIEW_REQUIRED")
        self.assertEqual(result["Pipeline record"], "PASS")

    def test_schedule_uncertainty(self):
        self.assertEqual(self.run_case(["units"])["IA"], "REVIEW_REQUIRED")
        self.assertEqual(self.run_case(["omit"])["TEMP ACCESS subtotal"], "REVIEW_REQUIRED")
        self.assertEqual(self.run_case(ia_register=None)["IA inventory"], "REVIEW_REQUIRED")
        self.assertEqual(self.run_case(ia_required=None)["IA"], "REVIEW_REQUIRED")
        self.assertEqual(self.run_case(ia_required=False)["IA"], "NOT_APPLICABLE")

    def test_insufficient_visual_evidence(self):
        self.assertEqual(self.run_case(["raster", "boundary"])["Exterior label"], "REVIEW_REQUIRED")
        self.assertEqual(set(self.run_case(page_number=2).values()), {"REVIEW_REQUIRED"})

    def test_items_checked_even_when_subtotals_balance(self):
        register = brief()["ia_register"]
        register[("TWS", "A")] = Decimal(".07")
        register[("TWS", "B")] = Decimal(".09")
        result = self.run_case(ia_register=register)
        self.assertEqual(result["TWS subtotal"], "PASS")
        self.assertEqual(result["IA TWS A"], "FAIL")
        self.assertEqual(result["IA TWS B"], "FAIL")
