# Appendix — Copy-Ready Codex Prompts

Use these prompts in the TCA-QA repository. The project files are the source of truth; prompts should reference them instead of duplicating the entire specification.

## Prompt 00 — Bootstrap and read-only audit (RUN FIRST)

```text
You are the lead engineering agent for TCA-QA.

Read AGENTS.md, TCA_QA_KNOWLEDGE.md, PRD.md, ARCHITECTURE.md,
IMPLEMENTATION_ROADMAP.md, DATASET_AUDIT_PLAN.md, STATUS.md, and the
Phase 00 brief.

We have agreed to build an English, single-document QA system using a
hybrid neuro-symbolic approach. Do not change this scope.

TASK: execute Phase 00 only, in READ-ONLY mode.

Inspect the live repository, Git state, actual TimeQA archive, README/LICENSE,
dataset serialization and schemas, Process.ipynb, relations.json, BigBird/FiD
baselines, and the available Python/CPU/RAM/GPU/CUDA environment.

Recompute dataset facts rather than copying old summaries. Verify exact source
offset semantics, answerability/multiple-answer conventions, temporal interval
annotations, split overlaps/leakage, and relation metadata semantics.

Do not install packages, edit source files, move/delete data, download models,
train, or begin Phase 01.

Use at most two read-only subagents if available and useful:
- dataset_auditor: dataset inventory/schema/quality/leakage
- nlp_researcher: baseline/model/library compatibility and resource-aware options

Before finishing, provide:
1. Repository and environment map.
2. Reproducible dataset audit findings with exact commands/scripts.
3. Confirmed raw schemas and serialization.
4. Data-quality and leakage risks.
5. Baseline/model/dependency recommendations with trade-offs.
6. Unresolved decisions requiring owner approval.
7. Proposed Phase 01 task list.

Update STATUS.md and BUILD_LOG.md only if the read-only audit artifacts are
being recorded as approved documentation changes. Do not start implementation.
Stop and wait for owner review.
```

## Prompt 01 — Prepare one approved phase

```text
Read AGENTS.md, STATUS.md, the relevant PRD/architecture/contracts, the current
decision log, the matching phase brief under phases/, and the latest BUILD_LOG.md.

We are executing Phase [NN] only. First perform read-only preflight:
- summarize current repository state;
- identify phase prerequisites and prior deliverables;
- list exact files likely to change;
- list assumptions, risks, and dependencies;
- list validation commands;
- identify any conflict with accepted decisions.

Use /plan for this multi-step task. Do not write files until the plan and
scope are clear. Ask only if blocked by an owner-level decision. Otherwise
follow the approved phase brief conservatively.

Do not begin the next phase automatically.
```

## Prompt 02 — Execute an approved phase (TDD)

```text
Execute Phase [NN] from phases/PHASE_[NN]_[NAME].md.

Follow AGENTS.md and CODEX_WORKFLOW.md. Treat PRD.md, DATA_CONTRACTS.md,
ARCHITECTURE.md, and DECISIONS.md as the contract.

Rules:
- Keep changes limited to this phase.
- Use a small vertical slice.
- For deterministic logic, follow red -> green -> refactor.
- Add tests before or alongside implementation.
- Keep model downloads/training out of ordinary unit tests.
- Preserve raw data and train/dev/test separation.
- Do not add dependencies or alter accepted schemas/semantics without approval.
- Do not commit, push, deploy, or perform external writes.

Run targeted tests after each meaningful change, then all phase-required
checks. If a check fails, diagnose and fix it before declaring completion.
Do not claim checks passed unless you ran them and observed the result.

At the end update STATUS.md and BUILD_LOG.md. Record decisions in DECISIONS.md.
Stop after this phase and recommend exactly one next task.
```

## Prompt 03 — Resume after a new Codex session

```text
Resume TCA-QA from the repository's durable project memory.

Read AGENTS.md, STATUS.md, the latest BUILD_LOG.md entry, DECISIONS.md,
the current phase brief, and only the relevant supporting docs.

Do not assume the previous session completed anything unless the status/log
and repository evidence confirm it. Inspect git status and current files.

Report:
1. current phase and verified completion state;
2. last completed acceptance criteria;
3. remaining tasks/blockers;
4. next recommended task.

Then execute only the next task if it is already approved and unblocked.
Otherwise provide the smallest required approval question. Do not repeat
completed work or start a later phase.
```

## Prompt 04 — Independent code review

```text
Act as a read-only senior reviewer for the current TCA-QA diff.

Read AGENTS.md, PRD.md, ARCHITECTURE.md, DATA_CONTRACTS.md, the relevant phase
brief, and DECISIONS.md. Inspect the actual diff and relevant tests.

Do not edit files. Prioritize:
- temporal correctness and endpoint semantics;
- evidence provenance and offset correctness;
- answerability/abstention false positives and false negatives;
- multi-answer and relation-cardinality mistakes;
- train/dev/test leakage;
- data corruption or silent record dropping;
- reproducibility and resource risks;
- missing tests and behavior regressions.

Report findings first, ordered by severity. For each finding provide file/line,
scenario, impact, and a suggested minimal fix. Separate confirmed defects from
questions or optional improvements. Do not make style-only comments unless
they hide a correctness issue.
```

## Prompt 05 — Fix review findings

```text
Review the findings from the previous code review. Confirm each finding against
the current code before changing anything.

Fix only confirmed, in-scope defects. Add a regression test for each defect.
Do not broaden the refactor or change product behavior beyond the approved
requirements. Run targeted tests and report which findings are fixed,
not reproducible, deferred, or blocked. Update status/build log.
```

## Prompt 06 — Phase closeout and handoff

```text
Close out Phase [NN] only.

Verify every acceptance criterion in its phase brief and the relevant
DEFINITION_OF_DONE.md section. Inspect the final diff. Run the required tests,
lint/format/type checks, and git diff --check where available.

Update:
- STATUS.md (phase status, evidence, next recommended task)
- BUILD_LOG.md (commands and observed results)
- DECISIONS.md (only material decisions)

Report:
1. phase status: DONE / BLOCKED;
2. files changed;
3. acceptance criteria and evidence;
4. exact commands and test results;
5. limitations/risks;
6. decisions requiring owner approval;
7. exactly one next recommended task.

Do not begin the next phase in this turn.
```

## Prompt 07 — Final project audit

```text
Perform a final read-only audit against DEFINITION_OF_DONE.md.

Do not make code changes during the audit. Verify the documented setup, tests,
CLI/demo paths, data provenance, split isolation, model/config reproducibility,
evidence traceability, temporal boundary behavior, conflict behavior,
abstention explanations, evaluation outputs, and known limitations.

For every DoD item mark PASS, FAIL, or NOT APPLICABLE and attach concrete
evidence (file, command, output, or test). Do not infer success from documentation
alone. List release blockers and recommend the smallest remediation plan.
```

## Prompt 08 — Continue with the recommended next task

```text
Read STATUS.md and the latest BUILD_LOG.md entry. Identify the single
"Next recommended task" already recorded there. Read its phase brief and all
relevant project contracts. Confirm prerequisites from repository evidence.

If it is unblocked and already approved, execute that task using the standard
TCA-QA workflow. If not, explain the precise blocker and ask only for the
approval/input needed. Do not choose a different phase or expand scope.
```

## Operating cadence

- First session: Prompt 00.
- After owner approves Phase 00: Prompt 01, then Prompt 02 for Phase 01.
- At the end of each phase: Prompt 04 if review is warranted, then Prompt 06.
- New session: Prompt 03 or Prompt 08.
- Final release: Prompt 07.
