"""Bounded, read-only inspection of text/vector evidence in a plan PDF.

This is a prototype for source-bound review regions, NOT a general PDF/DWG
surveyor's check. It never decides CLSR/IOGC legal applicability and does not
write to input files. Profiles must be prepared from verified review context;
unknown requirements remain unresolved. No OCR is performed.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
from typing import Any

import pdfplumber


@dataclass(frozen=True)
class ReviewProfile:
    # PDF coordinates, origin at upper left, in points. The reviewer must verify
    # these regions against each real document; test fixtures use a fixed layout.
    map_panel: tuple[float, float, float, float] = (45, 175, 850, 690)
    north_arrow_panel: tuple[float, float, float, float] = (65, 55, 150, 175)
    title_panel: tuple[float, float, float, float] = (925, 35, 1210, 725)
    ia_panel: tuple[float, float, float, float] = (85, 395, 850, 630)
    plan_page: int = 1
    ia_page: int = 2
    north_arrow_style: str | None = None  # "three_segment_vector", or unknown
    north_arrow_required: bool | None = None
    road_allowance_label_required: bool | None = None
    ia_table_required: bool | None = None
    titleblock_notes_required: bool | None = None
    document_type: str | None = None


def _words_text(page: Any, bbox: tuple[float, float, float, float]) -> str:
    """Extract bounded text in visual reading order, ignoring elsewhere."""
    cropped = page.crop(bbox, strict=False)
    return cropped.extract_text(x_tolerance=3, y_tolerance=3) or ""


def _image_overlaps(page: Any, bbox: tuple[float, float, float, float]) -> bool:
    """Conservatively defer absence findings if a raster may conceal content."""
    left, top, right, bottom = bbox
    return any(img["x0"] < right and img["x1"] > left
               and img["top"] < bottom and img["bottom"] > top
               for img in page.images)


def _has_arrow(page: Any, bbox: tuple[float, float, float, float]) -> bool:
    """Recognize ONLY the explicitly selected three-line synthetic arrow style.

    Geometric recognition looks at PDF vector strokes, not a mere 'N' text token.
    Arbitrary CAD arrow blocks, scans, and rotated symbols are outside scope.
    """
    xlo, ylo, xhi, yhi = bbox
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for line in page.lines:
        # pdfplumber's x0/x1 and y0/y1 are bounding minima/maxima,
        # not paired endpoints. Use actual ordered PDF vector points.
        if not line.get("stroke") or len(line.get("pts", [])) != 2:
            continue
        p, q = (tuple(map(float, point)) for point in line["pts"])
        if all(xlo <= x <= xhi and ylo <= y <= yhi for x, y in (p, q)):
            segments.append((p, q))
    for p, q in segments:
        if abs(p[0] - q[0]) > 3 or abs(p[1] - q[1]) < 25:
            continue
        tip = p if p[1] < q[1] else q
        arm_sides = set()
        for a, b in segments:
            if (a, b) == (p, q):
                continue
            if min(_distance(a, tip), _distance(b, tip)) <= 3:
                other = b if _distance(a, tip) <= _distance(b, tip) else a
                if 5 < abs(other[0] - tip[0]) < 24 and 8 < other[1] - tip[1] < 35:
                    # Duplicate strokes on one side cannot supply the opposite arm.
                    arm_sides.add(other[0] > tip[0])
        if len(arm_sides) == 2:
            return True
    return False


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _add(out: list[dict[str, Any]], code: str, page: int, evidence: str,
         severity: str = "CORRECTION", status: str = "FAIL") -> None:
    out.append({"code": code, "page": page, "severity": severity,
                "status": status, "evidence": evidence})


def _clsr_field(text: str, *, source: bool = False) -> str | None:
    """Require a complete labelled value. Never compare numeric prefixes."""
    label = (r"SOURCE\s+" if source else "") + r"SITE\s+CLSR\s+REFERENCE\s*:"
    values = set()
    for line in text.splitlines():
        match = re.match(label, line.strip(), re.I)
        if match:
            value = line.strip()[match.end():].strip()
            if not re.fullmatch(r"[0-9]{5,10}", value):
                return None
            values.add(value)
    return next(iter(values)) if len(values) == 1 else None


def _extract_reference(pdf: Any) -> str | None:
    text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    return _clsr_field(text, source=True)


def _parse_ia(text: str) -> tuple[list[Decimal], Decimal | None]:
    """Accept only a single supported schedule. Never sum a subset of its rows."""
    rows: dict[str, Decimal] = {}
    total = None
    lines = [line.strip().upper() for line in text.splitlines() if line.strip()]
    if not lines or not re.fullmatch(r"(?:[0-9]+\s*/\s*)?INCIDENTAL ACTIVITIES", lines[0]):
        raise ValueError("Verify the IA heading and layout")
    for line in lines[1:]:
        match = re.fullmatch(r"(?:TWS\s+([A-Z])|TOTAL\s+TWS)\s+([0-9]{1,12}(?:\.[0-9]{1,8})?)\s+HA", line)
        if not match:
            raise ValueError("Unsupported IA row, value or unit")
        key, amount = match.groups()
        if key is None:
            if total is not None:
                raise ValueError("Multiple TOTAL TWS entries. Verify the printed schedule")
            total = Decimal(amount)
        elif key in rows:
            raise ValueError("Duplicate TWS identifier " + key)
        else:
            rows[key] = Decimal(amount)
    return list(rows.values()), total


def inspect_plan(plan_path: str | Path, profile: ReviewProfile,
                 source_path: str | Path | None = None) -> dict[str, Any]:
    """Review a PDF without changes; return located, scope-bounded findings.

    A missing matched feature becomes a FAIL only where applicability and
    recognition method have been explicitly established in the profile.
    """
    findings: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    coverage = {"native_text": False, "vector_north_arrow": False,
                "geometry_validation": "NOT_EXECUTED", "regulatory_validation": "NOT_EXECUTED"}
    path = Path(plan_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if profile.plan_page < 1 or profile.ia_page < 1:
        raise ValueError("PDF page numbers must be positive and 1-based")
    for label, bounds in (("map", profile.map_panel), ("north", profile.north_arrow_panel),
                          ("title", profile.title_panel), ("IA", profile.ia_panel)):
        x0, top, x1, bottom = bounds
        if not (0 <= x0 < x1 and 0 <= top < bottom):
            raise ValueError(f"Invalid review bounding box: {label}")
    source_pdf = None
    document_type_conflict = False
    title_raster = False
    try:
        if source_path is not None and Path(source_path).is_file():
            source_pdf = pdfplumber.open(str(source_path))
        with pdfplumber.open(str(path)) as pdf:
            def gap(code: str, page: int, why: str) -> None:
                unresolved.append({"code": code, "page": page, "reason": why,
                                   "status": "REVIEW_REQUIRED"})

            if not pdf.pages:
                gap("EMPTY_PDF", 0, "No pages to review")
            elif profile.plan_page > len(pdf.pages):
                gap("MAIN_PAGE_UNAVAILABLE", profile.plan_page, "Main plan page not provided")
            else:
                plan = pdf.pages[profile.plan_page - 1]
                title_raster = _image_overlaps(plan, profile.title_panel)
                title = _words_text(plan, profile.title_panel)
                map_text = _words_text(plan, profile.map_panel)
                coverage["native_text"] = bool((plan.extract_text() or "").strip())
                if not coverage["native_text"]:
                    gap("NO_NATIVE_TEXT", profile.plan_page,
                        "Page is scanned, outlined, or lacks extractable text; visual review needed")
                else:
                    if profile.north_arrow_required is True:
                        if profile.north_arrow_style == "three_segment_vector":
                            coverage["vector_north_arrow"] = True
                            if not _has_arrow(plan, profile.north_arrow_panel):
                                if _image_overlaps(plan, profile.north_arrow_panel):
                                    gap("NORTH_ARROW_RASTER_UNVERIFIED", profile.plan_page,
                                        "Raster content overlaps arrow panel; absence cannot be established from PDF vectors")
                                elif _has_arrow(plan, (45, 35, 900, 720)):
                                    gap("NORTH_ARROW_LOCATION_UNVERIFIED", profile.plan_page,
                                        "Arrow-like vector occurs outside the reviewed north-arrow panel")
                                else:
                                    _add(findings, "NORTH_ARROW_MISSING", profile.plan_page,
                                         "Three-line vector arrow absent from verified north-arrow panel")
                        else:
                            gap("NORTH_ARROW_VISUAL_REVIEW", profile.plan_page,
                                "Arrow style not covered by bounded vector detector")
                    elif profile.north_arrow_required is None:
                        gap("NORTH_ARROW_APPLICABILITY", profile.plan_page,
                            "North-arrow requirement and relevant region not confirmed")

                    if profile.road_allowance_label_required is True:
                        if "ROAD ALLOWANCE" not in map_text.upper():
                            if _image_overlaps(plan, profile.map_panel) or not map_text.strip():
                                gap("ROAD_LABEL_RASTER_OR_UNREADABLE", profile.plan_page,
                                    "Map label may be raster/outlined; native-text absence is not proof")
                            else:
                                _add(findings, "ROAD_ALLOWANCE_MAP_LABEL_MISSING", profile.plan_page,
                                     "No ROAD ALLOWANCE label in verified map region; title/legend text is not a substitute")
                    elif profile.road_allowance_label_required is None:
                        gap("ROAD_ALLOWANCE_APPLICABILITY", profile.plan_page,
                            "Road-allowance interest/label scope not established")

                    if title_raster:
                        gap("TITLEBLOCK_RASTER_UNVERIFIED", profile.plan_page,
                            "Raster overlaps the title block. Check notes, document type and references visually")
                    elif profile.titleblock_notes_required is True and "NOTES:" not in title.upper():
                        _add(findings, "TITLEBLOCK_NOTES_MISSING", profile.plan_page,
                             "NOTES heading absent from verified title-block region")

                    if profile.document_type and not title_raster:
                        printed = re.search(r"DOCUMENT\s+TYPE:\s*([A-Z ]+)", title, re.I)
                        if printed:
                            actual = printed.group(1).strip().lower().replace(" ", "_")
                            if actual != profile.document_type:
                                document_type_conflict = True
                                _add(findings, "DOCUMENT_TYPE_CONFLICT", profile.plan_page,
                                     f"Titleblock says {actual}; independently supplied profile says {profile.document_type}")
                        else:
                            gap("DOCUMENT_TYPE_UNREADABLE", profile.plan_page,
                                "Document type not detected in title block")

                    current = None if title_raster else _clsr_field(title)
                    if source_pdf:
                        source = _extract_reference(source_pdf)
                        if current and source and current != source:
                            _add(findings, "CLSR_REFERENCE_DISAGREEMENT", profile.plan_page,
                                 f"Printed {current} differs from supplied source-plan reference {source}")
                        elif not current or not source:
                            gap("CLSR_REFERENCE_UNVERIFIED", profile.plan_page,
                                "Could not confidently read current and source reference identifiers")
                    else:
                        gap("NO_SOURCE_PLAN", profile.plan_page,
                            "Recorded-plan reference not checked; independent source PDF absent")

            if profile.ia_table_required is True:
                if document_type_conflict:
                    gap("IA_APPLICABILITY_ON_CONFLICT", profile.ia_page,
                        "Printed document type conflicts with review profile; confirm IA rule before failure")
                elif profile.ia_page > len(pdf.pages):
                    gap("IA_PAGE_UNAVAILABLE", profile.ia_page, "IA table panel page not supplied")
                elif profile.document_type and title_raster:
                    gap("IA_TITLE_UNVERIFIED", profile.ia_page,
                        "Verify the document type in the mixed title panel before applying the IA rule")
                else:
                    page = pdf.pages[profile.ia_page - 1]
                    if not (page.extract_text() or "").strip():
                        gap("IA_PAGE_UNREADABLE", profile.ia_page,
                            "No native text; cannot determine whether IA table exists")
                    else:
                        part = _words_text(page, profile.ia_panel)
                        if _image_overlaps(page, profile.ia_panel):
                            gap("IA_TABLE_RASTER_UNVERIFIED", profile.ia_page,
                                "Raster overlaps the schedule. Verify all IA rows and totals visually")
                        elif "INCIDENTAL ACTIVITIES" not in part.upper():
                            full = " ".join((p.extract_text() or "") for p in pdf.pages).upper()
                            if "INCIDENTAL ACTIVITIES" in full:
                                gap("IA_TABLE_LOCATION_UNVERIFIED", profile.ia_page,
                                    "An IA heading appears elsewhere; specified panel requires visual review")
                            else:
                                _add(findings, "IA_TABLE_MISSING", profile.ia_page,
                                     "IA heading absent from both verified IA panel and complete native text")
                        else:
                            try:
                                items, total = _parse_ia(part)
                            except ValueError as exc:
                                gap("IA_TABLE_AMBIGUOUS", profile.ia_page, str(exc))
                            else:
                                if not items or total is None:
                                    _add(findings, "IA_TOTAL_OR_ROWS_MISSING", profile.ia_page,
                                         "IA heading present, but item rows or TOTAL TWS are absent")
                                elif abs(sum(items) - total) > Decimal("0.0001"):
                                    _add(findings, "IA_TOTAL_MISMATCH", profile.ia_page,
                                         f"IA sum {sum(items)} ha differs from printed total {total} ha")
            elif profile.ia_table_required is None:
                gap("IA_APPLICABILITY", profile.ia_page, "IA requirement not established for this document type")
    finally:
        if source_pdf is not None:
            source_pdf.close()

    return {"findings": findings, "unresolved": unresolved, "coverage": coverage,
            "screening_status": "ISSUES_FOUND" if findings else ("REVIEW_REQUIRED" if unresolved else "BOUNDED_SCREEN_CLEAR"),
            "formal_check_readiness": "INSUFFICIENT_EVIDENCE",
            "scope_warning": "Only verified panels and fixture-supported vectors/text checked; not an independent whole-plan, land-right, or regulatory certification."}
