"""Find three-arm joins and separately drawn heavy ends on textless survey sheets."""
from dataclasses import dataclass
from itertools import combinations
from math import dist, sqrt
from statistics import median
import subprocess

from PIL import Image
import pymupdf as pdf

from .scan_strokes import strokes
from .terminal_evidence import _thickness


def _shift(p, v, t):
    return p[0]+t*v[0], p[1]+t*v[1]


def _dot(p, q):
    return p[0]*q[0]+p[1]*q[1]


def _vector(p, q):
    length = dist(p, q)
    return (q[0]-p[0])/length, (q[1]-p[1])/length


def _normal(v):
    return -v[1], v[0]


@dataclass(frozen=True)
class Edge:
    p: tuple
    q: tuple
    weight: float

    @property
    def unit(self):
        return _vector(self.p, self.q)

    def reverse(self):
        return Edge(self.q, self.p, self.weight)


@dataclass(frozen=True)
class Arm:
    left: Edge
    right: Edge
    gap: float

    @property
    def weight(self):
        return (self.left.weight+self.right.weight)/2

    @property
    def tip(self):
        return tuple((a+b)/2 for a, b in zip(self.left.p, self.right.p))

    def reverse(self):
        return Arm(self.right.reverse(), self.left.reverse(), self.gap)


def _edges(mask):
    found = []
    for swap in (False, True):
        for line in strokes(mask, swap, step=19):
            edge = Edge(line.point(line.start, swap), line.point(line.stop, swap), line.width)
            if not any(dist(old.p, edge.p) < 4 and dist(old.q, edge.q) < 4 or
                       dist(old.p, edge.q) < 4 and dist(old.q, edge.p) < 4 for old in found):
                found.append(edge)
    return found


def _arms(edges):
    """Pair locally parallel strokes of comparable weight with enough common length."""
    for a, b in combinations(edges, 2):
        u = a.unit
        alignment = _dot(u, b.unit)
        if abs(alignment) < .99994 or not .50 <= a.weight/b.weight <= 2:
            continue
        if alignment < 0:
            b = b.reverse()
        along = _dot(b.p, u)-_dot(a.p, u)
        overlap = min(dist(a.p, a.q), along+dist(b.p, b.q))-max(0, along)
        d = _dot(b.p, _normal(u))-_dot(a.p, _normal(u))
        gap = abs(d)
        if max(12, 3.4*max(a.weight, b.weight)) <= gap <= min(140, overlap/2):
            arm = Arm(a, b, gap) if d > 0 else Arm(b, a, gap)
            yield arm
            yield arm.reverse()


def _cross(a, b):
    v = _normal(b.unit)
    return _shift(a.p, a.unit, (_dot(b.p, v)-_dot(a.p, v))/_dot(a.unit, v))


def _joins(arms):
    """Look for six edges meeting in a three-corner cycle. Flag internal continuations."""
    # Orient each arm away from the node. A clockwise neighbour meets its right side.
    after = [[] for _ in arms]
    for i, a in enumerate(arms):
        for j, b in enumerate(arms):
            if not .82 <= a.gap/b.gap <= 1/.82:
                continue
            if abs(a.weight-b.weight) > max(2, .65*min(a.weight, b.weight)):
                continue
            if dist(a.right.p, b.left.p) > 1.65*min(a.gap, b.gap):
                continue
            if _dot(_normal(a.right.unit), b.left.unit) < .30:
                continue
            corner = _cross(a.right, b.left)
            # One side can continue across the central triangle to a different vertex.
            # At least one tip must actually be present at every intersection.
            if min(dist(corner, p) for p in (a.right.p, b.left.p)) <= .30*min(a.gap, b.gap):
                after[i].append((j, corner))
    for i, neighbours in enumerate(after):
        for j, p in neighbours:
            if j <= i:
                continue
            for k, q in after[j]:
                if k <= i:
                    continue
                for last, r in after[k]:
                    if last != i:
                        continue
                    group = arms[i], arms[j], arms[k]
                    points = p, q, r
                    gap = median(a.gap for a in group)
                    if not all(.8*gap <= dist(a, b) <= 2.3*gap for a, b in combinations(points, 2)):
                        continue
                    edges = [(edge, n) for m, arm in enumerate(group)
                             for edge, n in ((arm.left, m-1), (arm.right, m))]
                    # An open symbol can interrupt a side and one edge can run
                    # through a junction. Never silently extend or trim either one.
                    exceptions = [edge.p for edge, n in edges if dist(edge.p, points[n]) > .35*gap]
                    if len(exceptions) <= 2 and all(
                            dist(e.p, points[n]) <= 1.45*gap for e, n in edges):
                        yield group, points, exceptions


def _heavy(mask, p, u, t, weight):
    return _thickness(mask, p, u, t, round(weight)) >= weight*.72


def _side(mask, edge, tip, gap):
    """Allow a small interruption at a mark. Reject a continuing heavy stroke."""
    u, w = edge.unit, edge.weight
    reach = _dot(edge.p, u)-_dot(tip, u)
    if not -.22*gap <= reach <= 4*gap:
        return False
    x, y = _shift(tip, u, -gap)
    if not 0 <= x < mask.width or not 0 <= y < mask.height:
        return False
    if sum(_heavy(mask, tip, u, -gap*t/20, w) for t in range(7, 18)) > 3:
        return False
    length = round(max(reach, gap)+.5*gap)
    hits = [_heavy(mask, tip, u, t, w) for t in range(round(.25*gap), length)]
    return sum(hits) >= .85*len(hits)


