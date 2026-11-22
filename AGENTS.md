# AGENTS.md — TCA-QA

## Mission
Build Temporal Consistency-Aware Question Answering (TCA-QA): English, single-document QA using a hybrid neuro-symbolic architecture. The system must verify that answers are supported by evidence valid for the requested time and abstain when temporal/evidence support is insufficient.

## Read first
Before any non-trivial task, read:
1. `TCA_QA_KNOWLEDGE.md`
2. `PRD.md`
3. `ARCHITECTURE.md`
4. `IMPLEMENTATION_ROADMAP.md`
5. `STATUS.md`
6. The relevant phase brief under `phases/`
7. `DATA_CONTRACTS.md` when touching data/model boundaries
8. `EVALUATION_PLAN.md` when touching training/evaluation

Use the live repository and audited dataset as the source of truth. Earlier conversational summaries are not a substitute for inspecting raw files.

## Non-negotiable project decisions
- Initial scope is single-document QA; no open-web or multi-document retrieval in the MVP.
- Initial language is English.
- Use a hybrid neuro-symbolic design: neural NLP for language/evidence extraction; deterministic code for interval logic and verification.
- Do not claim the system knows the latest real-world state. The MVP reasons over valid time supported by the supplied document.
- Preserve temporal granularity and uncertainty. Never invent missing dates or extend facts beyond evidence.
- `from` and `end` in the reported TimeQA QA record are answer-span offsets, not temporal interval boundaries. Verify exact offset semantics before conversion.
- Multiple answers may be valid. Do not flag answer changes as conflicts without checking time and relation semantics.
- Test data must never be used for training or threshold tuning.

## Execution rules
- Work one approved phase/task at a time. Use `/plan` for substantial multi-step tasks.
- Start with read-only discovery. Before writing, summarize scope, files to change, assumptions, risks, and validation commands.
- Keep diffs small and aligned with one acceptance objective. Do not perform unrelated refactors.
- Use TDD for deterministic logic: add/adjust a failing test, implement the smallest correct change, then refactor.
- Run targeted tests after each change and the phase validation suite before marking a phase complete.
- If validation fails, fix or explicitly report the blocker before moving to another phase.
- Do not install large ML dependencies, download model weights, change CUDA/PyTorch stacks, or make external network writes without explaining the need and obtaining approval.
- Do not commit, push, deploy, publish, or alter external resources unless explicitly requested.
- Never place API keys, credentials, private tokens, or large model checkpoints in source control.
- Keep raw dataset files immutable and out of version control by default. Preserve license and attribution.
- Do not silently change the PRD, canonical schemas, scope, or accepted decisions. Record proposed changes in `DECISIONS.md` for owner approval.

## Engineering quality
- Prefer simple, typed, testable Python components and deterministic interfaces.
- Keep data loading, NLP inference, interval reasoning, decision policy, and presentation separate.
- Make random seeds, model identifiers/revisions, preprocessing versions, and evaluation configuration reproducible.
- Do not require model downloads for ordinary unit tests.
- Every answer returned by the system must be traceable to evidence spans and a temporal verification result.
- Every abstention should include a machine-readable reason code and a human-readable explanation.
- Report coverage together with selective risk; abstaining on every question is not success.

## Completion and handoff
Before closing a task:
1. Run relevant tests and record exact commands/results.
2. Run formatting/lint/type checks available in the repository.
3. Run `git diff --check` when Git is available.
4. Update `STATUS.md`, `BUILD_LOG.md`, and `DECISIONS.md` if applicable.
5. State files changed, behavior added, tests run, results, limitations, and the single next recommended task.
6. Mark the phase `DONE` only when its acceptance criteria and `DEFINITION_OF_DONE.md` gate are met.

## Subagents
Use subagents only for independent work that materially improves speed or quality (e.g. dataset audit, literature/API research, read-only review). Keep concurrency low (normally no more than two). The main agent is the only integration owner. Avoid multiple agents editing the same files. A subagent's “do not edit” instruction is not a security boundary; use the parent session's sandbox/approval settings for actual permission control.
