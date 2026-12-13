# Canada Lands Plan Agent — pre-checking reviewer (development preview)

Read-only preliminary reviewer of completed or near-completed Canada Lands survey/land-interest plans focused first on **First Nation reserve oil-and-gas drawings administered by IOGC**. It complements Alberta's Crown Plan Agent; it does not use PLAR Table A2 as a default rule source.

This agent is **not a drafting agent**. It reviews a proposed plan before the organization's formal surveyor/drafting check, provides an evidence-based list of corrections, and never changes the submitted original or declares regulatory acceptance. Default outputs are a Pre-Checking Review Report with coverage, severity-ranked findings, and readiness for formal checking (not approval).

The official MyCLSS and IOGC plan-check lists are mapped by document type; each mandatory finding requires current source applicability and actual evidence. See the [official checklist coverage](references/official-checklist-coverage.md).

## Typical tasks
- Explain which CLSR and LTO numbers refer to which survey documents and flag unresolved agreement status.
- Review an existing wellsite, pipeline ROW, access road and road allowance without collapsing different rights into one boundary.
- Triage off-lease TWS for remediation: possible Surface Permit vs formal lease amendment, without claiming approval.
- Review IOGC Application Survey Plan vs CLSR survey plan vs temporary Surface Permit sketch.
- Check whether an Incidental Activities table applies and whether hectare totals are internally consistent.
- Review draft PDFs and CAD-derived exports for observable omissions with a citation-based issue register.
- Flag approvals and disturbance/clearing issues for the CLS, First Nation and IOGC to resolve.

## Use
Read [SKILL.md](SKILL.md), [sources](references/source-hierarchy.md), [route matrix](references/route-matrix.md) and [review checklist](references/review-checklist.md), and [official checklist coverage](references/official-checklist-coverage.md).

For optional **synthetic-only** CLI smoke tests from repository root:

```sh
python -m unittest discover -s skills/canada-lands-plan-agent/tests -v
```

For private offline JSON routing (no drawing parsing):

```sh
python skills/canada-lands-plan-agent/engine/triage.py /path/to/private-case.json
```

Example schema, with *fictional* information only:

```json
{
  "land_class": "first_nation_reserve",
  "iogc_confirmed": true,
  "purpose": "off_lease_remediation",
  "document_type": "surface_permit_sketch",
  "workspace_area": {
    "total_ha": "0.4800",
    "within_row_ha": "0.0600",
    "outside_row_ha": "0.4200"
  }
}
```

No external dependencies. Test values are synthetic bookkeeping quantities, **not a real site or a survey tolerance**. The helper only suggests a process and checks independently supplied area arithmetic; it cannot read plans, validate source currency or decide legal permissions.

**Not production accepted:** additional federal/region/First Nation scopes, parser automation, live official-source change detection and independent real-world validation remain future work. Do not upload confidential jobs to GitHub.

## Generated-PDF pre-check test milestone (research branch)

A separate, **bounded** PDF evidence-screening prototype is at [engine/pdf_precheck.py](engine/pdf_precheck.py). The [fictional PDF acceptance suite](tests/README-PDF-MILESTONE.md) builds two-page vector plans, checks a supplied independent source-plan PDF, tests deliberate label/IA/north-arrow errors, and measures precision and recall.

This is **not yet integrated into the private ChatGPT plugin**, is not a complete-plan acceptance check, and cannot substitute for a professional Canada Lands plan checker. The PDF checker requires individually verified review panels, confirmed rule applicability, and test-only dependencies; missing/ambiguous evidence stays REVIEW_REQUIRED. No real survey plans are committed.