def _cap(mask, arm, anchor, other, point, baseline):
    """Propose one closing segment from the ink. Never infer a perpendicular cap."""
    gap = arm.gap
    p = _shift(anchor.p, anchor.unit, _dot(point, anchor.unit)-_dot(anchor.p, anchor.unit))
    if dist(point, p) > anchor.weight or not _side(mask, anchor, p, gap):
        return
    centre = _shift(other.p, other.unit, _dot(p, other.unit)-_dot(other.p, other.unit))
    hits = []
    for k in range(-round(.85*gap), round(.85*gap)+1):
        q = _shift(centre, other.unit, k)
        u = _vector(p, q)
        span = dist(p, q)
        widths = [_thickness(mask, p, u, t*span/20, round(arm.weight)) for t in range(4, 17)]
        if (sum(w >= max(arm.weight*.59, baseline*1.6) for w in widths) >= 11 and
                _side(mask, other, q, gap)):
            hits.append(k)
    if hits and hits[-1]-hits[0] <= 2*arm.weight and len(hits) == hits[-1]-hits[0]+1:
        return p, _shift(centre, other.unit, median(hits))


def _ends(mask, arms, group, points):
    weight = median(a.weight for a in group)
    gap = median(a.gap for a in group)
    for arm in arms:
        if not (.82 <= arm.gap/gap <= 1/.82 and min(arm.left.weight, arm.right.weight) >= 1.6*weight):
            continue
        for i, point in enumerate(points):
            if dist(arm.tip, point) > 3*gap:
                continue
            for a, b in ((arm.left, arm.right), (arm.right, arm.left)):
                if dist(point, a.p) <= .35*gap:
                    ends = _cap(mask, arm, a, b, point, weight)
                    if ends:
                        yield i, ends, arm


def inspect_network(page):
    """Work on an unmarked scan, including pages with no horizontal OCR match."""
    if page.rotation:
        raise ValueError("Unsupported page rotation")
    w, h = page.rect.width, page.rect.height
    scale = min(2.2, 14000/max(w, h), sqrt(55_000_000/(w*h)))
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY)
    gray = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    del pix
    return network(gray, scale)


def network(gray, scale):
    from .scan_annotations import arm_text, end_text
    if gray.mode != "L" or scale <= 0 or max(gray.size) > 14001 or gray.width*gray.height > 56_000_000:
        raise ValueError("Unsupported network image")
    mask = gray.point([int(i < 155) for i in range(256)])
    arms = []
    for arm in _arms(_edges(mask)):
        if len(arms) >= 500:
            raise ValueError("Dense network requires manual review")
        arms.append(arm)

    def point(p):
        return [round(v/scale, 2) for v in p]

    def sides(a):
        return [[point(e.p), point(e.q)] for e in (a.left, a.right)]

    out = dict(status="REVIEW_REQUIRED", views=[], scope="Drawing cues only. Repeated views "
               "may depict the same site. Check gaps, bearing basis, labels and legal limits.")
    def annotate(reader, *args):
        if out.get("ocr_incomplete"):
            return
        try:
            return reader(*args)
        except (OSError, subprocess.SubprocessError):
            out["ocr_incomplete"] = True

    for group, corners, exceptions in _joins(arms):
        if len(out["views"]) >= 8:
            raise ValueError("Too many possible junctions")
        view = dict(corners_pt=list(map(point, corners)), off_corner_tips_pt=list(map(point, exceptions)),
                    arms=[], heavy_ends=[])
        if min(a.gap for a in group) >= 30:
            for a in group:
                view["arms"].append(dict(sides_pt=sides(a), **(annotate(arm_text, gray, a, scale) or {})))
        else:
            view["arms"] = [dict(sides_pt=sides(a)) for a in group]
        candidates = []
        for candidate in _ends(mask, arms, group, corners):
            candidates.append(candidate)
            if len(candidates) == 2:
                break
        if len(candidates) == 1:
            i, (p, q), a = candidates[0]
            view["heavy_ends"].append(dict(near_corner=i, sides_pt=sides(a),
                                           segment_pt=[point(p), point(q)],
                                           decimal_candidate=annotate(end_text, gray, p, q, a.weight, scale)))
        elif candidates:
            view["ambiguous_ends"] = True
        out["views"].append(view)
    return out


def compare_arrows(review, scan):
    """Index existing arrow evidence only when both sides match uniquely in both directions."""
    def same_line(a, b, tolerance):
        return any(max(dist(x, y) for x, y in zip(a, pair)) < tolerance
                   for pair in (b, b[::-1]))

    def same_pair(a, b, tolerance):
        return any(all(same_line(x, y, tolerance) for x, y in zip(a, pair))
                   for pair in (b, b[::-1]))

    if not scan:
        return
    for view in review["views"]:
        points = view["corners_pt"]
        tolerance = min(dist(a, b) for a, b in combinations(points, 2))*.25
        matches = [[i for i, link in enumerate(scan["links"])
                    if same_pair(arm["sides_pt"], link["sides_pt"], tolerance)]
                   for arm in view["arms"]]
        for arm, choices in zip(view["arms"], matches):
            if len(choices) == 1 and sum(choices[0] in row for row in matches) == 1:
                arm["arrow_link"] = choices[0]
        nearby = [(i, j) for i, p in enumerate(points) for j, node in enumerate(scan["junctions"])
                  if dist(p, node["corners_pt"][1]) < tolerance]
        if len(nearby) == 1:
            corner, node = nearby[0]
            view["nearby_arrow_junction"] = dict(corner=corner, junction=node)
