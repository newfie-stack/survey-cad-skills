# Contributing

Only submit independently authored, general-purpose, redistributable survey and CAD methods.

Do not submit employer-specific procedures, client documents, actual registered-plan scans, private coordinates, proprietary blocks, credentials, job identifiers, or third-party copyrighted text without permission.

Work documents must never be made public. Office standards, client or job files, real legal land descriptions, plan or job numbers, and credentials belong in private repositories only. This repository is public and is only for proven, general-purpose survey tools.

Use synthetic test fixtures with expected numeric outcomes. Record source authority, bearing basis, units, feature/endpoint identities and uncertainty. Distinguish conceptual guidance from independently tested algorithms. All contributions require a confidentiality and attribution review.

Before you push, run `python3 .github/scripts/check_skills.py` (or install the hook with `pre-commit install`, or `ln -s ../../scripts/check-work-docs.sh .git/hooks/pre-commit`). CI runs the same check on every pull request. Synthetic exceptions go in `.github/privacy-allowlist.txt`.
