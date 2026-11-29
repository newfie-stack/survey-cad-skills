# Collision-aware label placement

Place all labels after all linework exists, in one pass. Values below are a working default profile; use the project's drafting standard where one is supplied.

## Stacks along a line
- **Bearing/distance:** two lines, distance nearest the line, bearing outside it.
- **R/W label:** three lines — plan reference, width line (`15 P/L R/W`), `(OPERATOR)` — with the operator **farthest** from the right of way.
- Text runs parallel to its course and is rotated to read left-to-right or bottom-to-top (never upside down). Because rotation can flip, set the line order from geometry, not from a fixed template: if the text's "up" vector points away from the line, write the stack far-to-near from the top; otherwise near-to-far.
- Clear gap between the line and the nearest text line (default 3.8 m at 1:5000), text height 9.5, Arial, black.

## Candidate positions and scoring
For each label try positions along the course (fractions 0.5, 0.45, 0.55 … 0.16, 0.84) and, for R/W labels, both outsides (beside the held limit, or beyond the opposite limit plus the width). Score each oriented text box:
- length of every other line inside the box (×10 for R/W boundary layers);
- +400 per existing text box overlapped (plus overlap area);
- +2000 per already placed label overlapped;
- a small penalty for distance from mid-course.
Keep the lowest score. A course shorter than its text may slide beyond its ends. Report labels that still clash (score ≥ 400) instead of hiding them.

Place fixed-position stacks (bearing/distance) first, then flexible R/W labels, then monument stacks, then quarter blocks (most flexible, searched over the whole quarter).

## Section and road monuments
Label only section/quarter corners and road pins on the plan; keep other evidence descriptions on a hidden layer. Stack survey-plan style (`Fd.I.` / `N.E. 14` / `Mk'd XIV`), horizontal, justified toward the symbol (left-justified when right of it, right-justified when left of it, centred above or below), with the same clear gap from the symbol edge.

## Quarter blocks
Location on two lines (`N.E.1/4 SEC.12` / `TWP.50 RGE.20 W.4M.`), then `AREA REQUIRED`, then landowners joined with `&`. Left-justified, searched over a grid inside the quarter for the clearest spot.

## Text box estimate
Width ≈ 0.68 × height × characters (Arial capitals and digits); height = first line + (lines − 1) × line spacing. Account for the MTEXT attachment point and inline height codes when measuring existing text. Preview renderers without Arial draw wider text; verify spacing in the target CAD.
