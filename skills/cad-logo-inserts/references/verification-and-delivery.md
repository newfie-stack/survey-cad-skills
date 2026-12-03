# Verification and delivery checklist

Use a separate check record for Pipeline, Well Site, and IOP. Record the input template and layout, rectangle extents, guide endpoint, units, fitted scale, minimum clear margins, drawing format, and the actual verification application. Mark each check passed, failed, or pending and identify the evidence for the result.

## Artwork

- [ ] Compare the trace with the supplied complete reference in a registered overlay or aligned same-scale comparison. Check emblem and lettering shapes, alignment, spacing, proportions, internal holes, and colour region boundaries.
- [ ] Inspect each supplied detail view against the corresponding traced area. Check that real branches, openings, and other fine features remain visible at finished size. Resolve differences between the references before marking the affected features verified.
- [ ] Inspect the corrected trace for duplicate edges, tracing specks, gaps, self-intersections, and unwanted kinks. Confirm that every removal is a tracing artifact.
- [ ] Check the colours against the supplied artwork or specified colour values. Identify any region where image quality or lighting prevents verification. Record any remaining uncertainty about artwork fidelity as pending.

1. **One-region colour edit:** Pass if only the requested green region darkens and the adjacent black highlight retains its original shape, position, and tone. Fail if the highlight shifts, new shine appears on the green, or any other artwork changes.
2. **Jagged straight edge:** Pass if the reopened DXF has one straight segment between the original corners of each intended straight diagonal. Pixelation alone isn’t a geometry defect. Fail if the drawing contains stair-step vertices or the correction changes the corners or spacing.
3. **Detailed tree:** Pass if the reopened DXF preserves the approved silhouette, branch tips, and intended trunk openings. Fail if rounding or thickening changes the silhouette or closes an opening that should remain visible at title-block size.

## Reopen and inspect the exported drawing

- [ ] Reopen the exact file intended for delivery and confirm that it is a genuine AutoCAD 2013 drawing in the stated format. Inspect saved entities, including inside any logo block.
- [ ] Confirm that outline and hole polylines are planar, closed, and straight-segment only with zero bulges. Confirm that the saved drawing contains editable logo geometry and editable hatches, with text, spline, arc, raster, external references, and template geometry absent.
- [ ] Confirm that every outline is on `LOGO-OUTLINE` with explicit object ACI 7 and no true-colour override. Confirm that hatches are on `LOGO-COLOR`. Inspect each hatch's closed boundary loops, coincident outlines, distinct colour regions, and intended open islands.
- [ ] Verify that draw order places the outlines in front of the hatches. Confirm Continuous linetypes, current layer 0, and removal of unused template-specific styles and linetypes. Confirm that the unused template rectangle, guide, and title block are absent from the delivery drawing.
- [ ] Inspect the saved drawing base and any internal block transforms. Confirm that logo points are stored at the intended offsets from the guide endpoint. Verify unit handling before testing insertion.

## Test the external insert and colour plot

- [ ] In a fresh copy of the matching title block, use the matching paper-space layout. Insert the reopened standalone file at the recorded top endpoint of the single vertical guide, at scale 1 and rotation 0. Check for unintended unit conversion or duplicate base offsets.
- [ ] Compare the inserted artwork against its intended fitted position. Check identifiable artwork points and extents against the expected positions, all four margins, and the full artwork's scale and orientation.
- [ ] Plot or render each inserted version in colour at actual title-block size. Inspect clear space, legibility, all fill regions, open holes and fine features, and the outline-over-hatch draw order. An outline-only view cannot verify fills. Attach one separate colour proof showing every completed version at its intended plot scale and identify each version. If a renderer simulates insertion, record it as simulated and keep any unrun AutoCAD checks pending.
- [ ] Where available, perform the insert and colour check in AutoCAD Map 3D 2017. If another application is used, name it and list the target-application checks still pending. Repeat all affected checks after any conversion or save that changes the drawing format.

## Package and report

- [ ] Deliver an AutoCAD 2013 DWG set when every completed drawing can be verified as DWG. Otherwise deliver the set as valid AutoCAD 2013 DXF with `.dxf` extensions, state that DWG conversion is still needed, and identify the checks to repeat in AutoCAD. Verify the actual format before naming the file.
- [ ] Inspect the final ZIP listing. A complete package contains one company-named folder with these three drawing files in the same verified drawing format. Put the colour proof outside the ZIP.

| ZIP entry relative to the archive root | Version |
| --- | --- |
| `<Company Name>/<Company Name>.<dwg-or-dxf>` | Pipeline |
| `<Company Name>/<Company Name>-ws.<dwg-or-dxf>` | Well Site |
| `<Company Name>/<Company Name>-iop.<dwg-or-dxf>` | IOP |

- [ ] Confirm the ZIP is named `<Company Name>.zip` and opens cleanly. For a partial delivery, explicitly name each missing or blocked version and its blocker.
- [ ] Report exactly which files were reopened, which templates received test inserts, which versions were checked in colour at final size, the applications used, and which artwork, conversion, or AutoCAD checks remain pending.
