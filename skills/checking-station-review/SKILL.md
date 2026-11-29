---
name: checking-station-review
description: Use when a CAD, GIS or automation deliverable needs an independent check before release: run deterministic checks (integrity, schema, layers, CRS, geometry, closure, areas, readback) first, then interpret, and return PASS, FAIL, REVIEW_REQUIRED or BLOCKED.
version: 1.1.0
---
# Checking Station Review

Identify artifact version, input evidence, acceptance criteria and intended use. Perform deterministic checks first: file integrity, schema, required layers and fields, coordinate system, geometry validity, topology, closure, widths, areas, counts, tolerances and round-trip readback as applicable. Separate hard failures from warnings and missing evidence. Use AI only to interpret results, propose diagnoses and prepare reproducible defect reports. Do not convert warnings into PASS without explicit approved criteria. Return PASS, FAIL, REVIEW_REQUIRED or BLOCKED with measured evidence and reviewer identity. An artifact opening successfully is not proof of technical correctness.

## Worked example (synthetic)
Acceptance criteria: closed outline, area 1.500 ha ± 0.001, width 15.00 m ± 0.01, required layers `NEWSURVEY` and `BOUND`, DXF reopens.

| Check | Measured | Result |
|---|---|---|
| DXF reopens, entity count unchanged | 412 / 412 | pass |
| Required layers present | both | pass |
| Outline closed | gap 0.000 m | pass |
| Area | 1.4998 ha | pass |
| Width at every vertex | min 14.98 m at vertex 7 | **fail** |
| Labels overlapping linework | 2 | warning |

Verdict: **FAIL** — width below tolerance at vertex 7 (likely a missed mitre). The two label overlaps are warnings and do not change the verdict; they are not passed silently either.
