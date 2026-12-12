"""Find straight ink strokes from either scan axis. Coordinates in rendered pixels."""
from bisect import bisect_left
from dataclasses import dataclass
from math import hypot
import re
from statistics import linear_regression, median

_INK = re.compile(b"\x01+")


@dataclass(frozen=True)
class Stroke:
    start: int
    stop: int
    slope: float
    intercept: float
    width: float

    def y(self, x):
        return self.slope*x + self.intercept

    def point(self, x, transpose):
        return (self.y(x), x) if transpose else (x, self.y(x))

    @property
    def norm(self):
        return hypot(1, self.slope)


def _scanline(image, i, transpose):
    box = (0, i, image.width, i+1) if transpose else (i, 0, i+1, image.height)
    return [(a+b-1)*.5 for a, b in (m.span() for m in _INK.finditer(image.crop(box).tobytes()))
            if b-a <= 16]


def _probe(pixels, x, y, height, transpose):
    """Centre of an ink run near y. Retain the prediction through intersections."""
    def col(j):
        return pixels[j, x] if transpose else pixels[x, j]

    lo = round(y)
    if lo < 1 or lo >= height-1:
        return
    if not col(lo):
        if col(lo-1):
            lo -= 1
        elif col(lo+1):
            lo += 1
        else:
            return
    hi = lo
    while lo > 0 and col(lo-1) and hi-lo < 16:
        lo -= 1
    while hi+1 < height and col(hi+1) and hi-lo < 16:
        hi += 1
    return (lo+hi)*.5, hi-lo+1


def _extend(pixels, size, transpose, seed, slope, intercept):
    """Walk in both directions, maintaining a running straight-line fit."""
    w, h = size
    samples, ends = [], []
    for sign, stop in ((-1, -1), (1, w)):
        m, b = slope, intercept
        last = seed
        sx = sy = sxx = sxy = n = 0
        for x in range(seed, stop, sign):
            y = m*x+b
            hit = _probe(pixels, x, y, h, transpose)
            if not hit:
                break
            last = x
            cy, width = hit
            if abs(cy-y) > 2 or width > 15:
                continue
            if x % 3 == 0:
                samples.append((x, cy, width))
            sx += x
            sy += cy
            sxx += x*x
            sxy += x*cy
            n += 1
            if n >= 60 and n % 32 == 0:
                new = (n*sxy - sx*sy)/(n*sxx - sx*sx)
                if abs(new-slope) <= .024:
                    m, b = new, (sy-new*sx)/n
        ends.append(last)
    if len(samples) < .21 * (ends[1]-ends[0]) or len(samples) < 24:
        return
    xs, ys, widths = zip(*samples)
    m, b = linear_regression(xs, ys)
    if abs(m) <= 1.02 and median(abs(m*x+b-y) for x, y in zip(xs, ys)) <= 1:
        return Stroke(*ends, m, b, median(widths)/hypot(1, m))


def strokes(binary, transpose=False, step=20):
    """Seed with sparse cross-sections. Require contiguous support before retaining a line."""
    w, h = binary.size[::-1] if transpose else binary.size
    pix = binary.load()
    cuts = [_scanline(binary, x, transpose) for x in range(0, w, step)]
    result = []
    span = 8*step
    work = 0
    for i in range(len(cuts)-8):
        start = i*step
        seen = [s for s in result if s.start <= start+2 and s.stop >= start+span-2]
        for a in cuts[i]:
            final = cuts[i+8]
            for j in range(bisect_left(final, a-span-1), bisect_left(final, a+span+2)):
                work += 1
                if work > 300000:
                    raise ValueError("Dense scan requires manual review")
                b = final[j]
                if any(abs(s.y(start)-a) < 3 and abs(s.y(start+span)-b) < 3 for s in seen):
                    continue
                xs, ys = [start, start+span], [a, b]
                for k in range(1, 8):
                    v = a+k*(b-a)/8
                    row = cuts[i+k]
                    t = bisect_left(row, v-2)
                    if t < len(row) and row[t] <= v+2:
                        xs.append(start+k*step)
                        ys.append(row[t])
                    if k+2-len(xs) > 1:
                        break
                if len(xs) < 8:
                    continue
                m, z = linear_regression(xs, ys)
                s = _extend(pix, (w, h), transpose, start+span//2, m, z)
                if not s or s.start > start+step or s.stop < start+span-step:
                    continue
                if any(abs(r.y(start)-s.y(start)) < 3 and abs(r.y(start+span)-s.y(start+span)) < 3
                       for r in seen):
                    continue
                result.append(s)
                seen.append(s)
                if len(result) > 600:
                    raise ValueError("Too many long strokes")
    return result
