"""Full-sheet scan search for adjoining pipeline strips. Never establishes a right or course."""
from collections import Counter
from itertools import permutations
from math import dist
from statistics import median

from PIL import Image
import pymupdf as pdf

from .scan_dimensions import callouts, dimensions
from .scan_strokes import strokes
from .strip_ends import _faces
from .terminal_evidence import end_evidence


def _corners(gray, lines):
    """Fit both closing strokes jointly. A missing side or a continuation must defer."""
    xs = [s.stop for s in lines]
    gap = (lines[-1].y(xs[1])-lines[0].y(xs[1]))/2
    width = round(median(s.width*s.norm for s in lines))
    if (not 14 <= gap <= 148 or not 1 <= width <= 14 or
            max(xs)-min(xs) > 2.5*gap or
            abs(lines[1].y(xs[1])-lines[0].y(xs[1])-gap) > .12*gap):
        return
    for s in lines:
        # A clipped view cannot show a stop. Reject a long collinear resumption.
        if s.stop+gap >= gray.width or not 0 <= s.y(s.stop+gap) < gray.height-1:
            return
        run = 0
        # Limit this test to the local neighbourhood. The same infinite
        # extension can meet unrelated text elsewhere on a full sheet.
        for x in range(s.stop+2, min(gray.width, s.stop+round(6*gap))):
            y = round(s.y(x))
            if not 1 <= y < gray.height-1:
                break
            ink = min(gray.getpixel((x, y+d)) for d in (-1, 0, 1)) < 150
            run = run+1 if ink else 0
            if run > .5*gap:
                return
    sides = [((s.slope, s.intercept, s.width), s.stop) for s in lines]
    upper, lower = [_faces(gray, a, b, gap, width) for a, b in zip(sides, sides[1:])]
    if not upper or not lower:
        return
    # Heavy ink supports more than one pixel at a corner. Accept a single
    # compact band only, and favour its centre when the ink scores tie.
    for fits in (upper, lower):
        for col in list(zip(*fits))[1:]:
            if max(col)-min(col) > 3*width or max(col)-min(col)+1 != len(set(col)):
                return
    centres = [median(col) for col in list(zip(*upper))[1:]+list(zip(*lower))[1:]]
    matches = ((a+b, abs(u-centres[0])+abs(v-centres[1])+abs(v-centres[2])+abs(w-centres[3]),
                (u, v, w)) for a, u, v in upper for b, s, w in lower if v == s)
    choice = min(matches, default=None)
    if choice:
        return [(x, s.y(x)) for x, s in zip(choice[2], lines)]


def _point(pt, scale):
    return [round(v/scale, 2) for v in pt]


def _links(dims, cues, axes, scale):
    owners = Counter(k for dim in dims for k in dim["cues"])
    links = []
    for dim in dims:
        swap = dim["swapped"]
        sides = [axes[swap][i] for i in dim["lines"]]
        cue, record = None, None
        if len(dim["cues"]) == 1:
            key, = dim["cues"]
            if owners[key] == 1:
                cue = cues[key]
                record = cue["record"]
        links.append(dict(record=record, width_label=cue["text"] if cue else None,
                          caption_pt=_point(cue["box"], scale) if cue else None,
                          tips_pt=[_point(p, scale) for p in dim["tips"]],
                          tails_pt=[_point(p, scale) for p in dim["tails"]],
                          sides_pt=[[_point(s.point(x, swap), scale) for x in (s.start, s.stop)]
                                    for s in sides]))
    # Never break a tie by order of extraction or proximity of a number.
    for i, d in enumerate(dims):
        if any(links[i]["record"] != links[j]["record"] for j, other in enumerate(dims)
               if d["swapped"] == other["swapped"] and d["lines"] == other["lines"]):
            links[i]["record"] = None
    return links


