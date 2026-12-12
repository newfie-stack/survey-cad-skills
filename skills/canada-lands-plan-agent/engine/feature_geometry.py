"""Bounded PDF drawing cues, in page points. No survey reconstruction or legal classification."""
from collections import Counter
from itertools import combinations
from math import atan2, cos, degrees, dist, isfinite, pi, radians, sin, sqrt
from statistics import median

from pymupdf import Point, Rect


def edges(vertices):
    return zip(vertices, vertices[1:] + vertices[:1])


def cross(a, b, p):
    return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)


def inside(poly, p):
    return sum((a.y > p.y) != (b.y > p.y) and
               p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x
               for a, b in edges(poly)) % 2 == 1


def polygon(path):
    items = path["items"]
    if not (items and path["type"] == "s" and path["width"] and
            path["dashes"].replace(" ", "") in ("[]0", "[]0.0", "")):
        return
    if len(items) == 1 and items[0][0] in ("qu", "re"):
        q = items[0][1]
        points = [q.ul, q.ur, q.lr, q.ll] if items[0][0] == "qu" else [q.tl, q.tr, q.br, q.bl]
    elif 2 <= len(items) <= 16 and all(t[0] == "l" for t in items):
        if any(dist(a[2], b[1]) > .02 for a, b in zip(items, items[1:])):
            return
        points = [line[1] for line in items]
        if dist(points[0], items[-1][2]) > .02:
            if not path["closePath"]:
                return
            points.append(items[-1][2])
    else:
        return
    # Every corner must lie on the same side of each edge. Skip concave or malformed paths.
    if len(points) < 3 or any(dist(a, b) < .05 for a, b in edges(points)):
        return
    signs = {cross(a, b, c) > 0 for a, b in edges(points) for c in points
             if abs(cross(a, b, c)) > .01}
    if len(signs) == 1:
        return points


def relation(first, second):
    """Separating axis test for convex outlines. Contact does not resolve tenure."""
    gap = -float("inf")
    for poly in (first, second):
        for a, b in edges(poly):
            u = [cross(a, b, p) / dist(a, b) for p in first]
            v = [cross(a, b, p) / dist(a, b) for p in second]
            gap = max(gap, min(u) - max(v), min(v) - max(u))
    if gap > .05:
        return "outside"
    return "contact_or_rounding" if gap >= -.05 else "overlap_or_inside"


def hatch_count(v, rect, lines):
    """Parallel, regularly spaced strokes clipped predominantly to the outline."""
    parts = [(a, b, t) for a, b, mid, t in lines if mid in rect and
             all(inside(v, a * (1 - u) + b * u) for u in (.08, .5, .92))]
    if len(parts) < 6:
        return 0
    degree = Counter(round(degrees(t)) % 180 for _, _, t in parts).most_common(1)[0][0]
    theta = radians(degree)

    def project(point):
        return point.y * cos(theta) - point.x * sin(theta)

    aligned = [(a, b) for a, b, t in parts if abs(sin(t - theta)) <= .065]
    offsets = sorted({round(project((a + b) * .5), 1) for a, b in aligned})
    steps = [b - a for a, b in zip(offsets, offsets[1:]) if b - a > .5]
    if len(steps) < 5:
        return 0
    pitch = median(steps)
    if sum(abs(d - pitch) < .28 * pitch for d in steps) < .65 * len(steps):
        return 0
    extent = [project(p) for p in v]
    if offsets[-1] - offsets[0] < .55 * (max(extent) - min(extent)):
        return 0
    ends = [p for line in aligned for p in line]
    clipped = sum(min(abs(cross(a, b, p)) / dist(a, b) for a, b in edges(v)) < .5 for p in ends)
    return len(aligned) if clipped >= .6 * len(ends) else 0


def drawing_index(paths):
    shapes, lines, circles = [], [], []
    for path in paths:
        items, box = path["items"], path["rect"]
        if not items or path["type"] != "s":
            continue
        if len(items) == 1 and items[0][0] == "l":
            _, a, b = items[0]
            if dist(a, b) > 2:
                lines.append((a, b, (a + b) * .5, atan2(b.y - a.y, b.x - a.x) % pi))
        if (len(items) == 4 and all(a[0] == "c" for a in items)
                and 1 < box.width < 40 and abs(box.width - box.height) < .12 * box.width):
            circles.append(box)
        if min(box.width, box.height) < 6:
            continue
        v = polygon(path)
        if not v:
            continue
        area = abs(sum(a.x * b.y - b.x * a.y for a, b in edges(v))) / 2
        if area > 40:
            shapes.append(dict(points=v, box=box, width=round(path["width"], 4), area=area))
    if len(shapes) * (len(lines) + len(shapes)) > 4_000_000:
        raise ValueError("Too many shape comparisons for this screen")
    for shape in shapes:
        shape["hatch_strokes"] = hatch_count(shape["points"], shape["box"], lines)
    return shapes, lines, circles


def dimensions_match(v, sides):
    if len(v) != 4 or not all(isfinite(s) and s > 0 for s in sides):
        return False
    lengths = [dist(a, b) for a, b in edges(v)]
    if any(abs(u / w - 1) > .03 for u, w in zip(lengths[:2], lengths[2:])):
        return False
    a, b, c = v[:3]
    if abs(cross(a, b, c)) < .995 * lengths[0] * lengths[1]:
        return False
    return abs(max(lengths) / min(lengths) * min(sides) / max(sides) - 1) <= .04


def graphic(shape):
    return dict(vertices_pt=[list(p) for p in shape["points"]],
                width_pt=shape["width"], hatch_strokes=shape["hatch_strokes"])


def neighbours(shape, shapes):
    centre = (shape["box"].tl + shape["box"].br) * .5
    return [s for s in shapes if s["width"] >= 1.5 * shape["width"]
            and s["area"] > shape["area"] and
            dist(centre, (s["box"].tl + s["box"].br) * .5) < 1.3 * sqrt(s["area"])]


def repeated_views(features):
    """Report hypotheses only. Never drop features or sum areas across views."""
    def normalise(feature):
        frame = Rect(feature["heavy_box_pt"])
        return [[((x - frame.x0) / frame.width, (y - frame.y0) / frame.width)
                 for x, y in feature[key]["vertices_pt"]] for key in ("heavy", "outline")]

    def aligned(a, b):
        return (len(a) == len(b) and all(min(dist(p, q) for q in v) <= .01
                                         for u, v in ((a, b), (b, a)) for p in u))

    pairs = []
    for (i, left), (j, right) in combinations(enumerate(features), 2):
        if any(left[k] != right[k] for k in ("kind", "dimensions", "relationship")):
            continue
        ratio = Rect(left["heavy_box_pt"]).width / Rect(right["heavy_box_pt"]).width
        if max(ratio, 1 / ratio) < 1.2:
            continue
        if all(aligned(a, b) for a, b in zip(normalise(left), normalise(right))):
            pairs.append(dict(indices=[i, j], scale_ratio=round(max(ratio, 1 / ratio), 4)))
    return pairs
