"""Stdlib reference implementation for the plan-body specifications (plan-body-specs.md).

Local grid frame in metres; bearings are north-zero clockwise, degrees.
"""

from __future__ import annotations

import math
import re


def bearing_vector(b):
    r = math.radians(b)
    return math.sin(r), math.cos(r)


def offset_polyline(pts, d):
    """Offset to the right of travel by d (negative = left), mitred corners."""
    def seg_line(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        nx, ny = dy / L, -dx / L  # right-hand normal
        return (a[0] + nx * d, a[1] + ny * d), (b[0] + nx * d, b[1] + ny * d)

    lines = [seg_line(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    out = [lines[0][0]]
    for (p1, p2), (q1, q2) in zip(lines, lines[1:]):
        cross = (p2[0] - p1[0]) * (q2[1] - q1[1]) - (p2[1] - p1[1]) * (q2[0] - q1[0])
        out.append(p2 if abs(cross) < 1e-9 else intersect(p1, p2, q1, q2))
    out.append(lines[-1][1])
    return out


def intersect(p1, p2, q1, q2):
    d1 = (p2[0] - p1[0], p2[1] - p1[1])
    d2 = (q2[0] - q1[0], q2[1] - q1[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    t = ((q1[0] - p1[0]) * d2[1] - (q1[1] - p1[1]) * d2[0]) / den
    return p1[0] + t * d1[0], p1[1] + t * d1[1]


def area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def clip_convex(subject, clip):
    """Sutherland-Hodgman; clip must be counter-clockwise."""
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0

    out = list(subject)
    for a, b in zip(clip, clip[1:] + clip[:1]):
        inp, out = out, []
        for i, p in enumerate(inp):
            q = inp[i - 1]
            if inside(p, a, b):
                if not inside(q, a, b):
                    out.append(intersect(q, p, a, b))
                out.append(p)
            elif inside(q, a, b):
                out.append(intersect(q, p, a, b))
    return out


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rw_polygon(pins, width, side="right"):
    opposite = offset_polyline(pins, width if side == "right" else -width)
    return list(pins) + opposite[::-1], opposite


def rw_between_lines(limit_point, bearing, width, start_line, end_line, tie_line=None):
    """R/W boundary clipped to two section/allowance lines; distance tied to the posted line.

    The boundary runs from start_line to end_line on both limits (offset to the left of travel
    by width). When tie_line is given, the distance on each limit is measured from tie_line
    (the posted line across a road allowance) to end_line; the boundary itself does not move.
    """
    d = bearing_vector(bearing)
    far = (limit_point[0] + d[0], limit_point[1] + d[1])
    left = (-d[1] * width, d[0] * width)
    other = (limit_point[0] + left[0], limit_point[1] + left[1])
    other_far = (other[0] + d[0], other[1] + d[1])
    s0, s1 = intersect(limit_point, far, *start_line), intersect(limit_point, far, *end_line)
    n0, n1 = intersect(other, other_far, *start_line), intersect(other, other_far, *end_line)
    polygon = [s0, s1, n1, n0]
    ties = None
    if tie_line is not None:
        ties = (math.dist(intersect(limit_point, far, *tie_line), s1),
                math.dist(intersect(other, other_far, *tie_line), n1))
    return polygon, ties


def readable_rotation(bearing):
    a = (90 - bearing) % 360
    if 90 < a <= 270:
        a = (a - 180) % 360
    return round(a, 9) % 360


def stack_top_to_bottom(rotation, outward, rows_line_first):
    """rows_line_first: rows listed nearest-the-line first. Returns top-to-bottom order."""
    r = math.radians(rotation)
    up = (-math.sin(r), math.cos(r))
    away = up[0] * outward[0] + up[1] * outward[1] > 0
    return list(reversed(rows_line_first)) if away else list(rows_line_first)


# GRS80 transverse Mercator point scale (Snyder 8-13 series) times elevation factor.
A, F = 6378137.0, 1 / 298.257222101
E2 = F * (2 - F)


def combined_scale_factor(e, n, elevation, central_meridian_e=500000.0, k0=0.9996, geoid=-15.0):
    lat = footpoint_latitude(n, k0)
    nu = A / math.sqrt(1 - E2 * math.sin(lat) ** 2)
    rho = A * (1 - E2) / (1 - E2 * math.sin(lat) ** 2) ** 1.5
    r_mean = math.sqrt(rho * nu)
    x = (e - central_meridian_e) / k0
    k = k0 * (1 + x ** 2 / (2 * r_mean ** 2) + x ** 4 / (24 * r_mean ** 4))
    h = elevation + geoid
    return k * r_mean / (r_mean + h)


def footpoint_latitude(n, k0):
    m = n / k0
    e1 = (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    mu = m / (A * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256))
    return (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu))


def registration_sort_key(plan):
    """Old survey-number plans (e.g. '2825 RS') first, then YYNNNNN by year with a 1950 pivot."""
    s = plan.replace(" ", "").upper()
    m = re.fullmatch(r"(\d{2})(\d{5})", s)
    if not m:
        return (0, 0, s)
    yy = int(m.group(1))
    return (1, 1900 + yy if yy >= 50 else 2000 + yy, int(m.group(2)))
