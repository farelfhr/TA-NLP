# TCA-QA Implementation Roadmap

**Execution rule:** one phase per Codex execution loop; phase gates require human review before proceeding when scope/architecture decisions are involved.

| Phase | Name | Depends on | Status |
|---|---|---|---|
| 00 | Repository, environment, and dataset audit | None | NOT STARTED |
| 01 | Project foundation and reproducible tooling | 00 approval | NOT STARTED |
| 02 | Dataset ingestion and canonical data pipeline | 01 | NOT STARTED |
| 03 | Standard QA baseline and baseline metrics | 02 | NOT STARTED |
| 04 | Temporal extraction and normalization | 02 | NOT STARTED |
| 05 | Deterministic temporal reasoning engine | 04 | NOT STARTED |
| 06 | Evidence and consistency verification | 03, 05 | NOT STARTED |
| 07 | Answerability and evidence-based abstention | 03, 05, 06 | NOT STARTED |
| 08 | End-to-end pipeline and CLI/demo | 03–07 | NOT STARTED |
| 09 | Evaluation, ablation, robustness, and analysis | 08 | NOT STARTED |
| 10 | Final documentation, reproducibility, and handoff | 09 | NOT STARTED |

## Phase 00 — Repository, environment, and dataset audit

**Goal:** understand the actual workspace, archive, raw data, baseline code, environment, and resource limits before choosing implementation dependencies.

Tasks:
- Inspect Git status and repository structure.
- Locate the TimeQA archive and verify its integrity.
- Inspect README, LICENSE, dataset files, `Process.ipynb`, `relations.json`, BigBird and FiD code/configs.
- Determine raw serialization (JSON array, JSONL, gzip JSONL, etc.) per file.
- Recompute counts, split composition, unique IDs, duplicates, answerability encodings, multiple answers, span validity, temporal annotation structure, interval anomalies, and relation metadata.
- Inspect environment: OS, Python, available CPU/RAM/GPU/CUDA, package manager.
- Identify legacy dependency constraints and decide whether baselines should be isolated.
- Recommend a minimal stack and data storage policy.
- Produce `reports/dataset_audit/` artifacts and update this plan only after review.

Deliverables:
- Repository map.
- Dataset audit report with reproducible scripts/commands.
- Schema observations and sample records.
- Data-quality/leakage risk register.
- Environment/resource report.
- Proposed stack with trade-offs.
- Explicit unresolved questions.

Acceptance:
- Every reported dataset count can be reproduced.
- Raw file formats are confirmed, not guessed.
- Raw archive remains unchanged.
- Test/train leakage risks are documented.
- No application code or dependency changes are made in this phase.

Gate: project owner reviews audit and approves stack/architecture changes.

## Phase 01 — Project foundation and reproducible tooling

Goal: create a clean, testable Python project structure based on Phase 00 decisions.

Tasks:
- Initialize packaging/configuration.
- Add formatting/lint/type-check/test tooling as appropriate.
- Create module skeleton and CLI entry point.
- Add configuration management and structured logging.
- Add `.gitignore` for raw datasets, checkpoints, caches, generated artifacts.
- Add smoke test and environment documentation.
- Add CI only if repository platform and project needs justify it.

Acceptance:
- Fresh environment setup documented.
- Package imports successfully.
- CLI help works.
- Unit test runner works without downloading a model.
- Lint/format checks work.
- No raw data or secrets are tracked.

## Phase 02 — Dataset ingestion and canonical data pipeline

Goal: turn TimeQA source files into validated canonical examples without losing provenance.

Tasks:
- Implement format-specific loaders based on audit.
- Implement canonical normalization adapter.
- Preserve original IDs, split, source variant, raw file/record provenance.
- Normalize answer targets; represent unanswerable cases explicitly.
- Normalize answer spans after confirming offset conventions.
- Add validation report and deterministic processed output.
- Add train/dev/test isolation checks.

Acceptance:
- Every source record is either normalized or reported with a structured validation error; no silent dropping.
- Canonical schema validation passes.
- Raw-to-normalized traceability is retained.
- Repeated runs produce equivalent normalized output.
- Split boundaries and data counts are tested.

## Phase 03 — Standard QA baseline and baseline metrics

Goal: establish a working answer extraction baseline and trustworthy initial metrics.

Tasks:
- Select a baseline after considering context length, hardware, dependency compatibility, and model licensing.
- Implement inference/evaluation interface.
- Handle long contexts with documented chunking/windowing if needed.
- Evaluate on development data; use test only for a final frozen baseline.
- Record model ID/revision, tokenizer, config, seed, preprocessing, and metrics.
- Include answerable/unanswerable handling where baseline supports it.

