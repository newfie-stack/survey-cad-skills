# Synthetic PDF pre-check milestone — development acceptance

**Scope:** Only the bounded prototype at `engine/pdf_precheck.py`. This is not the installed private ChatGPT plugin, a whole-plan reviewer, or an IOGC/CLSR certifier.

## Reproduce

From repository root using Python 3.11+:
```bash
python -m pip install -r skills/canada-lands-plan-agent/tests/requirements-pdf.txt
python -m unittest discover -s skills/canada-lands-plan-agent/tests -p 'test_pdf_precheck.py' -v
```

The generator creates fictional two-sheet PDF plans and separate fictional source-reference PDFs in a temporary directory. No plan binaries, registered-plan data or client content are committed. The independent source PDF is read by the reviewer, while answer keys remain exclusively in tests. The tests verify that input bytes are unchanged.

## Acceptance and coverage

The comparison suite contains 13 scenarios with 13 intentionally seeded, source-observable defects: missing vector north arrow, misleading lone N in title block, mismatched CLSR source reference, absent IA table, wrong IA total, road allowance label absent from map or present only in legend, missing titleblock NOTES, mismatched document type, and combined defects. Clean formal-plan and Surface Permit controls measure false alarms.

Additional tests require REVIEW_REQUIRED for unknown north-arrow style, relocated north arrow, missing source plan, unknown IA requirement, missing page and raster/image-only PDF. The script can report a location-specific discrepancy only where the review panel and applicability have been explicitly established.

Synthetic acceptance gate: 100% precision, 100% recall, zero false positives on clean cases, all unit tests passed, no input writes, and no claims of formal review readiness or regulatory approval. These numbers do not predict accuracy on uncontrolled plans.

## Constraints

- Supports native PDF text plus one known three-line vector arrow style only. Scanned/outlined/rotated/alternative symbols require manual review.
- Source panels and applicability flags must be verified for each document. Test fixture coordinates must never be assumed for real plans.
- A CLSR reference disagreement is a discrepancy against the supplied independent PDF, not a legal title determination.
- IA arithmetic is printed-value reconciliation, not geometry or surveyed-area validation. The 0.0001 ha comparison threshold is a fixture tabulation rule, not an IOGC tolerance.
- The screening output always states formal_check_readiness=INSUFFICIENT_EVIDENCE. Clear bounded screening is not a whole-plan PASS.
- The private ChatGPT plugin is not automatically changed by this repository update, and there is no verified plugin-to-Python runtime integration.

## Remaining before professional use

Independent review on diverse, authorized real-world layouts; professional adjudication; current source applicability; CAD-versus-PDF geometry verification; reliable handling of scanned/raster material; exact correction localization; and private plugin runtime/security validation. Never commit private plan files to public GitHub.

## Compressor site comparison

Run `python skills/canada-lands-plan-agent/tests/test_compressor_site.py /tmp/compressor-review` with a **new** output directory to save fictional PDFs and raw results. The normal unittest suite runs the same cases in temporary folders. A combines seven errors, B is clean, and seven isolated variants test interactions. The fictional Record supplies the requested document types, local grid, unchanged limits and table instructions. These are exercise assumptions only.

Score the PDF screen separately from triage (supplied workspace values) and the test-only rectangle and text comparison. The latter uses known page coordinates, orientation and simple shapes. It establishes whether the defects are really present and must never count as detection by the agent. The original 13-case score excludes these stress cases.

### Paired milestone

Call `engine.paired_precheck.inspect_pair(lease, workspace, source, rules)` with three independently profiled `Sheet` objects and `PairRules`. See `inputs()` in [the synthetic runner](test_compressor_site.py) for a worked example. Use the returned **aggregate** findings, unresolved items and paired checks. The nested single-sheet screens alone omit the cross-document evidence. The engine gets no answer key, expected coordinates, expected area or expected facility ID.

