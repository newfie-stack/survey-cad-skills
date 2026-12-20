"""Editable nested highlights for a single source-supported lobe on a flat fill."""
import numpy as np
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon
from skimage.measure import find_contours

APP = "CAD_LOGO_HIGHLIGHT"


def _rgb(base, peak, level, count):
    return tuple(round(a + (b-a)*level/count) for a, b in zip(base, peak))


def add_highlight(doc, base_handle, footprint, field, bounds, peak, *,
                  sigma=0, tolerance=0, levels=144):
    """Add to a flat master. Field rows run top to bottom, bounds refer to sample centres."""
    from dxf_tools import add_regions, hatch_polygon, ordered, set_order
    base = doc.entitydb[base_handle]
    order = ordered(doc)
    if (base_handle not in order or base.dxftype() != 'HATCH' or base.rgb is None
            or base.gradient is not None or not base.dxf.solid_fill or base.has_xdata(APP)
            or base.get_layout() != doc.modelspace()):
        raise ValueError("Select a flat master solid True Color base hatch")
    if (not isinstance(footprint, Polygon) or not footprint.is_valid or footprint.is_empty
            or not hatch_polygon(base).contains_properly(footprint)):
        raise ValueError("Highlight must lie strictly inside the base and avoid its holes")
    # Lower layers are already covered by the opaque base. Protect foreground art.
    at = order.index(base_handle)+1
    for handle in order[at:]:
        other = doc.entitydb[handle]
        if other.dxftype() != 'HATCH':
            continue
        if other.has_xdata(APP) and other.get_xdata(APP)[0].value == base_handle:
            raise ValueError("Base already has a highlight stack")
        if footprint.intersection(hatch_polygon(other)).area:
            raise ValueError("Highlight would overlap another region")
    if (len(peak) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in peak)
            or type(levels) is not int or not 2 <= levels <= 255):
        raise ValueError("Expected RGB bytes and 2 to 255 levels")
    count = min(levels, max(abs(a-b) for a, b in zip(base.rgb, peak)))
    if count < 2:
        raise ValueError("Insufficient colour range for shading")
    grid = np.asarray(field, dtype=float)
    x0, y0, x1, y1 = bounds
    if (grid.ndim != 2 or min(grid.shape) < 3 or not np.isfinite(grid).all()
            or grid.min() < 0 or grid.max() <= 0 or not np.isfinite(bounds).all()
            or x0 >= x1 or y0 >= y1 or not np.isfinite(tolerance) or tolerance < 0
            or not np.isfinite(sigma).all() or np.any(np.asarray(sigma) < 0)):
        raise ValueError("Invalid tone field, bounds or smoothing parameters")
    grid = gaussian_filter(grid, sigma)
    grid = grid / grid.max() * count
    rows, cols = grid.shape
    previous = footprint
    regions = []
    for i in range(1, count+1):
        if i > 1:
            loops = find_contours(grid, i-.5)
            if len(loops) != 1 or not np.array_equal(loops[0][0], loops[0][-1]):
                raise ValueError("Use one closed highlight peak with background padding")
            r, c = loops[0].T
            poly = Polygon(np.column_stack((x0+c*(x1-x0)/(cols-1), y1-r*(y1-y0)/(rows-1))))
            if not poly.is_valid:
                raise ValueError("Invalid highlight contour")
            shape = poly.simplify(tolerance).intersection(previous)
            if (not isinstance(shape, Polygon) or not shape.is_valid
                    or not 0 < shape.area < previous.area):
                raise ValueError("Check field registration, resolution and contour tolerance")
            previous = shape
        regions.append((previous, _rgb(base.rgb, peak, i, count)))
    if APP not in doc.appids:
        doc.appids.new(APP)
    hs, ps = add_regions(doc, regions)
    for i, handle in enumerate(hs, 1):
        doc.entitydb[handle].set_xdata(APP, [(1005, base_handle), (1070, i), (1070, count),
                                            *((1070, v) for v in peak)])
    for handle in ps:
        doc.entitydb[handle].dxf.invisible = 1
    # Preserve all previous relative ordering and put the new outlines last.
    set_order(doc, order[:at]+hs+order[at:]+ps)
    return hs


def validate_highlights(entities, *, strict):
    """Only a complete, ordered, nested stack can share its own base in strict mode."""
    from dxf_tools import hatch_polygon, ring_key
    shapes = {}
    outlines = {}
    for e in entities:
        if e.dxftype() == 'LWPOLYLINE':
            outlines[ring_key(e.get_points('xy'))] = e.dxf.invisible
    parent = None
    remaining = 0
    for e in entities:
        if e.dxftype() != 'HATCH':
            continue
        poly = hatch_polygon(e)
        if not e.has_xdata(APP):
            if remaining:
                raise ValueError("Incomplete highlight stack")
            if strict and any(poly.intersection(other).area > 0 for other in shapes.values()):
                raise ValueError("overlapping hatch footprints")
            shapes[e.dxf.handle] = poly
            parent = e
            previous = poly
            expected = 1
            continue
        tags = e.get_xdata(APP)
        if [t.code for t in tags] != [1005,1070,1070,1070,1070,1070]:
            raise ValueError("Invalid highlight metadata")
        handle, i, count, *peak = (t.value for t in tags)
        if (parent is None or parent.dxf.handle != handle or i != expected
                or not 2 <= count <= 255 or i > count or any(not 0 <= v <= 255 for v in peak)
                or parent.gradient is not None or e.gradient is not None):
            raise ValueError("Invalid highlight base or order")
        if i == 1:
            spec = count, peak
            if not previous.contains_properly(poly):
                raise ValueError("Highlight crosses base or hole")
        if ((count, peak) != spec or tuple(e.rgb) != _rgb(parent.rgb, peak, i, count)
                or not 0 < poly.area < previous.area
                or poly.difference(previous).area > previous.area * 1e-10
                or any(outlines.get(ring_key(p.vertices)) != 1 for p in e.paths)):
            raise ValueError("Highlight colour, containment or hidden boundary changed")
        previous, remaining, expected = poly, count-i, i+1
    if remaining:
        raise ValueError("Incomplete highlight stack")