Acceptance:
- Baseline runs reproducibly on a small fixture and a representative evaluation sample.
- EM/F1 and answerability breakdown are reported.
- Limitations (long context, truncation, model download, hardware) are documented.
- No test-set tuning.

## Phase 04 — Temporal extraction and normalization

Goal: parse temporal constraints from questions and temporal expressions associated with evidence.

Tasks:
- Implement supported operators from audited TimeQA examples.
- Preserve raw text, granularity, approximation, open/unknown endpoints.
- Add parser confidence/status.
- Add adversarial and boundary fixtures.
- Compare custom parser with an available temporal tagger if useful.

Acceptance:
- Precision/recall/F1 reported on available gold temporal annotations or manually reviewed sample.
- Unsupported/ambiguous expressions return unresolved status, not fabricated dates.
- Tests cover year/month and open/approximate forms present in scope.

## Phase 05 — Deterministic temporal reasoning engine

Goal: implement interval semantics independent of any neural model.

Tasks:
- Define canonical interval endpoint convention and document it.
- Implement point, range, before, after, during, overlap, open endpoints, unknown endpoints.
- Implement relevant Allen interval relations where useful.
- Preserve precision and partial-coverage status.
- Add property-based or table-driven tests.

Acceptance:
- All interval unit tests pass.
- Boundary semantics are explicit.
- Unknown is distinct from false/no-match.
- Engine is deterministic and model-independent.

## Phase 06 — Evidence and consistency verification

Goal: verify candidate answers against evidence and related temporal facts.

Tasks:
- Build temporal evidence records from extracted spans and time expressions.
- Verify subject/relation/object linkage.
- Verify answer span support.
- Group related facts where appropriate.
- Use relation metadata only after its meaning is audited.
- Detect incompatible overlapping facts while supporting legitimate multi-valued relations.
- Return structured verification statuses.

Acceptance:
- Positive, negative, overlap, legitimate-change, and multi-answer fixtures pass.
- No contradiction is raised solely because answer strings differ.
- Every verification result points to evidence/provenance.

## Phase 07 — Answerability and evidence-based abstention

Goal: decide whether the document supports an answer for the requested temporal constraint.

Tasks:
- Define answerability labels and derive them from audited gold data.
- Implement transparent initial rules/baseline classifier.
- Calibrate thresholds on dev only.
- Combine evidence support, temporal match, conflict status, and confidence.
- Implement reason codes and abstention explanation.
- Measure coverage-risk.

Acceptance:
- Missing-time evidence triggers abstention.
- Out-of-interval facts cannot be returned as valid answers.
- Ambiguous/conflicting/too-coarse cases follow documented policy.
- Report precision/recall/F1, coverage, selective risk, and risk-coverage curve.

## Phase 08 — End-to-end pipeline and CLI/demo

Goal: integrate all modules into one reproducible user workflow.

Tasks:
- Expose a service/pipeline API.
- Add CLI command to ask a question about one document.
- Return structured JSON and readable text.
- Add a small demo fixture.
- Optional lightweight UI only after core CLI and tests are stable.

Acceptance:
- One command runs an end-to-end example.
- Answer and abstention paths both work.
- Evidence and temporal checks are visible.
- Errors are actionable.
- No external retrieval occurs.

## Phase 09 — Evaluation, ablation, robustness, and analysis

Goal: demonstrate that temporal and abstention modules contribute measurable value.

Tasks:
- Compare standard QA, temporal QA, and full TCA-QA.
- Run ablations without temporal reasoning, consistency, answerability, and abstention.
- Evaluate Easy/Hard and human paraphrases with overlap caveats.
- Build temporal counterfactual, boundary, missing-evidence, conflict, multiple-answer, and granularity tests.
- Report subgroup performance by temporal operator and relation.
- Freeze thresholds before test evaluation.

Acceptance:
- Results are reproducible and split-safe.
- Report includes EM/F1, temporal metrics, consistency metrics, answerability metrics, coverage, selective risk, and limitations.
- Ablations clearly identify component contributions.
- Synthetic tests are labeled separately from original benchmark results.

## Phase 10 — Final documentation and handoff

Goal: package a reproducible academic/demo deliverable.

Tasks:
- Finalize setup and usage docs.
- Document dataset provenance/license and model requirements.
- Record experiments, configurations, metrics, limitations, and known issues.
- Add screenshots/demo examples if a UI exists.
- Verify clean setup from documented instructions.
- Update all status/decision/build logs.

Acceptance:
- A new collaborator can install, run tests, run demo, and reproduce reported evaluation steps.
- Project-level Definition of Done passes.
- No unresolved critical blocker is hidden.