- Verify the brief separately. Set each rule to true only for a confirmed obligation, false for an excluded check, or leave unknown to request review. For example, a proposed lease extension can legitimately change limits. A conflicting reference is reported separately, so confirm the independent source selection before acting on any comparison.
- Supply verified native-text panels, the common grid identity, the PDF location of grid zero in points from the lower left, points per metre and per-sheet RGB styles. Panel boxes use the upper left. Use independent survey control for registration. Never fit the lease under review to the reference or infer tenure from the as-built fence.
- Only one retained axis-aligned rectangular lease and one fully visible labelled rectangular pipeline R/W are supported per map. Positions are compared on all four sides. Printed permanent hectares are checked against the record rectangle independently of the draft geometry. A facility ID mismatch establishes disagreement only. The reviewer must confirm which label is correct.
- Pipeline omission requires confirmed applicability, an identified corridor in the source and an adequately covered draft panel with neither the identified outline nor a label. Partial or ambiguous evidence needs review. Use only verified styles. Unrecognized paths, altered conventions or scans require manual review. The engine cannot validate the accuracy of supplied registration or prove legal interest status.
- The compressor example uses 0.001 m and 0.00005 ha for synthetic comparison only. These are not survey tolerances. The optional overlap panel enables a separate arithmetic comparison of printed totals and components even when document type conflicts defer IA applicability. Two reports of the same total discrepancy count once.

**Reproduce from the repository root.** The normal suite checks nine compressor scenarios, alternate layouts, evidence gaps and the original PDF suite. The optional exhaustive command runs all 128 combinations of the same seven changes locally to conserve CI time.

```sh
python -m unittest discover -s skills/canada-lands-plan-agent/tests -v
python skills/canada-lands-plan-agent/tests/test_compressor_site.py --matrix
```

Require exact agreement by sheet and error category, no clean-control findings or gaps, unchanged PDFs and continued deferral of uncertain IA applicability. Keep this synthetic score separate from the 13-case single-sheet benchmark. Next owner is the technical reviewer for independent layout and control validation before any private runtime integration.

### Reserve evidence supplement

