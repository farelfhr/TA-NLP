# Phase 01 — Project Foundation

**Prerequisite:** Phase 00 audit reviewed and stack approved.

## Goal
Create a minimal, maintainable, reproducible Python project foundation.

## Tasks
- Confirm final Python version and package manager from Phase 00.
- Create `pyproject.toml` and package layout.
- Add only approved runtime/dev dependencies.
- Add pytest, lint/format, and type-check configuration as appropriate.
- Add `.gitignore` for raw data, processed artifacts (policy-based), checkpoints, caches, logs, and secrets.
- Add config loading and structured logging.
- Add CLI entry point with `--help`.
- Add a minimal package smoke test.
- Document setup and validation commands.

## Acceptance
- Clean environment setup succeeds.
- Package imports.
- CLI help runs.
- Unit tests run without model downloads.
- Formatting/lint checks work.
- Raw dataset and secrets are not tracked.
- No unnecessary framework or UI dependencies are introduced.

## Stop condition
Do not begin dataset normalization until this foundation is reviewed and passes.
