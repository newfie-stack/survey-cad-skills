---
name: cad-logo-inserts
version: 0.2.2
description: Use when preparing editable company-logo inserts for AutoCAD Pipeline, Well Site, or IOP title blocks. Trace supplied artwork exactly, fit each paper-space template, and verify guide-based insertion, colour, and DWG or DXF delivery.
---

# CAD Logo Inserts

## Gather the job inputs

Use the company name, the supplied complete logo, any supplied detail views, and the matching title-block templates. The complete source governs the whole composition. Use a detail view to resolve features in its corresponding area. A source logo DXF is optional. Use working copies for tracing and test insertion. Leave the supplied artwork and templates intact.

Resolve the layout, rectangle, and guide for each template independently. When a layout, rectangle, or guide is missing or ambiguous, identify the affected version and request the specific file or identification needed. Continue the work that can be verified on the other versions.

## Smooth curved highlights

For a soft curved reflection supported by the artwork, use overlapping editable True Color hatches above a continuous solid base. Preserve flat artwork, existing approved fills and native linear gradients. Never add shine from a style assumption. Sample the base and peak from the source. Use 144 steps by default, capped by the available RGB range. Keep the base intact under every shade. Hide only new construction polylines so internal seams do not plot.

In a private job script, call `highlight.add_highlight(doc, base_handle, footprint, field, bounds, peak, sigma=0, tolerance=0)` from the scripts directory after setting the flat master's draw order. Supply the approved highlight polygon in CAD units, a finite nonnegative 2D intensity grid with a single peak and dark padding, and (left, bottom, right, top) coordinates of the corner sample centres. Rows start at the top. The peak RGB tuple maps to the maximum. Use only source-supported smoothing in sample units and simplification in drawing units. Check registration first. Use a single stack per opaque base and keep its footprint clear of holes and foreground fills. The standalone toolkit also requires disjoint ordinary fills. Preserve previously approved overlapping artwork in its original compatible workflow. Stop for review on split peaks, clipping errors or conflicting art. Preserve the generated order and metadata through export.

Reopen and audit the DXF. Check the darkest through lightest transitions at high zoom and print size, then compare the source, fill proof and visible outlines. Check for stray lines, steps, lost openings and unintended coverage. For revisions keep the original separately and compare all unaffected geometry, colours and stacking order. Verify native plotting separately.

## Trace the supplied artwork exactly

- Trace directly from the supplied source using available vector or CAD tools. Preserve the emblem, lettering shapes, spacing, relative positions, proportions, colour regions, and intended openings. Trace lettering as shapes from the artwork. Avoid generative redraws, substitute fonts, stylization, and guessed details.
- Align the trace to the complete source at a common scale. Compare its silhouette, internal contours, and colour regions with an overlay or side-by-side proof at the same scale. Register each supplied detail view to its matching area and check features such as fine branches and openings. Clean duplicate edges, tracing specks, and vectorization kinks while preserving genuine detail.
- Correct all identifiable differences. Where raster resolution, blur, lighting, perspective, or conflicting views leave a real feature or colour uncertain, identify the specific area and obtain a clearer or authoritative source before marking the artwork match verified. Use supplied colour values where available. Document the evidence for any unresolved deviation.
- Use planar, closed polylines composed wholly of straight segments for all outlines, including lettering and interior holes. Use zero bulges. Keep straight runs clean and use enough vertices to make curves look smooth at final size without excessive density. The standalone drawing contains only editable logo polylines and hatches, with block containers if needed. Exclude live text, splines, arcs, and raster content.
- Put outlines on `LOGO-OUTLINE` and assign each entity explicit object colour ACI 7. Clear any true-colour override on outlines. Put editable colour hatches on `LOGO-COLOR`, using separate hatches for separate colour regions, coincident boundaries, and appropriate island loops for openings. Set the draw order with outlines in front of the hatches. Use Continuous for the logo geometry, set layer 0 current before saving, and leave behind unused template records, including template-specific text styles and linetypes such as DASHED. Retain required CAD defaults.

### Mandatory crisp lettering gate (v0.2.1)

Follow [lettering geometry acceptance](references/lettering-geometry.md) for every glyph, including holes and serifs, before smoothing, before exporting and after reopening the actual DXF. Correct raster or perspective distortion only with source-supported registration. Independently classify every contour span as intentional straight, smooth curve, or genuine detail; do not smooth the entire glyph. Fit source-supported straight edges as exactly one segment, preserving endpoints and intended orientation. Where the reference establishes parallel, constant-width stems, constrain both edges together; do not force genuinely tapered, italic or asymmetric typography into uniform strokes. Locate the actual curve/straight transitions and preserve intentional corners and smooth tangencies. Use the existing selective smoothing utilities for curves with bounded displacement and remove unnecessary vertices without compromising chord error or topology. Rebuild affected fill boundaries from the same geometry. Run `python scripts/verify_lettering.py final.dxf lettering-plan.json` against a private, evidence-backed inventory of all straight edges and applicable stroke pairs. A passing selected-span test is not proof of complete coverage; explicitly review and record all curves, junctions, counters, repeated features and unclassified spans. Reject any bowed, stepped, unintentionally tapered or inconsistent straight edge, even when the structural audit passes. Missing evidence, unresolved classification or unrun geometry checks block verified lettering status; a provisional proof may be delivered with that limitation. Never include job plans, artwork, handles or actual client geometry in the reusable skill or its tests.

### Artwork revisions: change only the requested part

