# Survey & CAD Skills

Open-source, general-purpose skills for survey evidence interpretation, cadastral reasoning, registered-plan reconstruction and deterministic CAD geometry.

## Skills

### Survey evidence & reconstruction
- [Survey Plan Evidence Interpretation](skills/survey-plan-evidence-interpretation/SKILL.md) — read bearings, monuments, line styles and control
- [Field Note Observation Extraction](skills/field-note-observation-extraction/SKILL.md) — field notes and point files into survey observations
- [Alberta Cadastral Reasoning](skills/alberta-cadastral-reasoning/SKILL.md) — ATS fabric, road allowances, corners
- [Survey Boundary Topology](skills/survey-boundary-topology/SKILL.md) — connections, sides and legal terminals
- [Registered Plan Reconstruction](skills/registered-plan-reconstruction/SKILL.md) — deterministic COGO from printed observations
- [Quarter Completeness & Encumbrance Research](skills/quarter-completeness-encumbrance/SKILL.md) — every plan and interest in a quarter accounted for

### Drafting & CAD
- [CAD Logo Inserts](skills/cad-logo-inserts/SKILL.md) — editable CAD artwork, crisp lettering geometry, and title-block verification.
- [Pipeline R/W Plan Body](skills/pipeline-rw-plan-body/SKILL.md) — new R/W from field pins, existing plans in registration order, areas, one-pass labels, missing-R/W check
- [Survey Evidence Plotting & Labeling](skills/survey-evidence-plotting-labeling/SKILL.md) — monument symbols and clash-free labels
- [Survey DXF & CAD Construction](skills/survey-dxf-cad-construction/SKILL.md) — validated DXF output
- [CAD/GIS Object Inspection](skills/cad-gis-object-inspection/SKILL.md) — inventory drawings before editing
- [Shapefile Validator](skills/shapefile-validator/SKILL.md) — components, CRS, topology

### Plan review & regulatory research
- [Crown Plan Agent](skills/crown-plan-agent/SKILL.md) — Alberta Crown/public-land plan review with an offline engine, revision comparison and an Octopus reconstruction handoff ([setup](skills/crown-plan-agent/engine/README.md))
- [Canada Lands Plan Agent](skills/canada-lands-plan-agent/SKILL.md) — separate Canada Lands and IOGC pre-checking reviewer for CLSR/LTO, existing interests, workspaces, and remediation/reclamation routes
- [AER OneStop Guide](skills/aer-onestop-guide/SKILL.md) — public-source regulatory research only

### Quality & review
- [Checking Station Review](skills/checking-station-review/SKILL.md) — independent deterministic checks before release

- [Code Review](skills/code-review/SKILL.md)
- [Drafting Agent Pressure Test](skills/drafting-agent-pressure-test/SKILL.md)
- [Interactive Artifact Review](skills/interactive-artifact-review/SKILL.md)
- [Skill Evaluation & Regression Testing](skills/skill-evaluation-regression/SKILL.md)
- [Counsel — General Decision Review](skills/counsel/SKILL.md) (general-purpose advisory skill)

Every pull request runs the [library checks](.github/workflows/library-checks.yml): skill front matter, relative links, and a work-document privacy scan (blocked job-file types, email addresses, phone numbers, real-looking coordinates, credentials, and optional private names held in the `PRIVATE_TERMS` repository secret). The same check is available as a [pre-commit hook](.pre-commit-config.yaml).

## Intended use
Most skills provide workflow guidance and synthetic regression specifications. Crown Plan Agent also includes an executable offline review engine and synthetic tests; its [setup guide](skills/crown-plan-agent/engine/README.md) explains installation. Reconstruction requires separately available, reviewed Octopus code, which is not bundled here. Verify control, bearing basis, source evidence, topology, closure, area and CAD outputs. Professional survey judgment and current regulatory requirements take precedence; the development preview does not establish production or regulatory acceptance.

## Privacy and contributions
Work documents must never be made public. No actual survey-plan files, client information, private coordinates, employer procedures or proprietary source materials are included. Do not contribute them. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Installation
This repository includes a Claude plugin manifest under `.claude-plugin/`. Consult your host's current plugin installation documentation. Individual `SKILL.md` files may also be used as standalone guidance where supported.

Crown Plan Agent also has a
[reproducible ChatGPT package](skills/crown-plan-agent/packaging/chatgpt/README.md)
built from the same skill instructions. The package supplies instructions and
supporting source; automated operations depend on the host's available tools.

Crown Plan Agent 0.6.0 includes an offline
[revision comparison command](skills/crown-plan-agent/engine/README.md#offline-revision-comparison-command)
for two explicitly ordered original PDFs. It creates private Markdown and JSON
evidence records under one common review basis. Text changes remain review
observations; visual checks, geometry and regulatory acceptance require
independent review. The optional PDF is a standard revised-plan review copy.

## License
Original repository contributions are MIT licensed. See [LICENSE](LICENSE).
Crown Plan Agent installs the official minimal PyMuPDF Lite runtime separately;
its PyMuPDF AGPL/commercial terms and any
external reconstruction provider's terms remain separate. See the skill's
[distribution notes](skills/crown-plan-agent/RELEASE_NOTES.md#distribution-boundary).
