#!/usr/bin/env bash
# Pre-commit / local hook: fail if work documents or private patterns are present.
set -euo pipefail
root="$(git rev-parse --show-toplevel 2>/dev/null || dirname "$(dirname "$(readlink -f "$0")")")"
cd "$root"
exec python3 .github/scripts/check_skills.py
