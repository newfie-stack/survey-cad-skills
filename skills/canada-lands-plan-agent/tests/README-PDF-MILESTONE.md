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
