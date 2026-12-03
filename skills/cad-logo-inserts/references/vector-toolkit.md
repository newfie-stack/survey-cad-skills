# Reusable vector toolkit (v0.2.0)

## Runtime and scope

The scripts are executable Python utilities, not a remote service. From the skill directory, use a Python 3.10+ environment with `requirements.txt` installed (only install dependencies where permitted). Run `python -m pytest -q tests`. No network calls are made by the scripts. The CAD utilities currently support flat R2013 model-space drawings; block traversal, template fitting and native DWG/AutoCAD insertion are not automated here. The existing template checklist still applies.

## 1. Trace classified artwork

Use source evidence to create binary grayscale PNG masks (0 background, 255 inside). Keep each original region and its colour separate. Trace a detail at its native resolution; register it with identifiable points to the full logo. Record source and target dimensions; prefer a uniform transform. If differing proportions require nonuniform registration, disclose the discrepancy and obtain approval if the resulting shape is uncertain. Do not use a guessed font.

`python scripts/trace_artwork.py plan.json new-master.dxf`

Example plan (synthetic; masks supplied by the job):

```json
{"units":4,"regions":[{"mask":"shape.png","rgb":[10,90,30],"transform":[0.1,0,0,-0.1,0,10],"simplify":0.5,"min_area":0}]}
```

Each affine transform is `[a,b,d,e,xoff,yoff]`, applying `x'=a*x+b*y+xoff; y'=d*x+e*y+yoff`. Input masks use image pixels, y down. DXF units and final base are explicit. Regions are drawn in listed order; derive disjoint or intentional nested regions with shared boundaries where appropriate. Marching squares extracts half-pixel contours; even/odd parity preserves holes and nested islands. `simplify` is in pixels and `min_area` in square pixels; nonzero thresholds can remove real holes as well as specks. Use zero thresholds for detail until comparison establishes what may safely be removed. `contours.trace_mask` and `dxf_tools.add_regions` can also be called from Python for polygon boolean reconstruction. The trace script does not classify colours, infer image alignment or determine whether the selected mask is correct.

## 2. Smooth selected contours, not the whole logo

First open the DXF and inspect actual vertices and redraw order. If a smooth edge has raster ripples, split the ring at verified tips, cusps and junctions. For each curved span use `contours.smooth_edge`; for a ring use `contours.smooth_ring`. The CLI `python scripts/smooth_contours.py smoothing-plan.json result-ring.json` writes only a new XY ring (not a DXF). The JSON keys are `points`, `cuts` (zero-based corner indices), `straight` (span start indices), `rms`, `input_step`, `output_step`, `lock_length`, `max_deviation`. At least two cuts are required. Points must be finite and must not repeat the closing point. All length parameters are in CAD units.

The method is arc-length resampling, cubic smoothing spline with squared residual budget `n*rms²`, Gaussian endpoint correction, exact endpoint restoration and straight-segment tessellation. Choose input step near the source pixel footprint, output step smaller than the relevant plot tolerance, RMS near measured ripple amplitude, lock length small relative to a span, and max deviation below the narrowest intended gap/border. Start conservatively and compare the plotted result. The tool checks discrete Hausdorff distance and polygon validity; this is not a formal analytic chord-error bound or proof of artistic fidelity. Check tight-radius spans at a finer sampling step. Never smooth deliberate jagged detail. A straight span is reduced to a single segment between its original corners, within the specified deviation. No live spline is delivered.

## 3. Selective DXF revision

Use `dxf_tools.replace_regions(source, output, remove_hatches=[...], remove_outlines=[...], regions=[(polygon, rgb), ...])` in a Python job script (put `scripts` on `PYTHONPATH`). Identify handles from the actual source, never from a prior logo. Select a contiguous hatch draw-order slot and all corresponding obsolete outlines; retain outline rings still used by unselected hatches. Before editing, check ring topology and source fidelity. Build neighbouring regions from shared smoothed geometry, for example `gold = outer.difference(inner)` and `body = inner.intersection(outer)`. Confirm shared edges, colour assignments, intended coverage, holes and thin strips; do not indiscriminately use buffer(0) or make_valid on approved shapes. Inspect coverage, overlap, and before/after area for each region. The replacement utility rejects a footprint change inside unselected hatch geometry (area tolerance 1e-8 drawing units squared); it cannot prove that arbitrary selected colour changes are correct. Maintain the same colour and compositing order for unchanged highlights. If a change involves noncontiguous hatches or a partially shared boundary, make a carefully scoped job-specific implementation and run equivalent preservation tests; do not bypass the guard silently.

Output is a fresh file; source is untouched. Unselected DXF entity tags (including paths, attributes and handles) and relative draw order are compared after save/reopen; the output is removed on failed verification. The strict verifier requires a matching outline for every hatch ring. If intentional tonal hatches lack separate outlines, `strict_boundaries=False` or the CLI flag can relax that check only; document why, and manually verify the actual feature outlines and tone boundaries. The topology checks remain mandatory. If a prior approved file fails strict topology, report this as a pre-existing issue instead of calling it clean or modifying it automatically.

## 4. Reopen and inspect

`python scripts/verify_geometry.py new-master.dxf --proof fill-proof.png`

Checks include file version, current layer, allowed model-space types, valid closed straight outlines and hatch rings, true-colour fill, duplicate rings, boundary coincidence (strict mode), relative draw order and ezdxf audit errors/fixes. The proof reads the actual saved hatch geometry in draw order with open islands. It is fill-only, not a native AutoCAD plot. Compare aligned source and result at identical scale with a detailed crop and target-size proof. The existing verification checklist remains authoritative for title-block testing. For files containing blocks or other unsupported constructs, inspect separately; do not report this verifier as covering those constructs.

## 5. Regression gates

The synthetic tests exercise subpixel tracing, nested openings, fine branch retention, independent waviness measurement, exact locked corners, straight spans, invalid geometry, shared hatch boundaries, unchanged serialized entities, output rollback, protection of retained artwork, reopened colour and hole proofs. No customer images or drawings are included. Add a synthetic regression whenever a new defect is discovered. A passing test suite is not native AutoCAD acceptance or approval of a job's artwork.
