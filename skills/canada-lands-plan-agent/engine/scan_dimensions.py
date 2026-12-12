"""Link printed pipeline callouts to opposed dimension arrows on a straight strip."""
from itertools import combinations
from math import hypot
import re
from statistics import median


def plan_reference(text):
    """Recognize one complete numeric plan row. Preserve leading zeros and grouping."""
    # These are supported display forms, not a registry numbering standard.
    row = " ".join(text.upper().split())
    match = re.fullmatch(r"(?:PLAN )?([0-9]{5,10} CLSR|(?:[0-9]{5,7}|[0-9]{3} [0-9]{4}) LTO)", row)
    return match[1] if match else None


def callouts(labels, scale):
    """Join only vertically adjacent rows, keeping empty references as competitors."""
    def box(label):
        return [v*scale for v in label["box_pt"]]

    rows = [l for l in labels if l["kind"] in ("record_text", "blank_reference", "ambiguous_reference")]
    if len(rows) > 800 or sum(l["kind"] == "pipeline_label" for l in labels) > 60:
        raise ValueError("Too many callouts")
    result = []
    for label in labels:
        if label["kind"] != "pipeline_label" or not re.fullmatch(
                r"\d+\.\d+ P/L\s*R/W", label["text"], re.I):
            continue
        x, y, r, b = box(label)
        size = (r-x)/10
        if not 2 < size < 100:
            continue
        matches = []
        for row in rows:
            l, t, u, v = box(row)
            if (.6*size < t-y < 2.2*size and min(r, u)-max(l, x) > 5*size
                    and min(abs(l-x), abs(u-r)) < 2*size):
                matches.append(row)
        record = None
        if len(matches) == 1:
            row = matches[0]
            l, t, u, v = box(row)
            x, r, b = min(x, l), max(r, u), max(b, v)
            if (row["kind"] == "record_text" and (row["ocr_min"] or 0) >= 70
                    and (label["ocr_min"] or 0) >= 70):
                record = plan_reference(row["text"])
        result.append(dict(text=label["text"], record=record, box=(x, y, r, b), size=size))
    return result


def _endpoint(pix, size, tip, tangent, outward, gap):
    """Require a tapered head and a shaft, then follow the shaft back to the caption."""
    def dark(d, u=0):
        x = round(tip[0]+d*outward[0]+u*tangent[0])
        y = round(tip[1]+d*outward[1]+u*tangent[1])
        return 0 <= x < size[0] and 0 <= y < size[1] and pix[x, y]

    if not all(dark(gap*t) for t in (.21, .38, .55, .68)):
        return

    def thickness(t):
        radius = round(gap*.23)
        return sum(dark(gap*t, u) for u in range(-radius, radius+1))

    narrow = median(thickness(t) for t in (.16, .22, .28))
    wide = median(thickness(t) for t in (.55, .61, .67, .73))
    shaft = median(thickness(t) for t in (.87, 1.07, 1.20))
    if not (wide >= narrow + max(1.5, gap*.055) and wide > shaft*1.25 and
            .13*gap <= wide < .43*gap and shaft >= 1):
        return
    last = 0
    for d in range(1, round(5*gap)):
        if dark(d) or dark(d, -1) or dark(d, 1):
            last = d
        elif d-last > max(2, .08*gap):
            break
    if 1.16*gap < last < 4.9*gap:
        return tuple(t+last*v for t, v in zip(tip, outward))


def _arrows(binary, top, bottom, swapped, start, stop):
    m = top.slope
    tx, ty = 1/top.norm, m/top.norm
    tangent = (ty, tx) if swapped else (tx, ty)
    normal = (tx, -ty) if swapped else (-ty, tx)
    pix = binary.load()
    for x in range(start, stop):
        gap = (bottom.y(x)-top.y(x))/(tx+bottom.slope*ty)
        tip = top.point(x, swapped)
        other = (tip[0]+gap*normal[0], tip[1]+gap*normal[1])
        if not (0 <= other[0] < binary.width and 0 <= other[1] < binary.height):
            continue
        if not bottom.start <= (other[1] if swapped else other[0]) <= bottom.stop:
            continue
        a = _endpoint(pix, binary.size, tip, tangent, (-normal[0], -normal[1]), gap)
        if not a:
            continue
        b = _endpoint(pix, binary.size, other, tangent, normal, gap)
        if not b:
            continue
        if any(pix[round(tip[0]+gap*normal[0]*f), round(tip[1]+gap*normal[1]*f)]
               for f in (.25, .5, .75)):
            continue
        yield x, (tip, other), (a, b), gap


def _near(tail, cue):
    l, t, r, b = cue["box"]
    x, y = tail
    return hypot(max(l-x, x-r, 0), max(t-y, y-b, 0)) <= .85*cue["size"]


def dimensions(binary, strokes, swapped, cues):
    """No reading-order inference. A pair of arrowheads must reach the sides."""
    if not cues:
        return []
    results = []
    budget = 0
    for i, j in combinations(range(len(strokes)), 2):
        a, b = strokes[i], strokes[j]
        lo, hi = max(a.start, b.start), min(a.stop, b.stop)
        if hi-lo < 60 or abs(a.slope-b.slope) > .018:
            continue
        centre = (lo+hi)/2
        if a.y(centre) > b.y(centre):
            i, j, a, b = j, i, b, a
        gap = (b.y(centre)-a.y(centre))/a.norm
        if not max(14, 5*max(a.width, b.width)) < gap <= min(110, (hi-lo)/3):
            continue
        intervals = set()
        for cue in cues:
            l, t, r, z = cue["box"]
            if swapped:
                l, t, r, z = t, l, z, r
            start = max(lo, int(l-6*gap))
            stop = min(hi, int(r+6*gap))
            if (start < stop and t < max(b.y(start), b.y(stop))+6*gap
                    and z > min(a.y(start), a.y(stop))-6*gap):
                intervals.add((start, stop))
        found = {}
        for start, stop in sorted(intervals):
            budget += stop-start
            if budget > 200000:
                raise ValueError("Dense dimension field")
            for x, tips, tails, g in _arrows(binary, a, b, swapped, start, stop):
                found[x] = tips, tails, g
        groups = []
        for x in sorted(found):
            if not groups or x-groups[-1][-1] > gap*.18:
                groups.append([])
            groups[-1].append(x)
        for group in groups:
            tips, tails, g = found[group[len(group)//2]]
            ids = {k for k, cue in enumerate(cues) if any(_near(tail, cue) for tail in tails)}
            if ids:
                results.append(dict(lines=(i, j), tips=tips, tails=tails, gap=g, cues=ids,
                                    swapped=swapped))
    return results
