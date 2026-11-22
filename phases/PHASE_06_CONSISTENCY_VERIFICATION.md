# Phase 06 — Evidence and Consistency Verification

**Prerequisites:** Phase 03 and Phase 05 complete.

## Goal
Verify that answer candidates are supported by evidence valid at the requested time and detect unresolved conflicts.

## Tasks
- Build Temporal Evidence Records.
- Check subject/relation/object support.
- Check evidence span provenance and answer text.
- Check query/fact interval compatibility.
- Group related facts by entity/relation when justified.
- Inspect relation metadata before applying cardinality constraints.
- Detect incompatible overlapping intervals.
- Preserve multiple valid answers.
- Return structured verification results.

## Acceptance
- Legitimate succession across non-overlapping periods passes.
- Valid multi-answer cases are not marked as conflict.
- Incompatible exclusive overlaps are flagged.
- Every finding includes evidence provenance.
- Tests cover positive, negative, unknown, and ambiguous cases.
