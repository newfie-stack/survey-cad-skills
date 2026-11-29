---
name: field-note-observation-extraction
description: Use when turning field notes, point files or field sketches into survey observations: point roles, found/placed status, boundary pins, feature topology, job facts from fillable field-note forms.
version: 1.2.0
---
# Field Note Observation Extraction
Extract point identifiers, descriptions, bearings, distances, offsets, evidence states, feature labels and contextual topography. Surveyed point coordinates remain authoritative for their own observations; sketch linework alone is not proof of surveyed connectivity. Separate proposed/new survey, existing registered boundaries, ties, traverses, utility reports and physical features. Resolve point-to-feature and side membership before drafting. Read [field-note evidence rules](references/field-note-evidence-rules.md).

## Worked example (synthetic)
Point file rows (PNEZD, local metres):

```
101,5000.00,1000.00,0,FD IP SEC COR
102,5200.00,1000.00,0,PL W BDY 15M RW
103,5500.00,1000.00,0,PL W BDY 15M RW
104,5350.00,1030.00,0,FD 15M RW PLAN 123 4567
105,5300.00,1002.00,0,TP 1.2 DEPTH
```

| Point | Role | Status | Membership |
|---|---|---|---|
| 101 | section corner | found | ATS fabric, holds the plan |
| 102, 103 | new R/W boundary | placed | west limit of the new 15 m R/W |
| 104 | existing R/W monument | found | evidence that plan 123 4567 must be plotted |
| 105 | buried pipe shot | observation | physical feature only, never a boundary |

Do not join 102 to 104 because they are close on the sketch: they belong to different interests. A found R/W pin with no plotted plan is reported, not ignored.
