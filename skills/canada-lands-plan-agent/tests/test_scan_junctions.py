"""Fictional pixel tests for full-sheet junction review. No surveyed coordinates."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pymupdf as pdf

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.scan_junctions import search, _at_corner
from engine.drawing_features import inspect_page, labels as read_labels, ocr_lines, _reference_words
from engine.terminal_evidence import end_evidence
sys.path.pop(0)


def sheet(offset=0, omit=False, plain=False, through=False, cap=3, missing=False):
    image = Image.new("L", (1240, 900), 255)
    draw = ImageDraw.Draw(image)
    y = 262+offset
    pts = [(890, y), (875, y+36), (850, y+72)]
    for i, (x, row) in enumerate(pts):
        draw.line([(64, row), (1080 if through and i == 0 else x, row)], 0, 3)
    draw.line(pts[:2], 0, cap)
    if not missing:
        draw.line(pts[1:], 0, 3)
    draw.line([(735, y-100), (765, y+200)], 0, 3)
    labels = []
    for j, (x, tag) in enumerate([(310, "00001"), (570, "00002")]):
        for sign in (-1, 1):
            u = y + 36*j + (36 if sign == 1 else 0)
            if omit and not j and sign < 0:
                continue
            draw.line([(x, u), (x, u+sign*56)], 0, 3)
            if not plain:
                draw.polygon([(x, u), (x-5, u+sign*26), (x+5, u+sign*26)], 0)
        t = y+36*(j+1)+61
        labels.append(dict(kind="pipeline_label", text="12.00 P/L R/W",
                           box_pt=[x-145, t, x+6, t+14], ocr_min=94))
        labels.append(dict(kind="record_text", text="Plan "+tag+" CLSR",
                           box_pt=[x-165, t+20, x+6, t+34], ocr_min=93))
    return image, labels, pts


class ScanJunctions(unittest.TestCase):
    def locate(self, image, cues):
        before = image.tobytes()
        result = search(image, cues, [], 1)
        self.assertEqual(before, image.tobytes())
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        return result

    def joined(self, image, labels):
        out = self.locate(image, labels)
        node, = out["junctions"]
        return [out["links"][i]["record"] for i in node["end_links"]], node

    def test_moved_junction_and_shuffled_ocr(self):
        for dy in (0, 237):
            image, labels, ends = sheet(offset=dy)
            records, node = self.joined(image, labels[::-1])
            self.assertEqual(records, ["00001 CLSR", "00002 CLSR"])
            for observed, expected in zip(node["corners_pt"], ends):
                for a, b in zip(observed, expected):
                    self.assertAlmostEqual(a, b, delta=3)
            self.assertTrue(all(e["cue"] == "insufficient" for e in node["evidence"]))

    def test_swap_identifiers_changes_assignment(self):
        im, labels, _ = sheet()
        labels[1]["text"], labels[3]["text"] = labels[3]["text"], labels[1]["text"]
        self.assertEqual(self.joined(im, labels)[0], ["00002 CLSR", "00001 CLSR"])

    def test_blank_or_weak_reference_never_borrows_a_number(self):
        for change in [dict(kind="blank_reference", text="Plan ____ CLSR"), dict(ocr_min=20)]:
            im, labels, _ = sheet()
            labels[1].update(change)
            self.assertEqual(self.joined(im, labels)[0], [None, "00002 CLSR"])

    def test_ambiguous_ocr_rows_and_competing_labels(self):
        for n in (1, 2):
            im, labels, _ = sheet()
            labels.extend(labels[2:2+n])
            self.assertEqual(self.joined(im, labels)[0], ["00001 CLSR", None])

    def test_whole_row_reference_formats_reach_the_correct_strip(self):
        for raw, expected in (("Plan 000011 CLSR", "000011 CLSR"),
                              ("Plan 000 0012 LTO", "000 0012 LTO"),
                              ("0000012 LTO", "0000012 LTO"),
                              ("plan 000   0012 lto", "000 0012 LTO")):
            with self.subTest(raw=raw):
                image, cues, _ = sheet()
                cues[1]["text"] = raw
                rows = [(pdf.Rect(c["box_pt"]), c["text"], c["ocr_min"]) for c in cues]
                self.assertEqual(self.joined(image, read_labels(rows))[0], [expected, "00002 CLSR"])

    def test_unclear_identifiers_never_become_trailing_plan_numbers(self):
        for raw in ("Plan 00 001 CLSR", "Plan 1 00001 CLSR", "Plan 0-0001 LTO",
                    "Plan 00001 / 00007 CLSR", "Plan 00001 CLSR or 00009 CLSR",
                    "Plan 0001 002 LTO", "Plan 00001 CLSR?", "FB 00001 CLSR"):
            with self.subTest(raw=raw):
                image, cues, _ = sheet()
                cues[1]["text"] = raw
                rows = [(pdf.Rect(c["box_pt"]), c["text"], c["ocr_min"]) for c in cues]
                extracted = read_labels(rows)
                self.assertIn(raw, [c["text"] for c in extracted if c["kind"] == "ambiguous_reference"])
                self.assertEqual(self.joined(image, extracted)[0], [None, "00002 CLSR"])
                # The association API can also receive caller-supplied rows.
                self.assertEqual(self.joined(image, cues)[0], [None, "00002 CLSR"])
                if raw == "Plan 0-0001 LTO":
                    rows.append((rows[1][0], "Plan 00009 CLSR", 99))
                    self.assertEqual(self.joined(image, read_labels(rows))[0], [None, "00002 CLSR"])

    def test_native_block_preserves_separate_reference_lines(self):
        rows = read_labels([(pdf.Rect(5, 8, 160, 82),
                             "Plan 000011 CLSR\nPlan 000 0012 LTO\nPlan 0-0001 LTO", None)])
        self.assertEqual([r["text"] for r in rows if r["kind"] == "record_text"],
                         ["Plan 000011 CLSR", "Plan 000 0012 LTO"])
        self.assertEqual([r["text"] for r in rows if r["kind"] == "ambiguous_reference"],
                         ["Plan 0-0001 LTO"])

    def test_shaft_without_opposed_heads_is_inadequate(self):
        for kwargs in (dict(omit=True), dict(plain=True)):
            im, labels, _ = sheet(**kwargs)
            self.assertFalse(self.locate(im, labels)["junctions"])

    def test_line_continuation_or_missing_end(self):
        for kwargs in (dict(through=True), dict(missing=True)):
            im, labels, _ = sheet(**kwargs)
            self.assertFalse(self.locate(im, labels)["junctions"])

    def test_unrelated_numbers_not_linked(self):
        im, labels, _ = sheet()
        for cue in labels:
            cue["box_pt"][1] += 350
            cue["box_pt"][3] += 350
        self.assertFalse(self.locate(im, labels)["links"])

    def test_single_heavy_end_ranked_independently(self):
        im, labels, _ = sheet(cap=7)
        _, node = self.joined(im, labels)
        self.assertEqual([e["cue"] for e in node["evidence"]], ["heavy_line", "insufficient"])

    def test_mirrored_scan_axes(self):
        im, labels, ends = sheet()
        # Keep lettering upright in both variants. The arrow shafts are horizontal now.
        for k, label in enumerate(labels):
            tx = 262+36*(k//2+1)+61
            ty = 310+260*(k//2)-5+20*(k%2)
            label["box_pt"] = [tx, ty, tx+150, ty+14]
        refs, node = self.joined(im.transpose(Image.Transpose.TRANSPOSE), labels)
        self.assertEqual(refs, ["00001 CLSR", "00002 CLSR"])
        for (x, y), (a, b) in zip(node["corners_pt"], ends):
            self.assertAlmostEqual(x, b, delta=3)
            self.assertAlmostEqual(y, a, delta=3)

    def test_integration_from_textless_page(self):
        im, labels, _ = sheet()
        with pdf.open() as doc:
            page = doc.new_page(width=im.width/4, height=im.height/4)
            page.insert_image(page.rect, pixmap=pdf.Pixmap(pdf.csGRAY, im.width, im.height, im.tobytes(), 0))
            rows = [(pdf.Rect([v/4 for v in l["box_pt"]]), l["text"], 92) for l in labels]
            with patch("engine.drawing_features.ocr_lines", return_value=rows):
                result = inspect_page(page, True)
            self.assertEqual(result["mode"], "ocr")
            review = result["scan_review"]
            node, = review["junctions"]
            self.assertEqual(len(node["sides_at_corner"]), 2)
            self.assertEqual({l["record"] for l in review["links"]}, {"00001 CLSR", "00002 CLSR"})
            self.assertAlmostEqual(node["corners_pt"][1][0], 875/4, delta=1)
            with patch("engine.drawing_features.ocr_lines", return_value=rows), patch(
                    "engine.scan_junctions.inspect_scan", side_effect=ValueError):
                partial = inspect_page(page, True)
            self.assertEqual(len(partial["labels"]), 4)
            self.assertNotIn("scan_review", partial)
            self.assertEqual(partial["status"], "REVIEW_REQUIRED")

    def test_nearby_side_must_have_continuous_ink(self):
        mask = Image.new("L", (280, 120), 0)
        pen = ImageDraw.Draw(mask)
        pen.line([(10, 45), (210, 45)], 1, 3)
        sides = [[(10, 45), (210, 45)], [(10, 75), (210, 75)]]
        args = (mask, (210, 45), sides, 1, 30, 3, [])
        self.assertEqual(_at_corner(*args)["side"], 0)
        pen.rectangle((200, 41, 203, 50), 0)
        self.assertIsNone(_at_corner(*args))

    def test_mixed_ocr_line_uses_only_clear_reference_tokens(self):
        tsv = (b"header\n5 1 1 1 1 1 10 12 12 45 12 ?\n"
               b"5 1 1 1 1 2 28 20 44 15 93 00003\n5 1 1 1 1 3 81 20 40 15 88 CLSR")
        with pdf.open() as doc, patch("engine.drawing_features.subprocess.run") as mock:
            page = doc.new_page(width=80, height=40)
            mock.return_value.stdout = tsv.replace(b" ", b"\t")
            (_, text, confidence), = list(ocr_lines(page))
            self.assertEqual((text, confidence), ("00003 CLSR", 88))
            mock.return_value.stdout = tsv.replace(b"93", b"39").replace(b" ", b"\t")
            self.assertEqual(list(ocr_lines(page))[0][2], 39)

    def test_valid_reference_with_prefix_noise_or_aligned_digit(self):
        tokens = [(pdf.Rect(40, 50, 70, 60), "PLAN", 92),
                  (pdf.Rect(75, 50, 110, 60), "00008", 95),
                  (pdf.Rect(115, 50, 148, 60), "CLSR", 94)]
        noise = (pdf.Rect(10, 52, 31, 80), "7", 62)
        self.assertEqual(_reference_words([noise, *tokens]), tokens)
        digit = (pdf.Rect(63, 50, 73, 60), "7", 62)
        ambiguous = [digit, *tokens[1:]]
        self.assertEqual(_reference_words(ambiguous), ambiguous)
        # Even a low-confidence leading digit can be part of the number.
        insecure = [noise, *tokens[1:]]
        self.assertEqual(_reference_words(insecure), insecure)

    def test_scope_limits(self):
        im, labels, _ = sheet()
        with self.assertRaises(ValueError):
            self.locate(im, labels*40)
        with self.assertRaises(ValueError):
            self.locate(im.convert("RGB"), labels)


class EndEvidence(unittest.TestCase):
    def scene(self, width=3):
        mask = Image.new('L', (500, 150), 0)
        pen = ImageDraw.Draw(mask)
        pen.line([(56, 65), (444, 65)], 1, width)
        for x in (56, 444):
            pen.ellipse((x-7, 58, x+7, 72), 1)
        notes = [((50, 80, 75, 88), "Fd.I.", 90), ((426, 80, 449, 88), "Pl.I.", 90),
                 ((75, 45, 185, 55), "90°00′00″ 44.25", 90),
                 ((324, 45, 413, 55), "90°00′00″ 66.75", 90)]
        return mask, notes

    def rank(self, mask, notes):
        result = end_evidence(mask, (212, 65), (288, 65), 3, notes, 1)
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        return result["cue"]

    def test_heavy_first(self):
        self.assertEqual(self.rank(*self.scene(7)), "heavy_line")

    def test_post_evidence_with_both_printed_courses(self):
        self.assertEqual(self.rank(*self.scene()), "two_post_course_candidates")

    def test_both_sides_require_mark_label_bearing_and_distance(self):
        mask, notes = self.scene()
        for i in range(4):
            self.assertEqual(self.rank(mask, notes[:i]+notes[i+1:]), "insufficient")
        for t in ("90°00′00″", "44.25", "90°99′18″ 56.78"):
            self.assertEqual(self.rank(mask, notes[:-1]+[(notes[-1][0], t, 95)]), "insufficient")
        for x in (56, 444):
            broken = mask.copy()
            ImageDraw.Draw(broken).rectangle((x-8, 54, x+8, 75), 0)
            self.assertEqual(self.rank(broken, notes), "insufficient")
