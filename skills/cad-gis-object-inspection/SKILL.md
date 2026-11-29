---
name: cad-gis-object-inspection
description: Use when asked what is in a DXF, DWG, shapefile or GeoJSON before editing it: inventory and classify entities, layers, attributes, CRS and extents without changing source geometry or inventing identities.
version: 1.1.0
---
# CAD/GIS Object Inspection

Read available CAD/GIS entities, layer names, geometry types, extents, CRS, units, object attributes and source identifiers. Preserve each source feature's stable ID and raw evidence. Classify geometry and attribute roles as observations with explicit uncertainty; distinguish source facts from inferred interpretation. Route exact coordinate transformations, topology, intersections and file writing to deterministic validated libraries. Never assume layer names alone prove legal boundary identity. Do not mutate input files during inspection. Produce an evidence register containing entity ID, geometry type, source layer, attributes, CRS, classification, confidence and unresolved questions.

## Worked example (synthetic)
Evidence register for an incoming DXF (synthetic):

| Entity | Type | Layer | Attributes | Classification | Confidence | Question |
|---|---|---|---|---|---|---|
| 2F1 | LWPOLYLINE, closed, 4 vertices | `DISP` | none | disposition outline | medium | which plan created it? |
| 2F2 | TEXT `PLAN 123 4567` | `DISP-TXT` | height 2.5 | annotation for 2F1 | medium | is 2F2 inside 2F1? |
| 2F3 | LINE | `0` | none | unknown | low | layer 0 carries no meaning |
| 2F4 | INSERT `FOUND_PIN` | `EVID` | DESC `FD IP` | found monument | high | — |

Units: header says metres; extents 5000–5600 E, 900–1100 N fit a local grid, not UTM, so the CRS is **unknown**: ask before any transformation. Nothing in the file was edited.
