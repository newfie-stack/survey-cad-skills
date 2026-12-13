"""Build original, entirely fictional vector survey-plan PDF test inputs.

Created at test execution, never committed as plan PDFs or client artifacts.
The fixture spec is independent from the review engine's recognition rules.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from reportlab.pdfgen import canvas

W, H = (1224, 792)  # 17 x 11 inches, landscape


@dataclass(frozen=True)
class SyntheticCase:
    name: str
    north_arrow: bool = True
    map_road_label: bool = True
    legend_only_road_label: bool = False
    ia_table: bool = True
    ia_total: str = "0.4800"
    site_clsr: str = "700001"
    source_clsr: str = "700001"
    notes: bool = True
    document_type: str = "APPLICATION SURVEY PLAN"
    extra_title_n: bool = False
    north_arrow_elsewhere: bool = False
    ia_heading_wrong_region: bool = False


def _text(c: canvas.Canvas, x: int, y: int, text: str, size=11) -> None:
    c.setFont("Helvetica", size)
    c.drawString(x, y, text)


def _frame(c: canvas.Canvas, page: int, scenario: SyntheticCase) -> None:
    c.setLineWidth(0.8)
    c.rect(44, 44, W - 88, H - 88)
    c.line(920, 44, 920, H - 44)
    _text(c, 940, 720, "SYNTHETIC CANADA LANDS DRAWING", 11)
    _text(c, 940, 702, f"DOCUMENT TYPE: {scenario.document_type}", 9)
    _text(c, 940, 682, "RESERVE: FICTITIOUS RESERVE 999", 9)
    _text(c, 940, 661, f"SITE CLSR REFERENCE: {scenario.site_clsr}", 9)
    _text(c, 940, 640, f"SHEET {page} OF 2", 9)
    _text(c, 940, 619, "LEGAL: MOCK SECTION ONLY", 9)
    _text(c, 940, 601, "WORK AREA: TEST PARCEL", 9)
    if scenario.notes:
        _text(c, 940, 560, "NOTES:", 10)
        _text(c, 940, 542, "Fictional geometry for software tests.", 8)
    if scenario.extra_title_n:
        _text(c, 940, 513, "N", 14)
    _text(c, 940, 420, "LEGEND", 10)
    if scenario.legend_only_road_label:
        _text(c, 940, 398, "ROAD ALLOWANCE", 9)
    _text(c, 940, 70, "NOT A REGISTERED PLAN / NOT FOR LEGAL USE", 9)
    _text(c, 90, 735, f"SIMULATED WELL SITE - {scenario.name.upper()}", 15)


def _main(c: canvas.Canvas, s: SyntheticCase) -> None:
    _frame(c, 1, s)
    c.setLineWidth(2.0)
    c.rect(290, 300, 380, 270)
    c.setLineWidth(0.8)
    c.setDash(5, 4)
    c.rect(275, 285, 410, 300)
    c.setDash()
    _text(c, 370, 515, "EXISTING SITE LEASE", 11)
    _text(c, 370, 490, "PROPOSED TWS - FICTIONAL", 10)
    # Deliberately long and continuous; does NOT infer a legal access right.
    c.line(95, 355, 290, 355)
    c.line(95, 390, 290, 390)
    _text(c, 115, 368, "EXISTING ACCESS", 9)
    if s.map_road_label:
        _text(c, 140, 420, "ROAD ALLOWANCE", 10)
    _text(c, 315, 245, "EXISTING PIPELINE R/W (REFERENCE)", 10)
    c.setDash(6, 3)
    c.line(300, 265, 670, 265)
    c.setDash()
    if s.north_arrow or s.north_arrow_elsewhere:
        # Arrow built as actual PDF vector lines, not text alone.
        dx = 180 if s.north_arrow_elsewhere else 0
        c.setLineWidth(2.2)
        c.line(100 + dx, 640, 100 + dx, 700)
        c.line(100 + dx, 700, 90 + dx, 681)
        c.line(100 + dx, 700, 110 + dx, 681)
        _text(c, 95 + dx, 710, "N", 11)
    _text(c, 90, 65, "Scale: fictional (not suitable for cadastral plotting)", 8)
    c.showPage()


def _detail(c: canvas.Canvas, s: SyntheticCase) -> None:
    _frame(c, 2, s)
    _text(c, 115, 660, "DETAIL - PROPOSED TEMPORARY WORKSPACE", 13)
    c.setLineWidth(0.9)
    c.rect(130, 425, 320, 160)
    _text(c, 160, 500, "WORK AREA A", 12)
    if s.ia_table:
        c.rect(100, 220, 700, 160)
        _text(c, 118, 360, "INCIDENTAL ACTIVITIES", 12)
        _text(c, 118, 333, "TWS A 0.4200 ha", 10)
        _text(c, 118, 311, "TWS B 0.0600 ha", 10)
        _text(c, 118, 289, f"TOTAL TWS {s.ia_total} ha", 10)
    if s.ia_heading_wrong_region:
        _text(c, 940, 495, "INCIDENTAL ACTIVITIES", 9)
    c.showPage()


def generate(case: SyntheticCase, folder: Path) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    plan = folder / f"{case.name}.pdf"
    source = folder / f"{case.name}-reference.pdf"
    c = canvas.Canvas(str(plan), pagesize=(W, H), pageCompression=1)
    c.setTitle("Fictional plan QA fixture")
    _main(c, case)
    _detail(c, case)
    c.save()

    r = canvas.Canvas(str(source), pagesize=(W, H), pageCompression=1)
    r.setTitle("Fictional independent survey-plan reference")
    _text(r, 80, 725, "FICTIONAL SOURCE PLAN - REFERENCE ONLY", 17)
    _text(r, 130, 685, f"SOURCE SITE CLSR REFERENCE: {case.source_clsr}", 13)
    _text(r, 130, 655, "ACCESS VIA ROAD ALLOWANCE", 12)
    _text(r, 130, 630, "NOT FOR LEGAL USE", 11)
    r.save()
    return plan, source
