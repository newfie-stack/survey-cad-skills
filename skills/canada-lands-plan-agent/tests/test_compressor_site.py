"""Compare the paired precheck with a separate fixture-only PDF measurement."""
from itertools import combinations
import json
import re
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import pdfplumber
from compressor_site import ERRORS, generate

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.pdf_precheck import ReviewProfile
from engine.paired_precheck import PairRules, Plot, Sheet, inspect_pair
from engine.triage import triage
sys.path.pop(0)


def read_page(file):
    with pdfplumber.open(file) as pdf:
        page, = pdf.pages
        # Known plot template only. Invert the 3 pt/m scale using PDF bottom-left.
        boxes = {tuple((r[k]-origin)/3 for k, origin in zip(
            ("x0", "y0", "x1", "y1"), (100, 180, 100, 180)))
            for r in page.rects if r["x1"] < 590}
        return page.extract_text(), boxes


def measure(folder):
    record, source = read_page(folder / "Record.pdf")
    _, occupation = read_page(folder / "As-built.pdf")
    lease, plan = read_page(folder / "Lease.pdf")
    tws, exhibit = read_page(folder / "Workspace.pdf")
    boundary, = [b for b in source if b[0] == 0]
    strip, = [b for b in source if b[0] < 0]
    work, = [b for b in exhibit if b[0] == boundary[2]]
    assert (4, 4, 100, 76) in occupation and work in plan

    def hectares(a, b):
        return Decimal(str(max(0, min(a[2], b[2])-max(a[0], b[0])) *
                           max(0, min(a[3], b[3])-max(a[1], b[1])))) / 10000

    def field(text, key):
        return re.search(re.escape(key) + r":? (\S+)", text)[1]

    area = hectares(work, work)
    overlap = hectares(work, strip)
    checks = {
        "reference": field(lease, "CLSR REFERENCE") == field(record, "CLSR REFERENCE"),
        "row": strip in plan and "P-X" in lease,
        "fence": boundary in plan,
        "lease_area": Decimal(field(lease, "Permanent lease")) == hectares(boundary, boundary),
        "overlap": Decimal(field(tws, "TOTAL TWS")) == area,
        "identity": field(lease, "Facility ID") == field(tws, "Facility ID"),
        "route": "DOCUMENT TYPE: Workspace Exhibit" in tws,
    }
    return {"differences": sorted(k for k, v in checks.items() if not v),
            "lease_ha": str(hectares(boundary, boundary)), "tws_ha": str(area),
            "within_ha": str(overlap), "outside_ha": str(area-overlap)}


def inputs(folder):
    # Registration and styles from the plot setup, independent of the answer key.
    plot = Plot("Local", (100, 180), 3, (0, 121/255, 110/255), (137/255, 73/255, 120/255),
                other_rgb=((25/255, 50/255, 75/255), (166/255, 91/255, 0)))

    def sheet(name, doc):
        profile = ReviewProfile(map_panel=(35, 140, 585, 520),
                                north_arrow_panel=(530, 145, 580, 235),
                                title_panel=(605, 85, 965, 240),
                                ia_panel=(605, 260, 965, 365), ia_page=1,
                                north_arrow_style="three_segment_vector",
                                north_arrow_required=True, road_allowance_label_required=False,
                                titleblock_notes_required=True, ia_table_required=True,
                                document_type=doc)
        return Sheet(folder / (name+".pdf"), profile, plot)

    rules = PairRules(same_facility=True, retain_lease=True, show_pipeline=True,
                      position_tolerance_m=0.001, area_tolerance_ha=Decimal("0.00005"),
                      overlap_panel=(610, 385, 960, 493))
    return (sheet("Lease", "application_survey_plan"), sheet("Workspace", "workspace_exhibit"),
            sheet("Record", None), rules)


def review(folder):
    paired = inspect_pair(*inputs(folder))
    result = {**paired["sheets"], "paired": {k: v for k, v in paired.items() if k != "sheets"}}
    text, _ = read_page(folder / "Workspace.pdf")
    values = [re.search(key + r":?\s+([0-9.]+) ha", text)[1]
              for key in ("TOTAL TWS", "Within R/W", "Outside R/W")]
    result["triage"] = triage(dict(land_class="first_nation_reserve", iogc_confirmed=True,
                                   purpose="existing_asbuilt", document_type="asbuilt_exhibit",
                                   workspace_area=dict(zip(
                                       ("total_ha", "within_row_ha", "outside_row_ha"), values))))
    result["fixture_measurement"] = measure(folder)
    return result


