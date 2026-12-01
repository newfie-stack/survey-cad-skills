# Chronological build of existing registered plans

Build the background in the order the ground was surveyed: original township survey and road allowances, then road widenings, then each registered right of way by registration date. Each plan is positioned from evidence that existed when it was made or that a later survey found and restated.

## Ordering
- Modern seven-digit plan numbers begin with a two-digit year (`YY` + sequence); older formats (for example `NNNN RS`, `NNN TR`, `HW` road plans) predate them. Sort older formats first, then by year.
- Chronology is a guide. If a later plan restates and fixes an older plan's evidence, use the later plan's statement to hold the older plan, and record that dependency.

## Holding each plan
1. **Grid plans with a geo-reference point.** Modern plans that print a reference point coordinate and a combined scale factor are placed directly: start at the printed point, use printed grid bearings, and convert printed ground distances to grid (`grid = ground × CSF`). Check every computed corner against found pins; residuals of a few centimetres confirm the plan and the pins identify each other.
2. **Older plans on assumed bearings.** Find a line the older plan shares with a newer grid plan (for example a pipeline limit the newer plan restates). The difference between the two printed bearings is the rotation of the older plan's bearing system. Apply it to every bearing of the older plan, then hold the plan on the shared evidence.
3. **Road widening plans in feet.** Walk the widening line using the printed footages from a found road pin; each calculated road pin should land on the point other plans tie to (a fit within about 0.5 m confirms the chain).
4. **Shared corners.** A corner one plan calls "Fd.I." and another plan computed is one physical point. Use the strongest determination and check the other against it.

## When a chain does not close
- A printed distance read wrongly from a poor scan shows as a misclosure whose direction agrees but length does not. Do not alter legal geometry to absorb it.
- For background display only, a network between two independently held ends may be scaled and rotated to fit (a similarity fit about the held start). Report the scale (for example 1.075 = 7.5 % stretch) as REVIEW_REQUIRED and keep the plan out of any legal output until the reading is resolved from the source.

## Verification
Report for each plan: the evidence it was held on, the closure to each found pin it should hit, and any rotation or scale applied. A plan whose ties are only to rights of way (no section evidence) and that cannot be held by shared evidence stays in local coordinates and is reported for manual alignment.

## Ends of existing plans
Reconstruct each existing R/W to the ends its plan shows, applying the same rule as a new R/W ([ends at road allowances](new-rw-from-pins.md#ends-at-road-allowances)): the boundary stops at a road allowance limit or a section line, never across an allowance, and a printed distance that reaches past the boundary is tied to the posted line on the far side of the allowance. Do not extend an end by an arbitrary length beyond the last evidence; end it where the plan's distance and the fabric put it, and check the end against the section line before drawing.
