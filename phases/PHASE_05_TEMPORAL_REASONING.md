# Phase 05 — Temporal Reasoning Engine

**Prerequisite:** Phase 04 complete and interval semantics approved.

## Goal
Implement deterministic comparison between query constraints and evidence validity intervals.

## Tasks
- Finalize endpoint and granularity policy in `DECISIONS.md`.
- Implement point/range/before/after/during/overlap matching.
- Handle open/unknown/approximate intervals.
- Implement relevant Allen interval relations.
- Return MATCH/PARTIAL/NO_MATCH/UNKNOWN with explanation.
- Add table-driven and property-based tests where useful.

## Acceptance
- 100% of agreed deterministic interval fixtures pass.
- Unknown is not conflated with false/no-match.
- Endpoint semantics are documented.
- No dependency on an LLM/model for interval comparisons.
