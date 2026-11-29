---
name: code-review
description: Use when reviewing a code change, pull request or patch for correctness, security, regression risk and release readiness, backed by evidence rather than claimed test counts.
version: 1.0.0
---
# Code Review

Identify the requested change, baseline behavior, affected call paths, contracts, dependencies and expected invariants. Inspect changed code and relevant callers before recommending acceptance. Check security boundaries, input validation, concurrency, error handling, deterministic calculations, backwards compatibility, tests and release artifacts. Prefer minimal changes that preserve working behavior. Reproduce defects with the smallest safe test; distinguish tests actually run from proposed tests. Report findings by severity with exact location, impact, reproduction evidence and smallest corrective action. Do not approve a change based solely on passing smoke tests or claimed test counts. Treat merge/deployment as separate authorization decisions.
