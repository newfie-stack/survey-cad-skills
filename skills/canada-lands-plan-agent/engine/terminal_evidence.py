"""Rank visual support for a drawn end. All results require confirmation."""
from math import dist
import re
from statistics import median

POST = re.compile(r"\b(?:Fd|Pl)\.?\s*(?:I|IP|CLS|CS)\b", re.I)
COURSE = re.compile(r"""(?<![\d.])(?:[0-2]?\d?\d|3[0-5]\d)°\s*[0-5]?\d['′’]\s*[0-5]?\d["″”]"""
                    r"""\s+\d+\.\d{1,3}\b""")


def _sample(binary, p, tangent, along, across=0):
    u, v = tangent
    x = round(p[0]+along*u-across*v)
    y = round(p[1]+along*v+across*u)
    return (0 <= x < binary.width and 0 <= y < binary.height and
            binary.getpixel((x, y)) != 0)


def _thickness(binary, p, tangent, along, radius):
    if not _sample(binary, p, tangent, along):
        return 0
    width = 1
    for sign in (-1, 1):
        for k in range(1, radius+1):
            if not _sample(binary, p, tangent, along, k*sign):
                break
            width += 1
    return width


def _flank(binary, p, direction, baseline, notes, scale, span):
    """Limited to solid post marks and single-line course annotations on an extension."""
    u, v = direction
    posts, courses = [], []
    for box, text, confidence in notes:
        if confidence is None or confidence < 70:
            continue
        x, y = (box[0]+box[2])*.5*scale-p[0], (box[1]+box[3])*.5*scale-p[1]
        t, h = x*u+y*v, abs(x*v-y*u)
        if t <= 0 or t > span*12:
            continue
        if POST.search(text) and h < 16*baseline:
            posts.append((t, text))
        if COURSE.search(text) and h < 10*baseline:
            courses.append((t, text))
    if not posts or not courses:
        return
    # Require visible linework continuously out to a distinct thick, compact mark.
    hits = []
    for k in range(1, round(12*span)):
        if not any(_sample(binary, p, direction, k, d) for d in (-1, 0, 1)):
            break
        if k < 5*baseline:
            continue
        if _thickness(binary, p, direction, k, round(4*baseline)) >= 2.5*baseline:
            hits.append(k)
        elif hits:
            break
    if not (2*baseline <= len(hits) <= 7*baseline):
        return
    t = median(hits)
    across = _thickness(binary, p, direction, t, round(5*baseline))
    if not across or not .65 <= len(hits)/across <= 1.4:
        return
    marks = [text for d, text in posts if abs(d-t) < 12*baseline]
    labels = [text for d, text in courses if 0 < d < t]
    if len(marks) == len(labels) == 1:
        return dict(post=marks[0], course=labels[0],
                    mark_pt=[round((a+t*b)/scale, 2) for a, b in zip(p, direction)])


def end_evidence(binary, p, q, baseline, notes, scale):
    """Compare weight first, then seek independent observations on both extensions."""
    span = dist(p, q)
    if not span or not baseline or not scale:
        raise ValueError("Degenerate end or scale")
    tangent = tuple((b-a)/span for a, b in zip(p, q))
    widths = [_thickness(binary, p, tangent, i*span/20, round(4*baseline))
              for i in range(4, 17)]
    ratio = median(widths)/baseline
    out = dict(status="REVIEW_REQUIRED", relative_width=round(ratio, 2))
    if sum(w >= 1.6*baseline for w in widths) >= .8*len(widths):
        return dict(out, cue="heavy_line")
    flanks = [_flank(binary, pt, d, baseline, notes, scale, span)
              for pt, d in ((p, tuple(-v for v in tangent)), (q, tangent))]
    return dict(out, cue="two_post_course_candidates" if all(flanks) else "insufficient",
                flanks=flanks)
