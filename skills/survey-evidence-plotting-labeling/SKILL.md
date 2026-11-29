---
name: survey-evidence-plotting-labeling
description: Use when plotting survey evidence and labelling a plan: monument symbols, section evidence stacks, bearing/distance and right-of-way labels, placed without clashes and without changing boundary geometry.
version: 1.2.0
---
# Survey Evidence Plotting & Labeling
Use after source interpretation and accepted COGO. Separate monument evidence, legal boundaries, control, annotations and review-only items. Preserve found/placed/calculated status, original evidence descriptions and the source plan's symbology. Place labels from supported coordinates and roles, never from image proximity alone. Validate scale, legibility, units, orientation, leader attachment and annotation duplication. Refer to [evidence and label rules](references/evidence-and-label-rules.md). When a drawing carries several plans, place every label in one collision-aware pass after all linework exists; see [Pipeline R/W Plan Body label placement](../pipeline-rw-plan-body/references/label-placement.md).

## Worked example (synthetic)
A course bearing 0°00'00", 300.00 m, R/W lies east, labels go west (outside):

- Text rotation 90° (readable), so its up vector points west, away from the line.
- Stack, top to bottom: `0°00'00"` then `300.00` — the distance sits nearest the line.
- Gap from line to nearest text edge: one fixed gap for every line label on the plan.
- R/W label on the same side, top to bottom: `(OPERATOR)`, `15 P/L R/W`, `PLAN 123 4567` — operator farthest.
- Found monument: solid circle. Placed monument: square with an X and a masked interior.
- If the best position overlaps existing text, try the other side and slide along the line before accepting a line overlap; never move the geometry.

The orientation rules are executed in [the plan-body specification tests](../pipeline-rw-plan-body/tests/test_plan_body_specs.py).
