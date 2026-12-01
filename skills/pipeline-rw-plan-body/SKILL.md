---
name: pipeline-rw-plan-body
description: Use when assembling the body of a pipeline right-of-way plan: new R/W from field boundary pins, every existing registered plan as background in registration order, areas by quarter, a missing-R/W check, and collision-aware labels placed in one pass.
version: 1.2.0
---
# Pipeline R/W Plan Body

Use after the survey is aligned to the township fabric and each relevant registered plan has been reconstructed (see [Registered Plan Reconstruction](../registered-plan-reconstruction/SKILL.md)). The output is one drawing containing the fabric, every existing plan, the new R/W, evidence symbols and all annotation. Title block, details and certification are out of scope.

## Required order
1. **Fabric** — township/section/quarter lines and road allowances, aligned to found section evidence.
2. **Existing registered plans in registration order** — oldest first; each held on evidence established by earlier plans or found in the field ([chronological build](references/chronological-build.md)).
3. **New R/W** — from the boundary pins placed in the field ([new R/W from pins](references/new-rw-from-pins.md)).
4. **Areas** — R/W clipped by each quarter polygon; road allowances excluded.
5. **Checks** — every found R/W pin must be explained by a plotted R/W ([missing R/W check](references/missing-rw-check.md)).
6. **Annotation, one pass** — all labels for all plans placed together with collision scoring ([label placement](references/label-placement.md)).

Never label plans one at a time: a label placed before the next plan exists cannot avoid it. Draw everything first, then place every label.

## Rules
- Surveyed coordinates of new pins are authoritative; derive the R/W from them, never from sketch linework.
- Read side and width from the pin descriptions (e.g. `W BDY 15M RW` → pins on the west limit, R/W 15 m east). If descriptions disagree, use the majority and report the others.
- A R/W takes no area in a road allowance: its boundary stops at the allowance limit and never runs into or across it. Distances are tied to the posted boundary, which may lie on the far side of the allowance ([ends at road allowances](references/new-rw-from-pins.md#ends-at-road-allowances)).
- A R/W ends at a site or at a boundary. An end that stops at neither is either extended through found R/W pins toward the boundary (flagged for review) or reported — never silently closed.
- Bearings are grid (state the CRS); printed distances are ground. State the combined scale factor and its source.
- A plan not tied to section evidence stays out of the assembled drawing and is reported for manual alignment.
- Fill job facts (client/operator, job reference, parts, landowners) from the job's own documents and record the source of each value ([job facts](references/job-facts.md)). A value the documents cannot support is reported, not guessed.
- The base drawing produced by earlier steps is never edited in place; write a separate output and tag generated entities so a rerun replaces only its own work.

## Output
The assembled drawing plus a report: boundary pins used (in route order), side and width, area per quarter, every plan drawn and every plan skipped with the reason, each filled value with its source, label clash count, and all CHECK items.

## Tests
[Synthetic plan-body specifications](tests/plan-body-specs.md) — numeric expectations for R/W construction, quarter areas, scale factor, label ordering, end extension, the missing-R/W check and ends at road allowances. Sections 1–4, 6, 8 and 10 run in CI through [the spec tests](tests/test_plan_body_specs.py) and a stdlib [reference implementation](tests/reference_geometry.py); sections 5, 7 and 9 remain written specifications.

Use synthetic data only in this library. Professional survey judgment and current regulatory requirements take precedence.