# Expected results live only in the test. Two arithmetic checks can corroborate
# one printed TWS error. Score the underlying error once.
CATEGORIES = {
    ("Lease", "CLSR_REFERENCE_DISAGREEMENT"): "reference",
    ("Lease", "LEASE_LIMIT_DISAGREEMENT"): "fence",
    ("Lease", "PIPELINE_RW_MISSING"): "row",
    ("Lease", "PERMANENT_LEASE_AREA_DISAGREEMENT"): "lease_area",
    ("Workspace", "DOCUMENT_TYPE_CONFLICT"): "route",
    ("Workspace", "FACILITY_ID_DISAGREEMENT"): "identity",
    ("Workspace", "TWS_REGISTER_MISMATCH"): "overlap",
    ("Workspace", "IA_TOTAL_MISMATCH"): "overlap",
}


class CompressorTest(unittest.TestCase):
    def test_pair(self):
        self.check_cases([(), *((e,) for e in ERRORS), ERRORS])

    def check_cases(self, cases):
        for errors in cases:
            with self.subTest(errors=errors), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                generate(folder, errors)
                before = {f: f.read_bytes() for f in folder.glob("*.pdf")}
                result = review(folder)
                self.assertEqual(before, {f: f.read_bytes() for f in folder.glob("*.pdf")})
                paired = result["paired"]
                observed = {(f["sheet"], f["code"]) for f in paired["findings"]}
                self.assertEqual({CATEGORIES[key] for key in observed}, set(errors))
                self.assertEqual(paired["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
                self.assertEqual(paired["screening_status"],
                                 "ISSUES_FOUND" if errors else "BOUNDED_SCREEN_CLEAR")
                self.assertEqual([item["code"] for item in paired["unresolved"]],
                                 ["IA_APPLICABILITY_ON_CONFLICT"] if "route" in errors else [])
                self.assertEqual(len(paired["paired_checks"]), 8)
                if not errors:
                    self.assertEqual(set(paired["paired_checks"].values()), {"PASS"})
                if "overlap" in errors:
                    self.assertIn(("Workspace", "TWS_REGISTER_MISMATCH"), observed)
                if "fence" in errors:
                    shift = next(item for item in paired["findings"]
                                 if item["code"] == "LEASE_LIMIT_DISAGREEMENT")
                    self.assertIn("W +4, S +0, E +4, N +0", shift["evidence"])
                measured = result["fixture_measurement"]
                self.assertEqual(measured["differences"], sorted(errors))
                for name, expected in zip(("lease", "tws", "within", "outside"),
                                          ("0.80", "0.24", "0.04", "0.20")):
                    self.assertEqual(Decimal(measured[name+"_ha"]), Decimal(expected))
                for role in ("Lease", "Workspace"):
                    self.assertEqual(result[role]["formal_check_readiness"], "INSUFFICIENT_EVIDENCE")
                    if not errors:
                        self.assertEqual(result[role]["screening_status"], "BOUNDED_SCREEN_CLEAR")
                if "reference" in errors:
                    self.assertIn("CLSR_REFERENCE_DISAGREEMENT", [f["code"] for f in result["Lease"]["findings"]])
                if "route" in errors:
                    self.assertIn("DOCUMENT_TYPE_CONFLICT", [f["code"] for f in result["Workspace"]["findings"]])
                    self.assertIn("IA_APPLICABILITY_ON_CONFLICT", [f["code"] for f in result["Workspace"]["unresolved"]])
                elif "overlap" in errors:
                    self.assertIn("IA_TOTAL_MISMATCH", [f["code"] for f in result["Workspace"]["findings"]])
                self.assertEqual(result["triage"]["area_arithmetic"]["status"],
                                 "FAIL" if "overlap" in errors else "PASS")
                self.assertEqual(result["triage"]["candidate_route"], "determine_underlying_transaction")


if __name__ == "__main__":
    if sys.argv[1:] == ["--matrix"]:
        cases = [case for n in range(len(ERRORS)+1) for case in combinations(ERRORS, n)]
        CompressorTest("test_pair").check_cases(cases)
        print(f"Verified {len(cases)} combinations with {sum(map(len, cases))} planted errors")
        sys.exit(0)
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=False)
    for scenario, errors in [("A", ERRORS), ("B", ()), *((e, (e,)) for e in ERRORS)]:
        folder = target / scenario
        generate(folder, errors)
        (folder / "results.json").write_text(json.dumps(review(folder), indent=2), encoding="utf-8")
