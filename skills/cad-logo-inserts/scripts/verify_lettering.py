"""Check evidence-selected straight lettering edges in a reopened DXF.
The job plan is private, exhaustive by human review, and uses drawing units.
This is not a glyph classifier or substitute for artwork/curve inspection.
"""
import argparse
import json
import math
from pathlib import Path
import ezdxf


def _xy(p):
    if len(p) != 2 or not all(math.isfinite(v) for v in p):
        raise ValueError('expected finite XY pair')
    return tuple(p)


def _sub(a, b):
    return (a[0]-b[0], a[1]-b[1])


def _dot(a, b):
    return a[0]*b[0]+a[1]*b[1]


def _norm(a):
    return math.hypot(*a)


def _unit(a):
    n = _norm(a)
    if n <= 0:
        raise ValueError('zero-length direction')
    return (a[0]/n, a[1]/n)


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _angle(a, b):
    # Undirected axes: reverse traversal is equivalent.
    return math.degrees(math.atan2(abs(_cross(a,b)), abs(_dot(a,b))))


def check_edge(points, reference, endpoint_tol, angle_tol):
    """A declared straight span must be exactly one edge, with anchored endpoints."""
    if not (math.isfinite(endpoint_tol) and endpoint_tol >= 0 and
            math.isfinite(angle_tol) and 0 <= angle_tol < 90):
        raise ValueError('invalid tolerances')
    pts = [_xy(p) for p in points]
    r0, r1 = map(_xy, reference)
    axis = _unit(_sub(r1,r0))
    if len(pts) < 2:
        raise ValueError('missing span')
    a,b = pts[0],pts[-1]
    u = _unit(_sub(b,a))
    shift = min(max(_norm(_sub(a,r0)),_norm(_sub(b,r1))),
                max(_norm(_sub(a,r1)),_norm(_sub(b,r0))))
    bow = max(abs(_cross(u,_sub(p,a))) for p in pts)
    angle = _angle(axis,u)
    if len(pts) != 2 or shift > endpoint_tol or angle > angle_tol:
        raise ValueError(f'noncrisp straight span: {len(pts)-1} segments, bow={bow:.9g}, endpoint shift={shift:.9g}, angle={angle:.9g}')
    return (a,b)


def check_pair(first, second, axis, expected_width, width_tol, angle_tol):
    """Check width at both ends of the common projected interval, not at arbitrary endpoints."""
    axis = _unit(_xy(axis))
    if not (math.isfinite(expected_width) and expected_width > 0 and
            math.isfinite(width_tol) and 0 <= width_tol < expected_width and
            math.isfinite(angle_tol) and 0 <= angle_tol < 90):
        raise ValueError('invalid pair tolerances')
    a,b = map(_xy,first); c,d = map(_xy,second)
    if max(_angle(axis,_unit(_sub(b,a))),_angle(axis,_unit(_sub(d,c))),
           _angle(_unit(_sub(b,a)),_unit(_sub(d,c)))) > angle_tol:
        raise ValueError('nonparallel intended constant-width stroke')
    def project(p,q):
        return sorted([(_dot(p,axis),_cross(axis,p)),(_dot(q,axis),_cross(axis,q))])
    f,g = project(a,b),project(c,d)
    lo,hi = max(f[0][0],g[0][0]),min(f[1][0],g[1][0])
    if hi <= lo:
        raise ValueError('no shared stem interval')
    def ordinate(line,t):
        (x,y),(xx,yy) = line
        return y+(yy-y)*(t-x)/(xx-x)
    w0,w1 = (ordinate(g,t)-ordinate(f,t) for t in (lo,hi))
    if w0*w1 <= 0 or max(abs(abs(w)-expected_width) for w in (w0,w1)) > width_tol or abs(w1-w0) > width_tol:
        raise ValueError('inconsistent intended stroke width')
    return [abs(w0),abs(w1)]


def verify(dxf, plan):
    doc = ezdxf.readfile(dxf)
    edges = plan['edges']; pairs = plan['pairs']
    if not edges:
        raise ValueError('empty straight-edge inventory')
    resolved = {}
    for item in edges:
        name = item['id']; handle = item['handle']; start,end = item['start'],item['end']
        e = doc.entitydb.get(handle)
        if name in resolved or e is None or not e.is_alive or e.dxftype() != 'LWPOLYLINE' or not e.closed or e.dxf.layer != 'LOGO-OUTLINE' or e.dxf.elevation != 0 or tuple(e.dxf.extrusion) != (0,0,1) or any(v[2] for v in e.get_points('xyb')):
            raise ValueError('invalid or duplicate selected outline')
        pts = e.get_points('xy'); n = len(pts)
        if type(start) is not int or type(end) is not int or not (0 <= start < n and 0 <= end < n) or start == end:
            raise ValueError('invalid span indices')
        span = [pts[(start+i)%n] for i in range((end-start)%n+1)]
        resolved[name] = check_edge(span,item['reference'],plan['endpoint_tol'],plan['angle_tol'])
    widths = []
    for pair in pairs:
        if pair['first'] == pair['second']:
            raise ValueError('pair must use two distinct edges')
        widths.append(check_pair(resolved[pair['first']],resolved[pair['second']],pair['axis'],pair['width'],pair['width_tol'],plan['angle_tol']))
    return {'selected_edges_passed':len(resolved),'selected_pairs_passed':len(widths),'widths':widths,'scope':'selected straight spans only; coverage and curve review separate'}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dxf'); p.add_argument('plan'); a=p.parse_args()
    print(json.dumps(verify(a.dxf,json.loads(Path(a.plan).read_text())),indent=2))
