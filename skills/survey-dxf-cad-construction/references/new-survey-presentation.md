# New survey presentation in a combined drawing
Layer names, colours and lineweights come from the project's drafting standard; the rules below are independent of naming.

- Keep the new right of way on its own layer, separate from existing registered plans; give all existing rights of way one common colour so the new work stands out.
- An emphasis overlay of the new boundary (heavier lineweight, drawn above the outline) is held back a fixed distance from every pin on the evidence side so the pin symbols stay clear, and runs continuously along the opposite limit. Ends are held back only at the pin end. Courses shorter than twice the hold-back get no overlay.
- Distinguish placed boundary pins from found evidence by symbol (for example a square with diagonals for placed, a solid circle for found). Mask the inside of placed-pin symbols (wipeout) so linework does not show through, and set draw order so every pin symbol is on top.
- Generated entities carry an application tag so a rerun removes and replaces only its own work; untagged user entities are never deleted.
- Write a new output file from the accepted base drawing; never edit the base in place. Save atomically and reopen before replacing.
- When several earlier steps each drew a partial copy (one plan, its label, evidence symbols), the finishing step removes those tagged copies and redraws everything together, so nothing appears twice.
