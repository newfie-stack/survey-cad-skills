# Job facts from the job's own documents

Every value is recorded with its source. An explicit settings file always wins over a derived value.

| Value | Source | Rule |
|---|---|---|
| Client / operator | Field-notes title page (`Client`) | Match the short client name to the full operator name on the registered plans in the drawing (first words equal); otherwise use the client as written. |
| Job reference, parts | Field-notes `Job No.` and job description | Drop trailing part suffixes (`-P1-P2`) for the reference; parse `P<n> - SURVEY A PIPELINE FROM a TO b`. |
| Landowners | Land title certificates | Short legal `M;RR;TTT;SS;QQ` gives the quarter(s); owners are the names after `OWNERS` until the address (`BOTH OF`, `OF`, `BOX`, `AS JOINT ...`). A title whose description begins "ALL THAT PORTION OF THE ... QUARTER" is a portion title: report it, prefer the whole-quarter title for the owner block. Name spellings that differ between titles are reported, not corrected. |
| Combined scale factor | Pin coordinates and elevations | Transverse Mercator point scale `k = k0 (1 + x²/2R² + x⁴/24R⁴)`, `x = (E − FE)/k0`, `R = √(M·N)` (GRS80) at the site latitude; elevation factor `R/(R + h)` with `h` ellipsoidal (orthometric + geoid separation). State the value; a GNSS-processed project factor overrides it. |

## Reading fillable forms
Field-note templates are often fillable PDFs: read the form field values (AcroForm `/T` name, `/V` value, walking `/Kids`) before page text, which may not contain the filled values. Fall back to page text for non-form documents. Scanned images (TIFF) have no text layer: store and report them as unread rather than guessing.

## Safety
Limit file size and count, ignore symbolic links, skip unreadable documents and report every document that was not read.
