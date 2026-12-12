"""Read short local labels in line-aligned windows. Return candidates in page units."""
from collections import defaultdict
from io import BytesIO
from math import dist
import re
import subprocess

from PIL import Image, ImageOps

from .scan_dimensions import plan_reference

WIDTH = re.compile(r"\d+(?:\.\d+)?\s*m\s+(?:P/L\s+)?R/W", re.I)
BEARING = re.compile(r"""(?:[0-2]?\d?\d|3[0-5]\d)°\s*[0-5]\d['′’]\s*[0-5]\d["″”]""")
DECIMAL = re.compile(r"(?:0|[1-9]\d{0,5})\.\d{1,3}")
# Nearby context can include a short or punctuated label. It never supplies an arrow ID.
CONTEXT_REFERENCE = re.compile(r"Plan (\d{4,7}) (?:\(C\.L\.S\.R\.\)|CLSR|LTO)", re.I)


def _read(image, mode=11):
    buf = BytesIO()
    image.save(buf, format="PNG")
    data = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(mode), "tsv"],
                          input=buf.getvalue(), capture_output=True, check=True, timeout=10)
    lines = defaultdict(list)
    for row in data.stdout.decode("utf8", "replace").splitlines()[1:]:
        cols = row.split("\t", 11)
        if len(cols) == 12 and cols[0] == "5" and cols[-1].strip():
            x, y, w, h = map(int, cols[6:10])
            lines[tuple(cols[1:5])].append((x, y, x+w, y+h, float(cols[10]), cols[-1]))
    for words in lines.values():
        yield (" ".join(w[5] for w in words), min(w[4] for w in words),
               (min(w[0] for w in words), min(w[1] for w in words),
                max(w[2] for w in words), max(w[3] for w in words)))


def _window(gray, origin, vector, back, forward, height, zoom):
    """Deskew only a local window. Keep the exact mapping into the original scan."""
    x, y = origin
    u, v = vector
    if u < 0:
        u, v = -u, -v
        back, forward = forward, back
    ox, oy = x-back*u+height*v, y-back*v-height*u
    raster = gray.transform((int((forward+back)*zoom), int(2*height*zoom)), Image.Transform.AFFINE,
                            (u/zoom, -v/zoom, ox, v/zoom, u/zoom, oy),
                            Image.Resampling.BICUBIC, fillcolor=255)
    return raster, (ox, oy, u, v)


def _centre(transform, x, y, scale):
    a, b, u, v = transform
    return [round((a+u*x-v*y)/scale, 2), round((b+v*x+u*y)/scale, 2)]


def _match(rows, gap):
    """Require a central width caption and a unique aligned stack of observations."""
    widths = [r for r in rows if WIDTH.fullmatch(r[0]) and abs(r[3]) < .30*gap]
    if len(widths) != 1 or widths[0][1] < 60:
        return
    width = widths[0]
    result = dict(caption=width[4], bearing=None, distance=None)
    aligned = [r for r in rows if abs(r[2]-width[2]) < 1.15*gap and .52*gap < abs(r[3]) < 1.65*gap]
    bearings = [r for r in aligned if BEARING.fullmatch(r[0])]
    lengths = [r for r in aligned if DECIMAL.fullmatch(r[0])]
    if len(bearings) == len(lengths) == 1 and min(bearings[0][1], lengths[0][1]) >= 70:
        result.update(bearing=bearings[0][4], distance=lengths[0][4])
    return result


def arm_text(gray, arm, scale):
    gap = arm.gap
    reach = min(570, max(dist(e.p, e.q) for e in (arm.left, arm.right)))+65
    height = min(195, max(130, 2.25*gap))
    zoom = 1.65
    raster, transform = _window(gray, arm.tip, arm.left.unit, 1.6*gap, reach, height, zoom)
    rows = []
    for text, confidence, (l, t, r, b) in _read(raster):
        x, y = (l+r)/(2*zoom), (t+b)/(2*zoom)
        along = x-1.6*gap if arm.left.unit[0] >= 0 else reach-x
        if not 0 < along < reach-65 or l < 2 or r >= raster.width-2:
            continue
        item = dict(text=text, ocr_min=round(confidence), centre_pt=_centre(transform, x, y, scale))
        rows.append((text, confidence, x, y-height, item))
    # A parallel reference is useful context. It cannot be assigned on orientation alone.
    refs = [r[4] for r in rows if r[1] >= 70 and r[0].upper().startswith("PLAN ")
            and (plan_reference(r[0]) or CONTEXT_REFERENCE.fullmatch(r[0]))]
    return dict(inline=_match(rows, gap), nearby_references=refs)


def _single(image, mode):
    rows = list(_read(image, mode))
    if len(rows) != 1:
        return
    text, confidence, box = rows[0]
    x = (box[0]+box[2])/2
    if (DECIMAL.fullmatch(text) and confidence >= 75 and
            abs(x-image.width/2) < .18*(image.width-30) and
            box[0] > 15 and box[2] < image.width-15):
        return text, confidence, x-15, (box[1]+box[3])/2-15


def end_text(gray, p, q, weight, scale):
    """Check either side of a closing line. Reject a conflicting or incomplete reading."""
    span = dist(p, q)
    axis = tuple((b-a)/span for a, b in zip(p, q))
    mid = tuple((a+b)/2 for a, b in zip(p, q))
    hits = []
    for sign in (-1, 1):
        readings = []
        for zoom, mode in ((2, 7), (3, 6)):
            raster, transform = _window(gray, mid, axis, .55*span, .55*span, .5*span, zoom)
            cut = round(raster.height/2 + sign*zoom*max(weight*.75, span*.135))
            t, b = (0, cut) if sign < 0 else (cut, raster.height)
            if b-t < 12:
                break
            band = ImageOps.expand(raster.crop((0, t, raster.width, b)), 15, 255)
            item = _single(band, mode)
            if item:
                text, confidence, x, y = item
                readings.append(dict(text=text, ocr_min=round(confidence),
                                     centre_pt=_centre(transform, x/zoom, (t+y)/zoom, scale)))
        if readings:
            hits.append(readings)
    if len(hits) == 1 and len(hits[0]) == 2 and hits[0][0]["text"] == hits[0][1]["text"]:
        return min(hits[0], key=lambda r: r["ocr_min"])
