# Phase 02 — Dataset Ingestion and Canonical Data Pipeline

**Prerequisite:** Phase 01 complete.

## Goal
Load TimeQA formats and normalize them into canonical internal records with full provenance.

## Tasks
- Implement one loader per confirmed raw serialization format.
- Implement raw-to-canonical adapters.
- Validate required fields/types.
- Normalize answer targets and unanswerable labels.
- Convert source answer offsets to canonical zero-based, end-exclusive offsets after source semantics are confirmed.
- Preserve IDs, split, variant, source file, and raw record metadata.
- Write deterministic processed artifacts and audit summaries.
- Add split integrity checks.

## Acceptance
- No silent record dropping.
- Every invalid record has a structured validation report.
- Canonical records validate against schemas.
- Source-to-canonical traceability is preserved.
- Re-running normalization yields equivalent results.
- Unit/integration tests cover representative formats and edge cases.
