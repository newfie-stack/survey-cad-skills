"""Inspect one selected scan window for two adjoining strips ending at a common corner.

The user selects a window with a clean approach from the left. Pixel topology
only. Printed measurements, record membership and legal limits are independent.
"""
from itertools import combinations, groupby
from math import hypot
from statistics import linear_regression, median


def _strokes(image, x):
    """Centres and thicknesses of vertical dark runs."""
    runs = []
    for dark, group in groupby(range(image.height), key=lambda y: image.getpixel((x, y)) < 150):
        if dark:
            pixels = list(group)
            runs.append(((pixels[0] + pixels[-1]) / 2, len(pixels)))
    return runs


def _approach(image):
    """Fit three distinct, parallel, equally spaced strokes to the leading quarter."""
    sample = list(range(0, image.width // 4 + 1, max(1, image.width // 100)))
    runs = [_strokes(image, x) for x in sample]
    if max(map(len, runs)) > 24:
        return
    lines = []
    for initial, width in runs[0]:
        if width > 12:
            continue
        choices = []
        for final, _ in runs[-1]:
            slope = (final - initial) / sample[-1]
            if abs(slope) > .8:
                continue
            samples = []
            for x, column in zip(sample, runs):
                hits = [(y, w) for y, w in column
                        if abs(y - initial - slope*x) <= max(2, width) and w <= width*2+1]
                if len(hits) == 1:
                    samples.append((x, *hits[0]))
            if len(samples) < .85 * len(sample):
                continue
            m, b = linear_regression([t[0] for t in samples], [t[1] for t in samples])
            if max(abs(y - m*x - b) for x, y, w in samples) <= max(1.4, width*.45):
                choices.append((m, b, median(t[2] for t in samples)))
        if len(choices) == 1:
            lines.append(choices[0])
    for triple in combinations(lines, 3):
        slopes, intercepts, widths = zip(*triple)
        gap = (intercepts[2] - intercepts[0]) / 2
        if (gap >= max(14, 7 * max(widths)) and max(widths) <= 2 * min(widths)
                and abs(intercepts[1]-intercepts[0]-gap) < .08*gap
                and (max(slopes)-min(slopes)) * image.width < .16*gap):
            yield triple, gap, median(widths)


def _end(image, line, gap, width):
    """Only consider a stop after unbroken support and clear space beyond it."""
    m, b, _ = line
    last = 0
    empty = 0
    resumed = 0
    for x in range(image.width):
        y = round(m*x+b)
        if y < 1 or y >= image.height-1:
            break
        ink = min(image.getpixel((x, y+d)) for d in (-1, 0, 1)) < 150
        if empty >= .65*gap:
            # A line resuming on the same bearing beyond a gap can look capped.
            resumed = resumed + 1 if ink else 0
            if resumed >= .5*gap:
                return
            continue
        if ink:
            if empty > max(1, width*.5):
                return
            last, empty = x, 0
        else:
            empty += 1
    if empty >= .65*gap and last > image.width*.32:
        return last


def _faces(image, first, second, gap, width):
    """Search close to the last ink for a drawn straight end between two sides."""
    def positions(x):
        return range(max(0, int(x - 2.5 * width)), x + 2)

    (m, b, _), left = first
    (n, c, _), right = second
    steps = round(2*gap)
    fits = []
    for start in positions(left):
        for stop in positions(right):
            x, y = start, m*start+b
            dx, dy = stop-x, n*stop+c-y
            length = hypot(dx, dy)
            if not .65*gap < length < 1.65*gap:
                continue
            samples = [(round(x+i*dx/steps), round(y+i*dy/steps)) for i in range(steps+1)]
            if not all(0 <= a < image.width and 0 <= h < image.height for a, h in samples):
                continue
            values = [image.getpixel(p) for p in samples]
            if max(values) < 180:
                fits.append((sum(values), start, stop))
    return fits


def inspect_strip_ends(image):
    """Return candidate vertices in input pixels, ordered by the incoming left edge.

    Do not use annotated images. Supply a grayscale or RGB crop of the unmarked
    original. Reject competing triples, missing strokes and open-ended exits.
    """
    if image.mode not in ('L', 'RGB') or not all(80 <= v <= 1600 for v in image.size):
        raise ValueError("Expected a grayscale or RGB window of 80 to 1600 pixels per side")
    result = dict(status="REVIEW_REQUIRED", basis="scan_pixels_only", candidate=None)
    gray = image.convert("L")
    triples = list(_approach(gray))
    if len(triples) != 1:
        return dict(result, reason="No unique three-line approach")
    lines, gap, width = triples[0]
    ends = [_end(gray, line, gap, width) for line in lines]
    if None in ends:
        return dict(result, reason="Unresolved stop or continuation beyond a crossing")
    rails = list(zip(lines, ends))
    upper = _faces(gray, rails[0], rails[1], gap, width)
    lower = _faces(gray, rails[1], rails[2], gap, width)
    # A shared endpoint must be supported by BOTH faces at the same location.
    if not upper or not lower:
        return dict(result, reason="Missing end stroke")
    if any(max(col)-min(col) > 2*width for fits in (upper, lower)
           for col in list(zip(*fits))[1:]):
        return dict(result, reason="Ambiguous end strokes")
    matches = [(a+b, (u, v, w)) for a, u, v in upper for b, s, w in lower if v == s]
    if not matches:
        return dict(result, reason="No common corner supported by both faces")
    _, xs = min(matches)
    points = [[x, round(m*x+b, 2)] for x, (m, b, _) in zip(xs, lines)]
    result["candidate"] = dict(approach_y_px=[round(b, 2) for m, b, _ in lines],
                               corners_px=points, end_edges=[[0, 1], [1, 2]])
    return result
