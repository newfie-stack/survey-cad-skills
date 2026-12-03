"""Explicit, bounded vector tracing and selective contour smoothing.
Coordinates and tolerances use the same units as the input points.
No client artwork, coordinates or entity handles are embedded.
"""
import numpy as np
from scipy.interpolate import splprep, splev
from skimage.measure import find_contours
from shapely.geometry import Polygon, GeometryCollection, LineString
from shapely.ops import unary_union
from shapely.validation import make_valid


def polygons(g):
    if g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    return [p for a in getattr(g, 'geoms', []) for p in polygons(a)]


def trace_mask(mask, simplify=0.5, min_area=1.0):
    """Trace a preclassified mask; x right, y down, in source pixels.
    Even/odd parity retains islands and nested openings. No automatic colour inference.
    Area thresholds apply to individual rings (including holes); set to 0 for fine detail.
    """
    m = np.asarray(mask)
    if m.ndim != 2 or m.dtype != bool or m.size == 0:
        raise ValueError('expected a nonempty 2-D boolean mask')
    if not np.isfinite([simplify, min_area]).all() or min(simplify, min_area) < 0:
        raise ValueError('invalid trace tolerance')
    rings = []
    for c in find_contours(np.pad(m.astype(float), 1), .5, fully_connected='high'):
        xy = np.stack([c[:, 1]-1, c[:, 0]-1], axis=1)
        if len(xy) >= 4:
            p = Polygon(xy).simplify(simplify, preserve_topology=True)
            rings.extend(p for p in polygons(make_valid(p)) if p.area >= min_area)
    result = GeometryCollection()
    for p in sorted(rings, key=lambda p: -p.area):
        result = result.symmetric_difference(p)
    if not result.is_valid:
        raise ValueError('invalid traced geometry')
    return unary_union(polygons(result))


def _points(a):
    a = np.asarray(a, dtype=float)
    if a.ndim != 2 or a.shape[1] != 2 or len(a) < 2 or not np.isfinite(a).all():
        raise ValueError('expected finite XY points')
    if np.any(np.linalg.norm(np.diff(a, axis=0), axis=1) <= 1e-12):
        raise ValueError('duplicate adjacent vertices')
    return a


def smooth_edge(points, *, rms, input_step, output_step, lock_length, max_deviation):
    """Arc-length resample, cubic smoothing spline, endpoint locking, tessellation.
    Based on the successful selective-revision method. Reject rather than silently
    repair an excessive displacement. Endpoints are restored exactly.
    """
    a = _points(points)
    params = [rms, input_step, output_step, lock_length, max_deviation]
    if not np.isfinite(params).all() or min(params) <= 0:
        raise ValueError('all smoothing parameters must be finite and positive')
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]
    L = s[-1]
    n = max(5, int(np.ceil(L/input_step))+1)
    k = max(5, int(np.ceil(L/output_step))+1)
    if max(n,k) > 200000:
        raise ValueError('sampling exceeds safety bound')
    t = np.linspace(0,L,n)
    v = np.column_stack([np.interp(t,s,a[:,i]) for i in range(2)])
    spl,_ = splprep(v.T,u=t/L,s=n*rms*rms,k=3)
    u = np.linspace(0,1,k)
    b = np.array(splev(u,spl)).T
    b += (np.exp(-((u*L)/lock_length)**2)[:,None]*(a[0]-b[0]) +
          np.exp(-(((1-u)*L)/lock_length)**2)[:,None]*(a[-1]-b[-1]))
    b[0],b[-1] = a[0],a[-1]
    old,new = LineString(a), LineString(b)
    if not np.isfinite(b).all() or not new.is_simple or old.hausdorff_distance(new) > max_deviation:
        raise ValueError('smoothing exceeds deviation or introduces self-intersection')
    return b


def smooth_ring(points, cuts, *, straight=(), max_deviation, **kwargs):
    """Smooth only between explicit corner indices; straight identifies span start indices.
    Ring is open-form XY (no duplicate closing point). Preserve every cut exactly.
    """
    a = _points(points)
    if np.array_equal(a[0],a[-1]):
        raise ValueError('remove repeated closing point')
    if not Polygon(a).is_valid or Polygon(a).area <= 0:
        raise ValueError('invalid input ring')
    cuts = sorted(set(cuts))
    if len(cuts)<2 or any(not isinstance(i,int) or i<0 or i>=len(a) for i in cuts) or not set(straight)<=set(cuts):
        raise ValueError('provide at least two valid corner indices')
    if not np.isfinite(max_deviation) or max_deviation<=0:
        raise ValueError('invalid deviation bound')
    out=[]
    for i,j in zip(cuts,cuts[1:]+[cuts[0]+len(a)]):
        seg=a[np.arange(i,j+1)%len(a)]
        if i in straight:
            b=seg[[0,-1]]
            if LineString(seg).hausdorff_distance(LineString(b))>max_deviation:
                raise ValueError('straightening exceeds deviation bound')
        else:
            b=smooth_edge(seg,max_deviation=max_deviation,**kwargs)
        out.extend(b[:-1])
    p=Polygon(out)
    if not p.is_valid or p.area<=0 or Polygon(a).boundary.hausdorff_distance(p.boundary)>max_deviation:
        raise ValueError('invalid or excessive ring revision')
    return np.array(out)