def _at_corner(binary, corner, sides, scale, gap, baseline, notes):
    """Verify which measured side, if any, has continuous ink to the common vertex."""
    hits = []
    for side_index, pair in enumerate(sides):
        start, stop = sorted(([x*scale, y*scale] for x, y in pair),
                             key=lambda p: -dist(p, corner))
        length = dist(start, stop)
        dx, dy = ((b-a)/length for a, b in zip(start, stop))
        u, v = corner[0]-stop[0], corner[1]-stop[1]
        residual = abs(dy*u-dx*v)
        if residual > .65*baseline or dist(stop, corner) > .45*gap:
            continue
        # No bridging a break. The crossing of two unrelated lines is not a join.
        run = min(round(2*gap), round(.8*length))
        path = [(corner[0]-dx*t, corner[1]-dy*t) for t in range(run+1)]
        if not all(0 <= round(x) < binary.width and 0 <= round(y) < binary.height
                   and binary.getpixel((round(x), round(y))) for x, y in path):
            continue
        hits.append(dict(side=side_index, lateral_error_px=round(residual, 2),
                         evidence=end_evidence(binary, path[-1], corner, baseline, notes, scale)))
    if len(hits) == 1:
        return hits[0]


def search(gray, labels, notes, scale):
    """Search both axes, using only printed captions and the unmarked sheet."""
    if gray.mode != "L" or max(gray.size) > 6200 or not 0 < scale <= 10:
        raise ValueError("Unsupported scan")
    cues = callouts(labels, scale)
    out = dict(status="REVIEW_REQUIRED", links=[], junctions=[],
               scope="Pixel associations only. Verify end evidence and registered limits.")
    if not cues:
        return out
    binary = gray.point([int(i < 150) for i in range(256)])
    axes = [strokes(binary, trans) for trans in (False, True)]
    dims = [dim for swap in (False, True) for dim in dimensions(binary, axes[swap], swap, cues)]
    if len(dims) > 80:
        raise ValueError("Too many possible arrows")
    links = out["links"] = _links(dims, cues, axes, scale)
    seen = set()
    rotated = None
    for i, j in permutations(range(len(dims)), 2):
        a, b = dims[i], dims[j]
        swap = a["swapped"]
        if swap != b["swapped"] or a["lines"][1] != b["lines"][0]:
            continue
        idx = (*a["lines"], b["lines"][1])
        if (swap, idx) in seen:
            continue
        if len(seen) >= 40:
            raise ValueError("Too many possible end groups")
        seen.add((swap, idx))
        lines = [axes[swap][k] for k in idx]
        if swap and rotated is None:
            rotated = gray.transpose(Image.Transpose.TRANSPOSE)
        pts = _corners(rotated if swap else gray, lines)
        if not pts:
            continue
        if swap:
            pts = [(y, x) for x, y in pts]
        baseline = median(line.width for line in lines)
        ends = [end_evidence(binary, u, v, baseline, notes, scale) for u, v in zip(pts, pts[1:])]
        caps = [_point(p, scale) for p in pts]
        # Neighbour references remain separate. Mere proximity never joins boundaries.
        vicinity = [k for k, link in enumerate(links) if k not in (i, j)
                    and all(min(dist(p, q) for p in side for q in caps) < 2*a["gap"]/scale
                            for side in link["sides_pt"])]
        incident = []
        for k in [i, j, *vicinity]:
            hit = _at_corner(binary, pts[1], links[k]["sides_pt"], scale, dims[k]["gap"],
                             baseline, notes)
            if hit:
                incident.append(dict(link=k, **hit))
        out["junctions"].append(dict(corners_pt=caps, end_links=[i, j], evidence=ends,
                                     nearby_links=vicinity, sides_at_corner=incident))
    return out


def inspect_scan(page, labels, notes):
    if not any(l["kind"] == "pipeline_label" for l in labels):
        return dict(status="REVIEW_REQUIRED", links=[], junctions=[], reason="No pipeline caption")
    scale = min(4, 6000/max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY)
    gray = Image.frombytes('L', (pix.width, pix.height), pix.samples)
    return search(gray, labels, notes, scale)
