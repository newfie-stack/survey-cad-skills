"""Read-only comparison of two drafts against one independently selected record.

Restricted to reviewer-verified native text and north-up rectangular vector
plots. Registration and style assignments are external evidence. Never align
the plots by fitting the very boundary being tested.
"""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
from functools import cache, partial
from hashlib import file_digest
from itertools import combinations
from decimal import Decimal
from math import isfinite
from pathlib import Path
import re

import pdfplumber
from pdfminer.pdftypes import stream_value

from .pdf_precheck import ReviewProfile, _has_arrow, _image_overlaps, _words_text, inspect_plan
from .triage import check_workspace_areas

Box = tuple[float, float, float, float]
RGB = tuple[float, float, float]


@dataclass(frozen=True)
class Plot:
    """Confirmed grid, PDF bottom-left (points) at grid zero and solid RGB keys."""
    grid: str
    origin_pt: tuple[float, float]
    points_per_m: float
    lease_rgb: RGB
    pipeline_rgb: RGB
    # Explicitly recognized non-corridor styles, e.g. equipment, fence and TWS.
    other_rgb: tuple[RGB, ...] = ()


@dataclass(frozen=True)
class Sheet:
    path: Path
    profile: ReviewProfile
    plot: Plot | None = None


@dataclass(frozen=True)
class PairRules:
    """Set only from the brief, never inferred from names or occupation."""
    same_facility: bool | None = None
    retain_lease: bool | None = None
    show_pipeline: bool | None = None
    position_tolerance_m: float | None = None
    area_tolerance_ha: Decimal | None = None
    # Optional, on the workspace IA page. Arithmetic only, even on a type conflict.
    overlap_panel: Box | None = None


class Unverified(Exception):
    """Insufficient evidence for this check. Other checks can still run."""


def _panel(page, box):
    left, top, right, bottom = box
    if not (0 <= left < right <= page.width and 0 <= top < bottom <= page.height):
        raise Unverified("Panel lies outside the page")
    if page.rotation or page.bbox[:2] != (0, 0) or _image_overlaps(page, box):
        raise Unverified("Rotated, offset or raster panel needs visual review")
    text = _words_text(page, box)
    if not text.strip():
        raise Unverified("No native text in the verified panel")
    return text


def _field(text, label, pattern):
    lines = [line.strip() for line in text.splitlines()
             if re.match(label, line.strip(), re.I)]
    match = re.fullmatch(label + r"\s*(" + pattern + r")", lines[0], re.I) if len(lines) == 1 else None
    if not match:
        raise Unverified("Missing, ambiguous or unsupported field: " + label)
    return match[1]


def _ha(text, label):
    return _field(text, label, r"[0-9]{1,12}(?:\.[0-9]{1,8})?\s+ha").split()[0]


def _page(pdf, number):
    if pdf is None or not 1 <= number <= len(pdf.pages):
        raise Unverified("Required sheet or page unavailable")
    return pdf.pages[number - 1]


def _title(pdf, sheet):
    return _panel(_page(pdf, sheet.profile.plan_page), sheet.profile.title_panel)


