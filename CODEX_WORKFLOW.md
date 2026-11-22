# Codex Workflow — Efficient Agentic Development

## 1. Chosen methodology

Use a lightweight combination of:
- **Spec-Driven Development (SDD):** specify → plan → tasks → implement → converge.
- **Test-Driven Development (TDD):** red → green → refactor for deterministic logic and bug fixes.
- **Incremental delivery:** one small phase/task per execution loop.
- **Continuous verification:** run focused checks after each meaningful change.
- **Persistent project memory:** keep PRD, roadmap, status, decisions, and build log current.

This adapts the official Codex long-horizon workflow and GitHub Spec Kit, without requiring adoption of the full Spec Kit CLI.

## 2. Single-writer rule

The main Codex agent owns implementation and integration. Subagents are used only for independent tasks:
- dataset audit
- literature/API research
- read-only code review
- test coverage review

Do not have multiple agents edit the same files concurrently. Parallelize independent analysis, not shared implementation. Subagents consume additional tokens; use at most two concurrent subagents by default.

## 3. Persistent memory hierarchy

- `AGENTS.md`: short, always-on repository rules.
- `PRD.md`: product outcomes and requirements.
- `ARCHITECTURE.md`: module responsibilities and boundaries.
- `IMPLEMENTATION_ROADMAP.md`: milestone sequence and dependencies.
- `phases/`: detailed scope and acceptance criteria for one phase.
- `STATUS.md`: current phase, blockers, next action.
- `DECISIONS.md`: append material decisions and rationale.
- `BUILD_LOG.md`: append commands, tests, outputs, and phase closeouts.
- `TCA_QA_KNOWLEDGE.md`: project context and historical decisions.

Keep `AGENTS.md` concise. Codex documentation states project instructions have a default combined size limit of 32 KiB; put detailed specifications in linked docs rather than expanding always-loaded instructions.

## 4. Standard execution loop

For every phase:
1. Read relevant project docs and current status.
2. Inspect the live repository before assuming file paths or stack.
3. Run read-only preflight and summarize findings.
4. Use `/plan` for multi-step work; make the plan reviewable.
5. Identify files to change, non-goals, dependencies, risks, and validation commands.
6. Obtain owner approval where roadmap says a gate is required.
7. Implement the smallest vertical slice.
8. Add/run focused tests.
9. Run phase-level checks.
10. Review diff and inspect generated outputs.
11. Fix failures before proceeding.
12. Update status, build log, and decision log.
13. Stop after the selected phase and recommend exactly one next task.

## 5. TDD guidance for NLP/ML

Use TDD aggressively for deterministic parts:
- temporal normalization
- interval comparisons
- endpoint semantics
- evidence offset conversion
- relation-aware consistency rules
- decision policy
- data validation

For neural components:
- test preprocessing and tensor/input shapes independently
- use tiny deterministic fixtures and mocked model outputs for unit tests
- keep model-download/training tests opt-in
- run smoke inference with a small model only when available
- evaluate learned components on dev, never tune on test
- record model ID/revision, preprocessing, seeds, and config

## 6. Efficient subagent policy

Use two or fewer parallel agents only when tasks are independent and their outputs can be summarized:
- Phase 00: dataset auditor + NLP researcher can work in parallel.
- After an implementation phase: one code reviewer can inspect the diff.
- Test reviewer can inspect coverage if the review is independent.

Avoid spawning agents for tiny edits, serial tasks, or work that requires shared mutable files. Agent instructions such as “do not edit” are not a separate security boundary; sandbox and approval settings are inherited from the parent.

## 7. Context and token efficiency

- Read only the docs and code relevant to the current phase.
- Do not repeatedly dump entire datasets or notebook outputs into the conversation.
- Generate compact audit artifacts and summaries; inspect samples, not all raw rows in prompt context.
- Use scripts for counts/validation and write results to reports.
- Cache model downloads and processed datasets outside source control.
- Avoid reinstalling dependencies each phase.
- Do not run full model training for routine unit tests.
- Do not ask multiple agents to repeat the same audit.
- Reuse `STATUS.md` and build-log entries to resume.
- If context is compacted or a new session starts, read `STATUS.md`, last build-log entry, current phase brief, and relevant decision records.

## 8. Verification ladder

Use the smallest relevant checks first:
1. Unit tests for changed logic.
2. Integration tests for affected boundaries.
3. Dataset validation on a small sample, then full audit when required.
4. Smoke test for CLI/pipeline.
5. Full benchmark/evaluation only at designated milestones.

Do not claim a command passed unless it was actually run and its exit/result observed.

## 9. Change control

- Do not change scope, schemas, interval semantics, thresholds, model family, or dependencies silently.
- Propose material changes in `DECISIONS.md` with rationale, alternatives, impact, and approval status.
- Do not commit, push, deploy, publish, or modify external resources without explicit approval.
- Do not overwrite raw source data.
- Keep generated reports reproducible.

## 10. Required phase closeout

At the end of every phase, report:
- phase and status
- summary of implementation
- files changed
- commands run and observed results
- test/evaluation results
- unresolved risks/blockers
- decisions requiring owner input
- next recommended phase/task
