# Survey & CAD Skills - Status
Last worked on: 2026-12-24

## What this app does (one sentence)
A library of survey and CAD skills for Claude (and a ChatGPT plugin build), including the Crown plan agent that reviews Crown disposition plan PDFs.

## Where we are
- Crown plan agent now runs on pymupdf-lite 2.3 (PR #47, Dec 24).
- Its full local test set passes on 2.3: 1071 tests ran, 0 failed (11 skipped), plus the self-check, the error-finding benchmark and the ChatGPT plugin build.
- Tests build invented sample plan PDFs, run the real review on them, and check the findings; three sample builders also check that the same drawing comes out byte-for-byte the same every run.
- GitHub Actions free minutes are used up until Jan 1, so tests are run locally and commits use [skip ci].
- 21 older branches still show commits that are not on main; nobody has sorted them yet.

## Next step (for Claude)
- Sort the 21 older branches: find which are already in main and which still hold real work, then ask Darren.

## YOUR TURN, Darren
- Nothing.

## Waiting to be merged
- Nothing from Claude.

## Restore points
- 2026-12-24: before PR #47 (pymupdf-lite 2.2 to 2.3, plus sample PDFs kept repeatable on 2.3) main was e20aaf2.

## Log
- 2026-12-24: tested PR #47 locally; 8 tests failed because pymupdf-lite 2.3 gives each inserted picture and embedded page a clock-and-random name, so sample PDFs changed every run. Added tests/fixed_pdf_names.py so the three sample builders use numbered names (test code only; the review engine is unchanged). Full set passes on 2.3; the changed tests also pass on 2.2. Merged on Darren's yes.
  Pushed forward: Crown plan agent is on the current PDF library with every test green.
