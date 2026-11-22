# Phase 04 — Temporal Extraction and Normalization

**Prerequisite:** Phase 02 complete; canonical data contracts stable.

## Goal
Extract temporal constraints from questions and time expressions associated with evidence.

## Tasks
- Implement parser for audited TimeQA temporal forms.
- Preserve original expression and parser status.
- Normalize year/month/day/decade where supported.
- Represent approximate, open, unknown, and unresolved boundaries distinctly.
- Add parser confidence only if it is meaningful/calibratable.
- Evaluate against available gold annotation or manually reviewed sample.
- Add human paraphrase tests after overlap/label audit.

## Acceptance
- Operator-level extraction metrics are reported.
- Unparseable expressions remain unresolved, not guessed.
- Granularity is preserved.
- Boundary and ambiguous-expression fixtures pass.
