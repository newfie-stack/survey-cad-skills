# Synthetic plan-body specifications

All coordinates are synthetic, in a local grid frame (metres). Bearings north-zero clockwise.

## 1. Straight R/W, two quarters
Pins described `Pl W BDY 15M RW` at (1000, 200), (1000, 500), (1000, 1200). Quarter A: x 800–1600, y 0–800. Quarter B: x 800–1600, y 800–1600.
- Route order 200 → 500 → 1200 (south to north); R/W lies east (offset right of travel).
- Opposite limit x = 1015.
- Area A = 0.900 ha, B = 0.600 ha, total 1.500 ha.

## 2. Bend with mitre
Pins (1000, 0), (1000, 400), (1100, 700), west limit, width 15.
- Opposite limit vertices (1015.000, 0.000), (1015.000, 397.566), (1114.230, 695.257).
- Polygon area 10 706.9 m²; clipped by y 0–400: 6 001.0 m²; by y 400–800: 4 705.9 m².

## 3. Bearing/distance stack order
Course bearing 0° (northward), R/W east, labels outside (west). Text rotation 90°, its up vector points west (away from the line) → stack top-to-bottom: bearing, then distance (distance nearest the line). Same course with labels east → top-to-bottom: distance, then bearing.
Readable rotations: bearing 0° → 90°, 90° → 0°, 180° → 90°, 270° → 0°, 135° → 315°, 225° → 45°.

## 4. R/W label
Three rows `(OPERATOR)`, `15 P/L R/W`, `PLAN 123 4567`: measured from the R/W, `(OPERATOR)` is farthest and `PLAN …` nearest, whichever side the label falls.

## 5. End extension
Boundary pins (1000, 600), (1000, 300), (990, 200); found R/W pins at (990, 120), (990, 40), (990, 0.5), and a side pin (1150, 180); section line y = 0. Expected extension: (990, 120), (990, 40), (990, 0.5); the side pin is rejected (turn > 60°). An end within 15 m of a `SITE` point is not extended.

## 6. Combined scale factor (UTM zone 12, k0 0.9996, geoid −15 m)
- E 440 000, N 5 600 000, elevation 800 m → 0.999521.
- E 500 000 (central meridian), N 5 600 000, elevation 0 m → 0.999602.

## 7. Missing R/W check
Found R/W pins P1 (on a plotted limit, 0.01 m), P2 (15.0 m from any plotted limit), P3 (188 m away). Expected: P1 explained; P2 and P3 flagged. If P2 and P3 share a point-number family and lie on one line parallel to a surveyed buried pipe, report them as one probable unplotted R/W with "registered plan missing".

## 8. Registration order
`2420746, 9023138, 2825 RS, 0821283, 9120463, 2021060` sorts to `2825 RS, 9023138, 9120463, 0821283, 2021060, 2420746`.

## 9. One-pass labelling
Two plans drawn, then labelled: neither plan's label box overlaps the other plan's outline or label. Labelling plan 1 before plan 2 exists is a failure of this specification.

## 10. Ends at road allowances
Section A: west line x = 0, east line x = 1600 (posted: NE corner and E.1/4). A 20.12 m north–south road allowance lies west of section A (its west limit, x = −20.12, is the posted east boundary of the section beyond) and another lies east of it (x = 1600 to 1620.12). An existing R/W runs east from the west road allowance: south limit y = 500, bearing 90°, width 15 m north.
- Boundary: x = 0 to x = 1600 on both limits; it does not enter either road allowance.
- Area 2.400 ha (1600 × 15).
- West-end distance tied to the posted line: 1620.12 m on each limit.
- A drafted end at x = 1645 (carried across the east allowance) is wrong by 45.00 m.
