# Phase 00 — Repository, Environment, and Dataset Audit

**Mode:** READ-ONLY. No application code changes, dependency installation, data mutation, training, or model download.

## Read
- `AGENTS.md`
- `TCA_QA_KNOWLEDGE.md`
- `PRD.md`
- `ARCHITECTURE.md`
- `IMPLEMENTATION_ROADMAP.md`
- `DATASET_AUDIT_PLAN.md`
- `STATUS.md`

## Tasks
1. Map the current repository and Git state.
2. Locate the exact TimeQA archive and inspect it without modifying it.
3. Inspect README/LICENSE, all dataset files, `Process.ipynb`, `relations.json`, BigBird/FiD scripts and configs.
4. Confirm raw serialization format per file; do not infer from extensions.
5. Recompute all dataset statistics and data-quality findings required by `DATASET_AUDIT_PLAN.md`.
6. Validate answer offsets against source text and determine exact inclusive/exclusive convention.
7. Inspect temporal annotation semantics and relation metadata semantics.
8. Identify cross-split overlap and leakage risks.
9. Inspect OS, Python, CPU/RAM/GPU/CUDA and available package tooling.
10. Assess whether old BigBird/FiD environments can be isolated or should only be reference implementations.
11. Recommend the smallest viable Python stack and baseline model, with resource and compatibility trade-offs.
12. Report unknowns and ask the owner only for decisions that cannot be inferred.

## Deliverables
- Dataset audit report and reproducible scripts/commands.
- Repository map.
- Environment/resource report.
- Data schema observations and examples.
- Leakage/data-quality risk register.
- Proposed implementation stack and model strategy.
- Updated `STATUS.md` with Phase 01 recommendation.

## Forbidden
- Do not install packages.
- Do not edit source files.
- Do not rename/move/delete raw files.
- Do not start training or download model weights.
- Do not begin Phase 01 automatically.

## Acceptance
All deliverables above are present; reported numbers are reproducible; uncertainty is explicit; raw data remains unchanged. Stop and request owner review.
