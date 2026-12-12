"""Supplemental evidence screen for independently profiled reserve lease plots.

Only compare verified text locations. A callout is never proof of a surveyed
position, completeness of topographic coverage or registration of an interest.
"""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re

import pdfplumber

from .paired_precheck import Box, Unverified, _page, _panel


@dataclass(frozen=True)
class Callout:
    feature: str
    panel: Box
    # One or more complete renderings supported by independently checked records.
    alternatives: tuple[str, ...]
    source: str
    # Use False for a known exclusion and None for uncertain applicability.
    required: bool | None = None
    application_only: bool = False


def _normalized(value):
    return " ".join(value.upper().split())


def _ia_rows(text):
    """One supported schedule. Retain the activity class and individual identity."""
    lines = [_normalized(line) for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != "INCIDENTAL ACTIVITIES":
        raise Unverified("Cannot establish the separate IA table heading")
    items, subtotals = {}, {}
    for line in lines[1:]:
        match = re.fullmatch(r"([A-Z][A-Z /-]*?) (\w[\w.-]*) (\d{1,9}(?:\.\d{1,6})?) HA", line)
        if not match:
            raise Unverified("Unsupported activity, value or unit. Verify hectares and table layout")
        activity, label, amount = match.groups()
        if label == "SUBTOTAL":
            if activity in subtotals:
                raise Unverified("Repeated subtotal for " + activity)
            subtotals[activity] = Decimal(amount)
        else:
            if (activity, label) in items:
                raise Unverified("Repeated activity identifier " + activity + " " + label)
            items[activity, label] = Decimal(amount)
    if not items:
        raise Unverified("No individual activity rows")
    return items, subtotals


def review_reserve(path: Path, *, page_number: int, route: str,
                   callouts: tuple[Callout, ...], ia_panel: Box | None,
                   ia_required: bool | None, ia_register: dict[tuple[str, str], Decimal] | None):
    """Compare one sheet to a verified brief. Route and IA applicability are external."""
    rows = []

    def record(name, status, source, panel, note):
        rows.append(dict(feature=name, status=status, page=page_number, panel=panel,
                         source=source, evidence=note))

    def scope(required, application_only=False):
        if route not in ("application_lease", "clsr_lease"):
            return "REVIEW_REQUIRED"
        if required is False or (application_only and route == "clsr_lease"):
            return "NOT_APPLICABLE"
        return "REVIEW_REQUIRED" if required is not True else None

    def compare(pdf, item):
        pending = scope(item.required, item.application_only)
        if pending:
            return pending, "Confirm applicability" if pending == "REVIEW_REQUIRED" else "Excluded by scope"
        if not item.source.strip() or not item.alternatives or not all(s.strip() for s in item.alternatives):
            raise Unverified("No supported independent wording or record")
        observed = _normalized(_panel(_page(pdf, page_number), item.panel))
        if observed in {_normalized(s) for s in item.alternatives}:
            return "PASS", observed
        return "FAIL", f"Observed {observed}. Compare with " + " or ".join(item.alternatives)

    def ia(pdf):
        source = "Verified IA register and printed schedule"
        pending = scope(ia_required)
        if pending:
            record("IA", pending, "Brief", ia_panel, "Check schedule applicability")
            return
        if not ia_panel:
            raise Unverified("No verified schedule panel")
        items, subtotals = _ia_rows(_panel(_page(pdf, page_number), ia_panel))
        if not ia_register:
            record("IA inventory", "REVIEW_REQUIRED", source, ia_panel, "No independent activity inventory")
        else:
            for key in sorted(items.keys() | ia_register.keys()):
                value, expected = items.get(key), ia_register.get(key)
                status = "REVIEW_REQUIRED" if value is None or expected is None else (
                    "PASS" if value == expected else "FAIL")
                record("IA " + " ".join(key), status, source, ia_panel,
                       f"Printed {value} ha, register {expected} ha")
        for activity in sorted({key[0] for key in items} | subtotals.keys()):
            members = [v for (group, _), v in items.items() if group == activity]
            printed = subtotals.get(activity)
            status = "REVIEW_REQUIRED" if not members or printed is None else (
                "PASS" if sum(members) == printed else "FAIL")
            record(activity + " subtotal", status, "Printed schedule", ia_panel,
                   f"Items sum to {sum(members)} ha, subtotal {printed} ha")

    if not path.is_file():
        record("Sheet", "REVIEW_REQUIRED", "Input", None, "PDF unavailable")
    else:
        with pdfplumber.open(str(path)) as pdf:
            for item in callouts:
                try:
                    status, note = compare(pdf, item)
                except Unverified as exc:
                    status, note = "REVIEW_REQUIRED", str(exc)
                record(item.feature, status, item.source, item.panel, note)
            try:
                ia(pdf)
            except Unverified as exc:
                record("IA", "REVIEW_REQUIRED", "Printed schedule", ia_panel, str(exc))
    return dict(checks=rows, formal_check_readiness="INSUFFICIENT_EVIDENCE",
                scope="Profiled text and IA arithmetic only. Verify symbols, geometry, inventory and authority separately.")
