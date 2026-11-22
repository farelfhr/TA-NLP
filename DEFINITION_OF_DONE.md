# Definition of Done — TCA-QA

## 1. Task-level DoD

A coding task is done only when:
- Scope and acceptance criteria are satisfied.
- Implementation is limited to the approved task.
- Relevant unit/integration tests are added or updated.
- Relevant tests pass.
- Formatting/lint/type checks applicable to changed files pass.
- No secrets, raw data, or model checkpoints are accidentally added.
- Documentation/contracts are updated when behavior or interfaces change.
- `git diff --check` passes when Git is available.
- Codex reports exact commands and observed results.

## 2. Phase-level DoD

A phase is done only when:
- All phase acceptance criteria in its phase brief are satisfied.
- Deliverables exist and are reviewable.
- Required validation commands have been executed.
- Failures are fixed or explicitly recorded as blockers; no hidden failures.
- Status and build log are updated.
- Material decisions and unresolved questions are recorded.
- The project owner has approved any decision gate required by the roadmap.

## 3. Product-level DoD

The TCA-QA MVP is done only when:

### Data
- Raw TimeQA archive is preserved.
- Reproducible loaders and canonical normalization exist.
- Data validation and provenance are implemented.
- Split integrity and leakage risks are documented.
- Answer span offsets are verified and converted correctly.

### Temporal understanding
- Supported question temporal expressions are parsed.
- Evidence temporal expressions/annotations are represented.
- Granularity, approximation, open/unknown endpoints are preserved.
- Unresolved expressions do not receive fabricated dates.

### Reasoning and verification
- Interval semantics and endpoint policy are documented.
- Deterministic interval engine passes all unit tests.
- Candidate answers are checked against evidence and requested time.
- Legitimate temporal changes are not false conflicts.
- Multi-answer relations are handled appropriately.
- Conflicts are surfaced and not silently guessed away.

### Answerability and abstention
- Decision policy uses evidence and temporal checks, not only QA confidence.
- Unsupported periods trigger abstention according to policy.
- Abstention has a machine-readable reason and readable explanation.
- Coverage and selective risk are reported.

### Product
- End-to-end CLI/demo accepts one question and one document.
- Answer and abstention flows both work.
- Every answer is traceable to source evidence.
- No open-web or multi-document retrieval is silently used.

### Evaluation
- Baseline, temporal, and full system are compared.
- Required ablations are reported.
- Test split is held out until final evaluation.
- Metrics include EM/F1, temporal, consistency, answerability, coverage, and selective risk.
- Limitations and failure cases are documented.

### Reproducibility and handoff
- Setup instructions work in a clean environment.
- Commands for tests, demo, and evaluation are documented.
- Model/data versions and configurations are recorded.
- Known issues and future work are explicit.
- A new collaborator can understand and run the project from documentation.

## 4. Automatic failure conditions

The project is not done if:
- It returns a fact outside its evidence-supported interval.
- It fabricates evidence or temporal boundaries.
- It treats all different answers as contradictions.
- It uses test data for tuning.
- It cannot explain why it abstained.
- It silently drops malformed source records.
- It reports benchmark scores without reproducible commands/configuration.
