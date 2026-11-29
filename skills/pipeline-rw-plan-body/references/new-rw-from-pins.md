# New right of way from field boundary pins

## Find the boundary pins
- Match descriptions such as `<side> BDY <width>M RW` (case-insensitive; `S&W BDY` names two sides). The most common side and width win; pins with other values are reported.
- The same physical pin may be shot under two point numbers (for example a new number and a number from an earlier survey). Treat points within 0.05 m as one pin and keep the job's own (shortest) number.

## Order the route
1. Sort pins along their principal axis and start from one extreme.
2. Chain by nearest neighbour.
3. Direction: start at the first part's FROM site if a site point exists, otherwise away from the last part's TO site; with no parts, run south-to-north (or west-to-east).

## Side and width
For pins on the west limit the R/W lies east. For each segment compute the right-hand normal; if the length-weighted sum points the way the R/W should lie, offset to the right, otherwise to the left. Offset by the width with mitred joins, and close each end perpendicular to its last segment.

## Ends
- An end within about 15 m of a site point (a shot described `<LSD-sec> SITE`) terminates at the site.
- Otherwise carry the end through found R/W pins: each step at most ~100 m, turning at most ~60° from the previous segment, and strictly closer to the nearest section boundary; stop within ~2 m of a section line or road allowance. Flag every pin added this way for review.

## Areas
Clip the R/W polygon by each quarter polygon. Quarters are convex, so a convex-clip (Sutherland–Hodgman) of the possibly concave R/W is exact. Road allowances lie outside quarter polygons and are excluded automatically. Report hectares to three decimals per quarter and the total.

## Parts
Field-note job descriptions such as `P1 - SURVEY A PIPELINE FROM a TO b`, `P2 - ... FROM b TO c` split the route at the site points for `b`; each part receives its own R/W label (`<job ref> P1`, `<job ref> P2`).
