# Lettering geometry acceptance — v0.2.1

## Classify before construction

1. Align the artwork to reliable source evidence; correct known camera skew or raster distortion only when reference control justifies it. Preserve lettering placement, intentional slant and contrast. A screenshot is not exact geometry; flag uncertain shapes and obtain a better source if necessary.
2. Inventory every glyph and inner/outer ring. Mark the start/end of straight stems, bars, diagonals, serif flats, smooth curves, intentional corners and curve transitions. Distinguish deliberate taper, flare, asymmetry and varying thick/thin strokes from raster artifacts. Do not use a substitute font or globally smooth a glyph.
3. Fit a line to reliable samples on each intended straight span (exclude anti-alias noise, corners and curve transitions), review residuals and anchor endpoints using the source evidence. Use one segment in the final CAD ring. When evidence establishes a common direction or constant-width stem, fit the two edges together with a shared axis and source-supported separation. Do not infer equal width for unrelated strokes or repeated glyphs with legitimate variations. Use tolerances based on source resolution, scale and narrowest feature; no universal numeric tolerance.
4. Rebuild smooth curve spans with locked transitions and bounded deviation using the existing contour utilities. At a smooth junction inspect tangent continuity (direction of the fitted curve versus the adjacent straight line); avoid kinks, overshoot and flat spots. Preserve genuine corners and tapered serifs. Tessellate adaptively with bounded chord error, not a fixed tiny step. Simplify redundant vertices without altering straight spans or topology. Preserve counters, spacing, and approved neighbouring artwork. Reconstruct matching outline and hatch boundaries together.

## Reopened CAD gate

Run the structural verifier and the lettering verifier against the exact exported drawing, not the tracing mask. Inspect all glyphs at high zoom and final title-block scale, compare registered source and fill-only and outline-visible proofs, and check actual CAD vertices. A pixelated display alone is not a CAD defect. Require an inventory of every intended straight span and evidence-supported constant-width pair, and a recorded review of all curved spans, transitions, repeated features and openings. Unresolved features block verified status. A synthetic pass or an empty/partial inventory cannot establish artistic fidelity. A logo without lettering or without any intended straight lettering spans requires a documented not-applicable review, not an empty plan reported as passing.

`python scripts/verify_lettering.py final.dxf lettering-plan.json`

The job plan records the final outline handles and ordered zero-based vertex indices (wraparound is supported), independently source-derived endpoint pairs, the endpoint and angular tolerances, and intended constant-width pairs. Set tolerances in drawing units and degrees before checking the output; do not derive the reference from the exported drawing itself. Example below uses wholly synthetic geometry; replace handles, indices, coordinates and tolerances with private job evidence. Never publish an actual job plan.

```json
{
  "endpoint_tol": 0.01,
  "angle_tol": 0.1,
  "edges": [
    {"id":"left","handle":"AA","start":0,"end":1,"reference":[[0,0],[0,10]]},
    {"id":"right","handle":"AA","start":2,"end":3,"reference":[[2,10],[2,0]]}
  ],
  "pairs": [
    {"first":"left","second":"right","axis":[0,1],"width":2,"width_tol":0.01}
  ]
}
```

The verifier requires exactly one straight segment per selected span and checks anchored endpoints and direction. For a pair it checks both directions and signed separation at the two ends of the overlapping projected interval; straight edges make these the extrema of width. It rejects crossed, non-overlapping, tapered or wrongly spaced declared constant-width pairs. It does not automatically discover glyphs, validate the completeness of the private inventory, check curves or compare reference artwork. The structural verifier independently checks closed rings, hatch boundaries and topology. For blocks or unsupported geometry, inspect separately; do not claim the flat-outline gate verified them.

## Regression and release evidence

Run `python -m pytest -q tests` from the skill directory. Synthetic cases must reject bowed stems, stair-step or redundant collinear vertices, moved endpoints, skewed directions, incorrect/tapered width, and non-overlapping pairs; valid diagonals, reversed paths, and exact stems must pass. The reopened-DXF fixture verifies wraparound index resolution. Preserve existing artwork and topology tests. Record classification coverage, source uncertainty, tolerances, curve/junction checks, vertex totals and file size, and actual-size visual review independently. Never use actual customer art, coordinates, identifiers, screenshots or drawing files as shared regression fixtures.