Run `python -m unittest discover -s skills/canada-lands-plan-agent/tests -p test_reserve_precheck.py -v` from the repository root. The separate supplemental screen compares selected text against an independently supplied brief. A controlled application excerpt tests nine contradictions and one blank gate panel requiring visual review. The clean excerpt has 16 checks. The suite covers the distinction between application and CLSR plotting, alternative registry evidence, absent sources and incomplete schedules. Retain manual review of unscreened items in the [coverage checklist](../references/official-checklist-coverage.md#section-tied-surface-lease-on-reserve-land). Next owner is the technical reviewer for comparison to authorized survey instructions and field evidence on a different layout. No private runtime integration or release.

### Drawing Feature Recognition

The next milestone inventories drawing evidence for review. Run the synthetic suite above. For a separate, authorized local PDF, install the test requirements, change to `skills/canada-lands-plan-agent` and run the following command. Keep its output private.

```sh
python -m engine.drawing_features /local/path/to/plan.pdf --ocr
```

The optional flag invokes local Tesseract with English data for sheets lacking native text. Omit it for native PDF tests. Output coordinates use PDF points from the top left. Text boxes can cover a whole block. Read the mode and notes on every page. Textless scans can also produce the limited pipeline associations below. Rotated pages, obscured geometry, unrecognised symbols and ambiguous associations need manual review.

- Test small, dimensioned rectangular activities against heavier convex neighbours. Treat hatching, apparent edge contact and repeated views as drawing cues only. Retain both views. Never aggregate areas by view.
- Check selected ticked dividers, control circles, nested rings and gabled residence symbols against the source and legend. A ring centre alone cannot identify a well. Labels and table rows are separate from geometry. A record number does not trace a corridor or establish an interest.
- The local reader leaves the formal review status unresolved. It cannot establish completeness, survey compliance or the need for an IA table.

Next owner is the technical reviewer. Validate shared edges, competing leaders, scanned symbols and route continuity against independent examples before extending coverage. Check dependency licensing and runtime isolation before distribution. No installed runtime changes.

#### Whole-sheet scan search

With the OCR option, an unrotated textless sheet containing a recognized pipeline width caption automatically runs the search. No plan number, crop, expected coordinate, upstream markup or answer list is supplied. The reader samples straight strokes on two axes, checks opposed arrowheads and their shafts, and associates one caption and one registry row per pair. Expect false negatives on dashed, faint, irregular, occluded or tightly packed linework. Blank, weak and competing references stay unresolved.

- Read `scan_review.links` for candidate references, arrow tips, shaft ends, caption boxes and the two measured strokes in PDF points. A width label identifies printed text only. No ground scale is inferred.
- Each `junctions` entry needs two adjoining, similarly spaced strips with two visible end strokes meeting at a common point. The current detector follows sides toward increasing page x or y on the dominant axis. The two `end_links` index the dimension pairs for consecutive end strokes. `nearby_links` only indicates proximity. `sides_at_corner` additionally checks lateral alignment and continuous local ink at the middle vertex. Do not join or transfer interests between links.
- Check heavier linework first. The experimental weight cue requires 1.6 times the local median side thickness at most sampled positions. If it is absent, look for aligned solid marks, post labels and a printed bearing with distance on each extension. This fallback currently supports compact marks and legible single-row course annotations. Review bearing basis, endpoints, intervening features and conflicts manually. Numerical cutoffs describe this detector only.
- Read a complete numeric plan row. The supported subset includes contiguous CLSR digits and either contiguous LTO digits or three digits followed by a space and four digits. Keep leading zeros. Split CLSR numbers, dashed LTO numbers, competing references and other unsupported rows need manual review. They cannot supply a partial number to a strip. Confirm every reference against the scan. A scan match cannot establish a surveyed boundary. No supported evidence means the end stays unresolved, even when the drawn corner is clear.

Next owner is the technical reviewer for different orientations, independent sheets, alternate leaders, flanking control and ambiguous crossings. The synthetic suite includes shifted geometry, exchanged references, absent arrows and unmatched control. Keep real tests private.

#### Three-arm junctions and direct labels

Add the optional local search for scanned, unrotated sheets with straight paired edges. It can run without horizontal width captions. Use both flags to compare with existing arrow results.

```sh
python -m engine.drawing_features /local/path/to/plan.pdf --ocr --junctions
```

- Inspect each `network_review.views` entry separately. Three similarly spaced pairs suggest a junction. The three intersections are drawing candidates. Check `off_corner_tips_pt` for interruptions or lines extending across the join. Never snap a boundary to a computed corner. A main view and its enlargement can depict the same site.
- A separate strip needs two heavier sides, a closing stroke and no strong continuation through its proposed end. Conflicting end candidates defer. A centred decimal needs matching local OCR readings at two scales. It remains a text candidate. Neither a width nor a displaced tie supplies a missing end distance.
- The reader deskews local windows around sufficiently separated sides. It looks for an inline metric R/W width and a unique aligned bearing and distance. Check raw readings and their centres on the original. Nearby plan references remain unassigned. An optional `arrow_link` indexes an existing link in `scan_review.links` only when both edges match uniquely. A nearby middle corner is a proximity check only.
- Tight spacing, poor resolution, curves, lettering across a line, split courses and crossings can defeat these screens. Check `ocr_incomplete`, page notes and unresolved evidence. The reader cannot decide that two surveys share the same bearing basis, assign rights or verify the entire route.

Next owner is the technical reviewer for a different site with similar ink, split bearings, unrelated leader ties and competing numbers. Keep source evidence and actual case outputs private. The development branch remains separate from the installed runtime.

#### Selected scan window

The separate `engine.strip_ends.inspect_strip_ends(image)` prototype accepts a Pillow grayscale or RGB crop of the original scan. Use an unmarked window 80 to 1600 pixels per side, with the three near-parallel edges of two equal-width strips entering from the left. The first quarter must show the approach clearly. Include room beyond the junction. This helper is manual to invoke and is separate from whole-sheet OCR.

The test looks for continuous strokes past crossings and two drawn ends meeting at one vertex. It permits different end angles. It defers competing approaches, absent end strokes and visible continuation. Check for false matches from other linework and nearby symbols. Returned corners are image pixels from the top left. Labels, record identity, survey status, bearings and distances require separate evidence. Neither a visually common corner nor a line ending establishes legal termination. Keep the output private and check new layouts before expanding coverage.