def _rgb(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3 or not all(
            isfinite(x) and 0 <= x <= 1 for x in value):
        raise Unverified("Expected a solid RGB vector style")
    # PDF writers round fractional RGB components. Compare at eight bits.
    return tuple(round(x * 255) for x in value)


@dataclass(frozen=True)
class Features:
    lease: Box
    pipeline: Box | None
    pipeline_id: str | None
    extent: Box


def _features(pdf, sheet):
    plot = sheet.plot
    if plot is None or not plot.grid.strip():
        raise Unverified("No verified north-up grid and style assignments")
    x, y = plot.origin_pt
    scale = plot.points_per_m
    if not all(isfinite(v) for v in (x, y, scale)) or scale <= 0:
        raise Unverified("Invalid map registration")
    lease_key, pipe_key = _rgb(plot.lease_rgb), _rgb(plot.pipeline_rgb)
    other_keys = {_rgb(colour) for colour in plot.other_rgb}
    if lease_key == pipe_key or {lease_key, pipe_key} & other_keys:
        raise Unverified("Lease and pipeline styles are indistinguishable")
    page = _page(pdf, sheet.profile.plan_page)
    panel = sheet.profile.map_panel
    text = _panel(page, panel)
    left, top, right, bottom = panel

    def ground(bounds):
        a, b, c, d = bounds
        result = ((a-x)/scale, (page.height-d-y)/scale, (c-x)/scale, (page.height-b-y)/scale)
        if not all(map(isfinite, result)) or result[0] >= result[2] or result[1] >= result[3]:
            raise Unverified("Invalid or degenerate plot extent")
        return result

    found = {lease_key: [], pipe_key: []}
    unknown_style = False
    # Never use clipped rectangles from a cropped page as legal dimensions.
    for rect in page.rects:
        a, b, c, d = bounds = tuple(rect[k] for k in ("x0", "top", "x1", "bottom"))
        if a >= right or b >= bottom or c <= left or d <= top:
            continue
        if not rect["stroke"]:
            unknown_style = True
            continue
        colour = _rgb(rect["stroking_color"])
        if colour in other_keys:
            continue
        if colour not in found:
            unknown_style = True
            continue
        if a < left or b < top or c > right or d > bottom or (rect.get("dash") or ([],))[0]:
            if colour == lease_key:
                raise Unverified("Clipped or unsupported lease style")
            unknown_style = True
            continue
        found[colour].append(bounds)
    if len(found[lease_key]) != 1:
        raise Unverified("A unique rectangular lease could not be identified")
    lease = ground(found[lease_key][0])
    # An incomplete pipeline must not suppress unrelated lease checks.
    pipes = found[pipe_key]
    pipe = ground(pipes[0]) if len(pipes) == 1 else None
    pipe_id = None
    if pipe:
        labels = re.findall(r"\bpipeline\s+R/W\s*/\s*([A-Z0-9._-]+)(?=\s|$)",
                            _words_text(page, pipes[0]), re.I)
        if len(labels) == 1:
            pipe_id = labels[0]
    elif not pipes and not unknown_style and not re.search(r"\bpipeline\b|\bR/W\b", text, re.I):
        region = page.crop(panel)
        # Unrecognized linework could itself depict the corridor.
        only_arrow = (len(region.lines) == 3
                      and sheet.profile.north_arrow_style == "three_segment_vector"
                      and _has_arrow(region, sheet.profile.north_arrow_panel))
        if not region.curves and (not region.lines or only_arrow):
            pipe_id = ""  # Confirmed absence in this vector vocabulary only.
    return Features(lease, pipe, pipe_id, ground(panel))


def _compare_limits(record, draft, tolerance):
    deltas = [b-a for a, b in zip(record.lease, draft.lease)]
    if any(abs(d) > tolerance for d in deltas):
        shifts = ", ".join(f"{side} {d:+.6g}" for side, d in zip(("W", "S", "E", "N"), deltas))
        return ("LEASE_LIMIT_DISAGREEMENT",
                f"Draft minus record in metres (east/north positive): {shifts}. Verify all retained limits.")


def _compare_pipe(record, draft, tolerance):
    if not record.pipeline or not record.pipeline_id:
        raise Unverified("Record has no unique labelled pipeline R/W")
    west, south, east, north = record.pipeline
    a, b, c, d = draft.extent
    if not (a <= west+tolerance and b <= south+tolerance and
            c >= east-tolerance and d >= north-tolerance):
        raise Unverified("Draft panel does not cover the source corridor")
    if draft.pipeline_id == "":
        return ("PIPELINE_RW_MISSING",
                f"Record pipeline R/W {record.pipeline_id} has neither outline nor map label in the draft panel.")
    if not draft.pipeline or draft.pipeline_id != record.pipeline_id:
        raise Unverified("Pipeline outline or ID is ambiguous, incomplete or different")
    if any(abs(u-v) > tolerance for u, v in zip(record.pipeline, draft.pipeline)):
        raise Unverified("Pipeline extents differ. Check coverage and source identity.")


def _compare_area(record, title, tolerance):
    if tolerance is None or not tolerance.is_finite() or tolerance < 0:
        raise Unverified("Area comparison tolerance not established")
    west, south, east, north = (Decimal(str(n)) for n in record.lease)
    area = (east-west)*(north-south)/10000
    printed = Decimal(_ha(title, r"Permanent\s+lease\s*:"))
    if abs(printed-area) > tolerance:
        return ("PERMANENT_LEASE_AREA_DISAGREEMENT",
                f"Printed {printed} ha vs retained record rectangle {area:.8f} ha. "
                "Reconcile permanent lands separately from TWS.")


def _compare_ids(lease_title, workspace_title):
    ids = [_field(title, r"Facility\s+ID\s*:", r"[A-Z0-9][A-Z0-9._/-]*")
           for title in (lease_title, workspace_title)]
    if ids[0] != ids[1]:
        return ("FACILITY_ID_DISAGREEMENT",
                f"Lease ID {ids[0]} vs workspace ID {ids[1]}. Confirm the correct identifier against instructions.")


def _overlap(pdf, sheet, panel):
    page = _page(pdf, sheet.profile.ia_page)
    memo = _panel(page, panel)
    total = _ha(_panel(page, sheet.profile.ia_panel), r"TOTAL\s+TWS")
    within = _ha(memo, r"Within\s+R/W\s*:")
    outside = _ha(memo, r"Outside\s+R/W\s*:")
    result = check_workspace_areas(dict(total_ha=total, within_row_ha=within, outside_row_ha=outside))
    if result["status"] == "REVIEW_REQUIRED":
        raise Unverified(result["reason"])
    if result["status"] == "FAIL":
        return ("TWS_REGISTER_MISMATCH",
                f"Printed total {total} ha differs from {within} ha within plus {outside} ha outside the R/W. "
                "Arithmetic only. Reconcile without counting the overlap twice.")


def _duplicate_pages(sheets, pdfs):
    """Flag copied evidence without equating similar titles, grids or lease limits."""
    @cache
    def digest(path):
        with path.open("rb") as stream:
            return file_digest(stream, "sha256").digest()

    def same_page(a, b):
        left, right = sheets[a], sheets[b]
        i, j = left.profile.plan_page, right.profile.plan_page
        if i == j and (left.path.samefile(right.path) or
                       (left.path.stat().st_size == right.path.stat().st_size and
                        digest(left.path) == digest(right.path))):
            return True
        try:
            p, q = _page(pdfs[a], i), _page(pdfs[b], j)
        except Unverified:
            return False  # Missing pages are reported by their individual checks.
        # Also catch a repeated native page after repackaging or a metadata edit.
        # An XObject name alone says nothing about the referenced form/image.
        if any("XObject" in (page.page_obj.resources or {}) for page in (p, q)):
            return False
        x, y = p.page_obj.contents, q.page_obj.contents
        return (p.bbox == q.bbox and p.rotation == q.rotation and bool(x)
                and len(x) == len(y)
                and all(stream_value(u).get_data() == stream_value(v).get_data() for u, v in zip(x, y))
                and p.extract_text() == q.extract_text())

    return [(a, b) for a, b in combinations(sheets, 2)
            if pdfs[a] is not None and pdfs[b] is not None and same_page(a, b)]


def inspect_pair(lease: Sheet, workspace: Sheet, source: Sheet | None,
                 rules: PairRules) -> dict:
    """Run single-sheet screens and separately scoped cross-document comparisons."""
    findings, unresolved, checks, screens = [], [], {}, {}
    sheets = {"Lease": lease, "Workspace": workspace, "Record": source}
    duplicates = set()

    def check(role, name, page, enabled, compare):
        key = f"{role}.{name}"
        location = dict(sheet=role, page=page)
        if enabled is False:
            checks[key] = "NOT_APPLICABLE"
            return
        try:
            if enabled is not True:
                raise Unverified("Applicability not confirmed in the brief")
            if role in duplicates or (name == "FACILITY" and "Lease" in duplicates):
                raise Unverified("Confirm independent sheet assignments before comparing these inputs")
            issue = compare()
        except Unverified as exc:
            checks[key] = "REVIEW_REQUIRED"
            unresolved.append(dict(**location, code=name+"_UNVERIFIED", status=checks[key], reason=str(exc)))
        else:
            checks[key] = "FAIL" if issue else "PASS"
            if issue:
                findings.append(dict(**location, code=issue[0], evidence=issue[1],
                                     status="FAIL", severity="CORRECTION"))

    with ExitStack() as stack:
        pdfs = {role: stack.enter_context(pdfplumber.open(str(sheet.path)))
                if sheet and sheet.path.is_file() else None for role, sheet in sheets.items()}

        for a, b in _duplicate_pages(sheets, pdfs):
            duplicates.update((a, b))
            unresolved.append(dict(sheet=b, page=sheets[b].profile.plan_page,
                                   code="DUPLICATE_SHEET", status="REVIEW_REQUIRED",
                                   reason=f"{a} and {b} appear to use the same page. Verify independent inputs."))
        record_path = source.path if pdfs["Record"] and "Record" not in duplicates else None

        @cache
        def features(role):
            if not record_path:
                raise Unverified("No independent source supplied")
            return _features(pdfs[role], sheets[role])

        def identity():
            return _compare_ids(_title(pdfs["Lease"], lease), _title(pdfs["Workspace"], workspace))

        def geometry(role, compare):
            reference, current = features("Record"), features(role)
            tolerance = rules.position_tolerance_m
            if sheets[role].plot.grid != source.plot.grid:
                raise Unverified("Map grids differ")
            if tolerance is None or not isfinite(tolerance) or tolerance < 0:
                raise Unverified("Position tolerance not established")
            return compare(reference, current, tolerance)

        def permanent_area(role):
            return _compare_area(features("Record"), _title(pdfs[role], sheets[role]), rules.area_tolerance_ha)

        for role in ("Lease", "Workspace"):
            sheet = sheets[role]
            pdf = pdfs[role]
            page = sheet.profile.plan_page
            if pdf is None:
                unresolved.append(dict(sheet=role, page=page, code="SHEET_UNAVAILABLE",
                                       status="REVIEW_REQUIRED", reason="Draft unavailable"))
                continue
            # Do not apply either draft's requirements to an unassigned duplicate.
            if role not in duplicates:
                screen = inspect_plan(sheet.path, sheet.profile, record_path)
                screens[role] = screen
                for name, target in (("findings", findings), ("unresolved", unresolved)):
                    target.extend(dict(sheet=role, **item) for item in screen[name])

            check(role, "LIMITS", page, rules.retain_lease, partial(geometry, role, _compare_limits))
            check(role, "PIPELINE", page, rules.show_pipeline, partial(geometry, role, _compare_pipe))
            check(role, "PERMANENT_AREA", page, rules.retain_lease, partial(permanent_area, role))

        check("Workspace", "FACILITY", workspace.profile.plan_page, rules.same_facility, identity)
        if rules.overlap_panel is not None:
            check("Workspace", "REGISTER", workspace.profile.ia_page, True,
                  partial(_overlap, pdfs["Workspace"], workspace, rules.overlap_panel))

    return dict(sheets=screens, findings=findings, unresolved=unresolved, paired_checks=checks,
                screening_status="ISSUES_FOUND" if findings else (
                    "REVIEW_REQUIRED" if unresolved else "BOUNDED_SCREEN_CLEAR"),
                formal_check_readiness="INSUFFICIENT_EVIDENCE",
                scope_warning="Only supplied panels and verified rectangular plots. No legal or regulatory determination.")
