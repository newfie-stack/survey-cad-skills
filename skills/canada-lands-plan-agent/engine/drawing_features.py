"""Read-only, local PDF feature inventory. Every match is a review cue, never a right."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from math import dist
from pathlib import Path
import re
import subprocess

import pymupdf as pdf

from .feature_geometry import (dimensions_match, drawing_index, graphic, inside,
                               neighbours, relation, repeated_views)
from .scan_dimensions import plan_reference

# Keep captions and potential table rows distinct from mapped figures.
PATTERNS = {
    "reserve_side": r"\b(?:east|west|north|south) boundary of .{1,80}?reserve no\.?\s*\w+",
    "road_label": r"(?:\b\d+\.\d+\s*)?(?:(?:undeveloped|theoretic(?:\(al\)|al)?) )?road allowance",
    "pipeline_label": r"(?:\d+\.\d+ )?P/L\s*R/W",
    "access_label": r"\b\d+\.\d+\s*A/R\b",
    "found_post": r"\bFd\.\s*[I1l|]\.?.{0,75}",
    "control": r"\bGCP\s*\d+\b",
    "residence": r"\bresidence\b.{0,35}",
    "facility_text": r"\b(?:compressor site|pad site and access road)\b",
    "pointer": r"\bsee (?:(?:pad site|gnss control network) )?detail(?: [A-Z]\b)?",
    "detail": r"\b(?:(?:pad site|gnss control network) detail|detail [A-Z]\b)",
    "offset": r"\b(?:I\.?C\.?P\.?|bottom hole) +\d+\.\d+ [NS]\.? +\d+\.\d+ [EW]\.?",
    "area_heading": r"\b(?:temporary area\(s\)|incidental activities|areas)(?!\w)",
    "activity": r"\b(?:log deck|(?:temporary )?work ?space|TWS)\b",
    "legend_hint": r"\btemporary area shown thus\b",
    "map_heading": r"\b(?:access route map|surface development sketch)\b",
}
DIM = re.compile(r"\b(\d+(?:\.\d+)?) *[x×] *(\d+(?:\.\d+)?) *(?:m )?"
                 r"(log deck|(?:temporary )?work ?space|TWS)\b", re.I)
ROW = re.compile(r"\b(log deck|(?:temporary )?work ?space|TWS|compressor site)\s*:?[ ]*"
                 r"((?:\d+(?:\.\d+)?\s*ha\b(?:\s*\(?\d+\.\d+\s*Ac\.\)?)?\s*)+)", re.I)


def _reference_words(words):
    """Keep an intact registry suffix separate from oversized, off-baseline noise."""
    if len(words) < 3:
        return words
    number, registry = words[-2:]
    if not (re.fullmatch(r"[A-Z]?\d+[A-Z]?", number[1], re.I)
            and registry[1].upper() in ("CLSR", "LTO")):
        return words
    # Preserve a printed PLAN token. Never discard an ambiguous row of
    # normal-height digits or combine separate words to repair a reference.
    n = 3 if words[-3][1].upper() == "PLAN" else 2
    if n == 2 and any(re.search(r"[0-9]", word[1]) for word in words[:-n]):
        return words
    h = registry[0].height
    if (all(abs(w[0].y0-registry[0].y0) < .4*h for w in words[-n:])
            and all(0 <= b[0].x0-a[0].x1 < 2*h for a, b in zip(words[-n:], words[1-n:]))
            and all(w[2] < 70 and w[0].height > 2*h and w[0].y1-registry[0].y1 > h
                    for w in words[:-n])):
        return words[-n:]
    return words


def ocr_lines(page):
    """Use only the rendered page on stdin. No shell, external service or temporary file."""
    scale = min(3.7, 5100 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY)
    raw = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11", "tsv"],
                         input=pix.tobytes("png"), capture_output=True, timeout=60, check=True)
    lines = defaultdict(list)
    for row in raw.stdout.decode("utf8", "replace").splitlines()[1:]:
        parts = row.split("\t", 11)
        if len(parts) == 12 and parts[0] == "5" and parts[-1].strip():
            x, y, w, h = map(int, parts[6:10])
            box = pdf.Rect(x / scale, y / scale, (x+w) / scale, (y+h) / scale)
            lines[tuple(parts[1:5])].append((box, parts[-1], float(parts[10])))
    for words in lines.values():
        words = _reference_words(words)
        rect = pdf.Rect()
        for box, _, _ in words:
            rect |= box
        yield rect, " ".join(w[1] for w in words), min(w[2] for w in words)


def labels(blocks):
    result = []
    pointers = [r for r, t, c in blocks if c is not None and t.strip().upper() == "SEE"]
    for rect, text, confidence in blocks:
        clean = " ".join(text.split())
        if confidence is not None and re.fullmatch("DETAIL [A-Z]", clean, re.I):
            near = [r for r in pointers if 0 <= rect.y0 - r.y1 <= 1.5 * rect.height
                    and rect.x0 <= (r.x0 + r.x1) / 2 <= rect.x1]
            if len(near) == 1:
                result.append(dict(kind="pointer", text="SEE " + clean, box_pt=list(rect | near[0]),
                                   ocr_min=None, inferred_from_two_lines=True))
                continue
        # Preserve whole registry rows, including ambiguous competitors. A substring
        # match can silently turn the last group of a number into a different plan.
        for line in text.splitlines():
            row = " ".join(line.split())
            if not re.search(r"\b(?:CLSR|LTO)\b", row, re.I):
                continue
            if plan_reference(row):
                kind = "record_text"
            elif re.fullmatch(r"(?:PLAN )?_+ (?:CLSR|LTO)", row, re.I):
                kind = "blank_reference"
            else:
                kind = "ambiguous_reference"
            result.append(dict(kind=kind, text=row, box_pt=list(rect), ocr_min=confidence))
        for kind, pattern in PATTERNS.items():
            for m in re.finditer(pattern, clean, re.I):
                if kind == "detail" and clean[:m.start()].lower().endswith("see "):
                    continue
                result.append(dict(kind=kind, text=m[0], box_pt=list(rect), ocr_min=confidence))
        for row in ROW.finditer(clean):
            amounts = re.findall(r"(\d+(?:\.\d+)?)\s*ha\b", row[2], re.I)
            result.append(dict(kind="area_row", text=row[0], hectares=amounts,
                               box_pt=list(rect), ocr_min=confidence))
    return result


def dimension_groups(page):
    # A block can contain captions in different viewports on one baseline.
    # Retain each complete line, joining a split dimension/name only locally.
    for block in page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        lines = [(pdf.Rect(line["bbox"]), " ".join(span["text"] for span in line["spans"]).strip())
                 for line in block.get("lines", [])]
        for i, (r, line) in enumerate(lines):
            if DIM.search(line):
                yield r, line, None
            elif i + 1 < len(lines):
                nxt, label = lines[i + 1]
                if (not DIM.search(label) and abs(nxt.y0 - r.y1) < max(r.height, nxt.height)
                        and min(nxt.x1, r.x1) > max(nxt.x0, r.x0)):
                    yield r | nxt, line + " " + label, None


def associate(shapes, blocks):
    """Use local dimension labels only. Reject competing outlines or competing names."""
    named = []
    for box, text, _ in blocks:
        match = list(DIM.finditer(" ".join(text.split())))
        if len(match) != 1:
            continue
        x, y, kind = match[0].groups()
        sides = sorted([float(x), float(y)])
        options = []
        for idx, shape in enumerate(shapes):
            rect = shape["box"]
            long = max(rect.width, rect.height)
            if max(box.width, box.height) > long * 2.5:
                continue
            margin = .65 * long
            if (rect + (-margin, -margin, margin, margin)).contains((box.tl + box.br) * .5):
                if dimensions_match(shape["points"], sides):
                    options.append(idx)
        if len(options) == 1:
            named.append((options[0], kind.lower(), sides, box))
    results = []
    for i, kind, sides, box in named:
        if sum(other[0] == i for other in named) != 1:
            continue
        small = shapes[i]
        large = neighbours(small, shapes)
        if len(large) != 1:
            continue
        heavy = large[0]
        results.append(dict(kind=kind, dimensions=sides, label_pt=list(box),
                            heavy_box_pt=list(heavy["box"]), heavy=graphic(heavy),
                            outline=graphic(small), outline_box_pt=list(small["box"]),
                            relationship=relation(small["points"], heavy["points"])))
    return results


def side_pairs(cues, paths, lines):
    """A bounded convention for vertical reserve lines with names on opposite sides."""
    candidates = []
    sides = [c for c in cues if c["kind"] == "reserve_side"]
    for a, b in combinations(sides, 2):
        if {c["text"].lower().split()[0] for c in (a, b)} != {"east", "west"}:
            continue
        left, right = sorted([pdf.Rect(c["box_pt"]) for c in (a, b)], key=lambda r: r.x0)
        top, bottom = max(left.y0, right.y0), min(left.y1, right.y1)
        if bottom <= top or not 0 < right.x0 - left.x1 < bottom - top:
            continue
        xs = [(p.x + q.x) / 2 for path in paths if path["type"] == "s"
              for item in path["items"] if item[0] == "l" for p, q in [item[1:]]
              if abs(p.x - q.x) < 1 and left.x1 < p.x < right.x0
              and min(p.y, q.y) <= top and max(p.y, q.y) >= bottom]
        if not xs or max(xs) - min(xs) > 2:
            continue
        x = sum(xs) / len(xs)
        ticks = {round(mid.y, 1) for p, q, mid, _ in lines if top < mid.y < bottom and
                 min(p.x, q.x) < x < max(p.x, q.x) and abs(p.y - q.y) > 1
                 and dist(p, q) < bottom - top}
        if len(ticks) >= 4:
            candidates.append(dict(names=[a["text"], b["text"]], tick_count=len(ticks),
                                   segment_pt=[x, top, x, bottom]))
    return candidates


def control_symbols(words, circles):
    results = []
    for word in words:
        name = word[4].strip("()")
        if not re.fullmatch(r"GCP\d+", name, re.I):
            continue
        r = pdf.Rect(word[:4])
        nearby = [circle for circle in circles if dist((circle.tl + circle.br) * .5,
                                                        (r.tl + r.br) * .5) < 2.6 * r.height]
        if nearby and len(nearby) <= 8 and all(dist((a.tl + a.br) * .5, (b.tl + b.br) * .5) < .5
                          for a, b in combinations(nearby, 2)):
            results.append(dict(text=name, box_pt=list(r),
                                circle_pt=list(max(nearby, key=lambda a: a.width))))
    return results


def residence_symbols(paths, cues):
    """One upright gabled symbol convention. Require a unique nearby residence callout."""
    captions = [c for c in cues if c["kind"] == "residence"]
    if not captions:
        return []
    template = [(.5, 0), (0, .5), (.25, .5), (.25, 1), (.75, 1), (.75, .5), (1, .5)]
    houses = []
    for path in paths:
        lines, r = path["items"], path["rect"]
        if (path["type"] != "s" or len(lines) != 7 or min(r.width, r.height) < 2
                or not .8 <= r.width / r.height <= 1.4 or any(t[0] != "l" for t in lines)):
            continue
        if any(dist(a[2], b[1]) > .05 for a, b in zip(lines, lines[1:] + lines[:1])):
            continue
        pts = [((p.x-r.x0) / r.width, (p.y-r.y0) / r.height) for _, p, _ in lines]
        start = min(range(7), key=lambda i: pts[i][1])
        if any(all(dist(pts[(start + direction*i) % 7], t) <= .11 for i, t in enumerate(template))
               for direction in (1, -1)):
            houses.append(r)
    if len(houses) * len(captions) > 100000:
        raise ValueError("Too many symbol associations")
    pairs = []
    for i, cue in enumerate(captions):
        box = pdf.Rect(cue["box_pt"])
        for j, house in enumerate(houses):
            gap = max(box.x0 - house.x1, house.x0 - box.x1)
            if (0 <= gap <= house.width and box.y0 < (house.y0 + house.y1) * .5 < box.y1
                    and .5 * house.height <= box.height <= 4 * house.height):
                pairs.append((i, j))
    return [dict(text=captions[i]["text"], box_pt=list(houses[j]), label_pt=captions[i]["box_pt"])
            for i, j in pairs if sum(a == i or b == j for a, b in pairs) == 1]


def ring_groups(paths, activities):
    """Locate recurring nested rings. The legend and symbol identity need independent review."""
    arcs = defaultdict(list)
    for path in paths:
        items, r = path["items"], path["rect"]
        if (path["type"] != "s" or len(items) != 2 or r.width < 1 or r.height <= 0 or
                not all(t[0] == "c" for t in items) or abs(r.width / r.height - 2) > .12):
            continue
        a, b = items[0][1], items[-1][-1]
        if abs(a.y - b.y) < .15 and abs(abs(a.x-b.x) - r.width) < .15:
            centre = (a+b) * .5
            arcs[round(centre.x, 1), round(centre.y, 1)].append(
                (round(r.width, 1), (r.y0 + r.y1) / 2 > centre.y))
    rings = [pdf.Point(*xy) for xy, values in arcs.items()
             if len({w for w, upper in values if upper} & {w for w, upper in values if not upper}) >= 2]
    results = []
    for i, activity in enumerate(activities):
        limit = [pdf.Point(*p) for p in activity["heavy"]["vertices_pt"]]
        locations = [list(p) for p in rings if inside(limit, p)]
        if locations:
            results.append(dict(activity_index=i, centres_pt=locations))
    return results


def inspect_page(page, ocr, *, junctions=False):
    item = dict(page=page.number + 1, status="REVIEW_REQUIRED", notes=[], labels=[],
                activities=[], repeat_candidates=[], boundary_pairs=[], control_symbols=[],
                hatched_outlines=[], residence_symbols=[], ring_groups=[])
    if page.rotation:
        item.update(mode="rotated")
        item["notes"].append("Unsupported page rotation")
        return item
    blocks = [(pdf.Rect(b[:4]), b[4], None) for b in page.get_text("blocks")
              if b[6] == 0 and b[4].strip()]
    if not blocks:
        item.update(mode="no_native_text")
        item["notes"].append("No native text. No automated linework interpretation")
        if ocr:
            try:
                rows = list(ocr_lines(page))
                item["labels"] = labels(rows)
                item["mode"] = "ocr"
            except (OSError, subprocess.SubprocessError, ValueError):
                item["notes"].append("Local OCR unavailable or failed")
            if item["mode"] == "ocr" and any(c["kind"] == "pipeline_label" for c in item["labels"]):
                from .scan_junctions import inspect_scan
                try:
                    item["scan_review"] = inspect_scan(page, item["labels"], rows)
                    item["notes"][0] = "No native text. Check scan candidates and unmatched linework visually"
                except (ValueError, RuntimeError, OverflowError):
                    item["notes"].append("Junction screening incomplete. Review scan visually")
        if junctions:
            from .scan_network import compare_arrows, inspect_network
            try:
                item["network_review"] = inspect_network(page)
                compare_arrows(item["network_review"], item.get("scan_review"))
                item["notes"][0] = "Textless sheet. Review junction candidates and missed linework."
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, OverflowError):
                item["notes"].append("Three-arm search incomplete. Check linework manually")
        return item
    images = [pdf.Rect(im["bbox"]) for im in page.get_image_info()]
    item["mode"] = "mixed" if images else "vector"
    paths = page.get_drawings()
    if images:
        item["notes"].append("Embedded imagery excluded. Inspect visually for hidden features")
        blocks = [b for b in blocks if not any(im.intersects(b[0]) for im in images)]
        # Keep geometry only outside raster extents, including otherwise zero-width lines.
        paths = [d for d in paths if not any(im.intersects(d["rect"] + (-.1, -.1, .1, .1))
                                             for im in images)]
    item["labels"] = labels(blocks)
    shapes, lines, circles = drawing_index(paths)
    # Rule out sheet frames before selecting nearby heavy outlines.
    shapes = [s for s in shapes if not (s["box"].width > .9 * page.rect.width
              and s["box"].height > .9 * page.rect.height)]
    if sum(c["kind"] == "reserve_side" for c in item["labels"]) > 20:
        raise ValueError("Too many potential side labels")
    groups = [b for b in dimension_groups(page) if not any(im.intersects(b[0]) for im in images)]
    item["hatched_outlines"] = [graphic(s) for s in shapes if s["hatch_strokes"]]
    item["activities"] = associate(shapes, groups)
    item["repeat_candidates"] = repeated_views(item["activities"])
    item["boundary_pairs"] = side_pairs(item["labels"], paths, lines)
    words = [w for w in page.get_text("words") if not any(im.intersects(pdf.Rect(w[:4])) for im in images)]
    item["control_symbols"] = control_symbols(words, circles)
    item["residence_symbols"] = residence_symbols(paths, item["labels"])
    item["ring_groups"] = ring_groups(paths, item["activities"])
    return item


def inspect_drawing(path, *, ocr=False, junctions=False):
    pages = []
    with pdf.open(Path(path)) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("Expected a readable unencrypted PDF")
        for page in doc:
            try:
                pages.append(inspect_page(page, ocr, junctions=junctions))
            except (RuntimeError, ValueError, OverflowError) as exc:
                pages.append(dict(page=page.number+1, status="REVIEW_REQUIRED", mode="unreadable",
                                  notes=[type(exc).__name__ + " during feature extraction"]))
    return dict(pages=pages, formal_check_readiness="INSUFFICIENT_EVIDENCE",
                scope="Drawing candidates only. A missing match does not establish absence. "
                      "Confirm symbols, rights, page links and schedules independently.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--ocr", action="store_true", help="Try local Tesseract on textless sheets")
    parser.add_argument("--junctions", action="store_true",
                        help="Search textless sheets for three-arm joins with local rotated OCR")
    opts = parser.parse_args()
    print(json.dumps(inspect_drawing(opts.pdf, ocr=opts.ocr, junctions=opts.junctions), indent=2))
