---
name: quarter-completeness-encumbrance
description: Use when checking that every registered plan, title interest and encumbrance affecting a quarter section has been found and shown in a survey background.
version: 1.1.0
---
# Quarter Completeness & Encumbrance Research
Use after reconstructing a parcel or quarter and before claiming a complete registered-interest background. Consult authoritative land titles and registered-plan indexes where legally accessible. Distinguish boundary-bearing registered plans from title interests and unregistered/contextual GIS data. Record sources, dates, status, plan identifiers and outstanding research; never assert that a quarter is clear solely because a GIS layer is empty. See [completeness protocol](references/completeness-protocol.md).

## Worked example (synthetic)
Quarter NE-1-1-1-W9M (synthetic).

| Source | Item | Boundary-bearing? | Shown? |
|---|---|---|---|
| Title, registered plans | Plan 991 0001 road widening | yes | yes |
| Title, caveats | Pipeline R/W agreement, plan 001 0002 | yes | yes |
| Title, caveats | Utility right of way, no plan | no | noted only |
| Field | Two found R/W pins, no matching plan | unknown | **outstanding** |
| GIS disposition layer | empty | n/a | not evidence of a clear quarter |

Status: incomplete. One outstanding item: find the plan for the two found R/W pins (search the plan index by quarter, then by operator) before calling the background complete. Record the search date and the index used.