- Use the latest approved artwork as the master. Treat earlier markups as evidence of defects, not permission to redraw. Identify the exact feature or colour region to change. Preserve the approved shape, position, colour, and shading of everything else. Compare aligned before-and-after proofs at the same scale. Reject any unrelated change.
- If an intended straight lettering edge looks jagged, inspect the actual DXF vertices first. A pixelated preview can make a correct edge look stepped. If the stair-steps are in the drawing, use one straight segment between the original corners. Keep the letter shape and spacing unchanged.
- When refining a detailed emblem, align the approved close-up with the full artwork. Preserve the silhouette, branch tips, and intended openings around the trunk. Remove tracing blockiness only where the reference supports it. A smoother outline that closes a real gap fails.
- Reopen the exact revised export and compare it with the approved artwork, both zoomed in and at intended title-block size. Check the editable drawing entities separately from the visual proof. If the export can’t be reopened, mark verification pending before fitting the templates.

### Execute the reusable vector toolkit

Use the [vector toolkit guide](references/vector-toolkit.md), bundled Python scripts and synthetic regression tests when a Python executor is available. Run the bundled tests first. Treat their passing result as evidence of the toolkit, not of a particular logo. If the runtime or dependencies are unavailable, report the blocker and do not claim the toolkit was executed.

1. Classify artwork into explicit colour masks; use subpixel marching squares to trace them. Register separate enlarged detail masks to the master artwork. Keep colours and openings evidence-based; never guess missing features.
2. Classify each boundary as intentional straight, mathematically smooth, or detailed/irregular. Smooth only explicit smooth spans with arc-length-resampled cubic smoothing splines, exact endpoint/corner locking and bounded geometric deviation; replace straight spans by their original endpoint segment. Do not apply global smoothing to foliage, lettering or approved detail. Use drawing-unit tolerances derived from the image resolution, output scale and local feature widths, not a fixed client-specific setting.
3. Tessellate smooth curves into straight-segment closed polylines. Reconstruct adjoining colour regions from the same shared edges using polygon operations; preserve unchanged highlight regions and their draw order. Reject self-intersections, missing holes, unintended overlaps or slivers. Do not use an automatic topology repair to erase legitimate features.
4. Select exact hatch and outline handles for a revision. Use fresh output paths and retain the approved master. Verify all unselected entity tags and relative draw order after reopening; check that new fills do not cover unselected artwork. A change in an approved feature is a failed revision, even if the rest looks better.
5. Run the topology and structural verifier on the exact output. An ezdxf structural audit alone does not detect all self-intersecting hatch rings. Inspect the colour proof, aligned source comparison, detail zoom and actual-size plot independently. The bundled fill-only proof does not simulate ACI outline display, lineweights or AutoCAD plotting. A pre-existing topology defect in approved artwork must be reported separately; do not silently change it.

For standalone master-logo requests with no template fitting requested, deliver the verified editable master at the requested units and size; otherwise declare any assumed nominal size and base point. Do not invent title-block coordinates. For subsequent fitting reuse the approved master, without retracing or restyling it. Keep client artwork, job-specific coordinates, masks, DXFs and proofs outside the plugin package.

## Fit the three title blocks

| Version | Default template | Drawing filename stem |
| --- | --- | --- |
| Pipeline | `LOGO_TEMPLATE.dxf` | `<Company Name>` |
| Well Site | `LOGO_TEMPLATE-WS.dxf` | `<Company Name>-ws` |
| IOP | `LOGO_TEMPLATE_IOP.dxf` | `<Company Name>-iop` |

Use these mappings or equivalent templates explicitly identified for each version. Apply all three rules separately to every requested version.

1. **Fit to the paper-space rectangle.** Identify the actual fit rectangle in the matching layout. Scale the entire traced logo uniformly to fit with a visible buffer on every side at final plot size. Use any placement or clear-space requirement supplied for the job. Otherwise centre the artwork within the available space and check the resulting buffer, including plotted lineweight. Fit each template independently.
2. **Pick the guide’s top endpoint.** Use the upper endpoint of the single vertical guide next to the rectangle. Resolve the position in the matching paper-space layout, accounting for coordinate-system transforms where applicable. Record the coordinates and units of the rectangle and endpoint. Use the selected endpoint even if it is offset from the artwork or outside its bounds.
3. **Preserve placement through export.** For a fitted logo point `F` and guide endpoint `G`, its displacement from the insertion point must be `F − G`. Use guide-relative block geometry with a local base of zero. For a standalone drawing, use guide-relative model-space geometry with exported drawing base zero, or keep fitted coordinates with the exported drawing base set to `G`. If using an internal block, apply the full coordinate transform only once. Match the drawing and receiving template units so the external file inserts at intended size with scale 1 and rotation 0. The standalone CAD file contains only the logo, with the title block, fit rectangle, and guide excluded.

## Verify and deliver

Follow the [verification and delivery checklist](references/verification-and-delivery.md) for each saved drawing. Reopen the final file, test-insert it as an external drawing into a copy of its matching layout, and create a colour proof at actual title-block size.

Prefer native AutoCAD 2013 DWG when it can be created and verified. When native DWG cannot be verified for every completed version, deliver the completed set as genuine AutoCAD 2013 DXF, identify the remaining DWG conversion and AutoCAD checks, and retain the correct extension. AutoCAD Map 3D 2017 is the target for the default workflow. Report verification against the exact product and format exercised.

Package the verified inserts in `<Company Name>.zip` inside a single `<Company Name>/` folder, using the stems above and the appropriate drawing extension. Attach the colour proof separately. Report which checks passed, which versions are blocked, and what remains to be checked in AutoCAD.
