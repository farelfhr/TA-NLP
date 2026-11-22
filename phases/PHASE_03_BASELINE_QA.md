# Phase 03 — Standard QA Baseline

**Prerequisite:** Phase 02 complete.

## Goal
Establish a simple, reproducible QA baseline before adding temporal verification.

## Tasks
- Select model using Phase 00 resource/compatibility report.
- Prefer a baseline that can be evaluated without an expensive training run.
- Implement model loading/inference behind a stable interface.
- Handle long contexts using documented chunking/windowing.
- Implement EM/F1 and answerability reporting.
- Record model ID/revision, tokenizer, configs, seed, and preprocessing.
- Run a small smoke evaluation, then dev evaluation.
- Freeze baseline configuration before final test evaluation.

## Acceptance
- Baseline inference works on a small fixture.
- Metrics are reproducible.
- Long-context limitations are explicit.
- Test split is not used for tuning.
- Model download/training is not required for unit tests.
