# TCA-QA Build Log

Append one entry per completed or attempted phase. Include exact commands and observed results. Do not claim tests passed unless they were executed.

## Planning kit creation — 2026-11-23
- Prepared product/engineering planning artifacts.
- Confirmed project decisions: single-document, hybrid neuro-symbolic, English.
- Inspected supplied TimeQA ZIP inventory and README.
- Confirmed archive README describes annotated facts, template-generated Easy/Hard QA sets, BigBird and FiD baselines, and legacy dependency versions.
- No application code or dependencies changed.
- Next: Phase 00 read-only audit in the actual Codex workspace.

## Phase 00 — 2026-11-23

- **Status:** DONE. The owner approved the audit and foundation stack before Phase 01.
- **Evidence:** [Phase 00 audit](reports/dataset_audit/PHASE_00_AUDIT.md) contains the exact commands and results for inventory and CRC, QA and annotation span validation, split overlap, temporal operators, schema validation, and environment inspection. The archive SHA-256 matched before and after the audit.

## Phase 01 — 2026-11-23

- **Status:** DONE.
- **Scope:** Python 3.12 x64 package, pinned Windows dependency setup, local Git, CLI help, TOML configuration, JSON logging, and model-free smoke tests. Dataset ingestion, QA, and evaluation are later phases.
- **Source and tooling:** `.gitignore`, `pyproject.toml`, `requirements-dev.lock`, `src/tcaqa/__init__.py`, `src/tcaqa/cli.py`, `src/tcaqa/config.py`, `src/tcaqa/logging_config.py`, and `tests/test_smoke.py`.
- **Documentation:** `README.md`, `NEXT_ACTION.md`, `STATUS.md`, `DECISIONS.md`, and this log.
- **Test-first result:** `.venv\Scripts\python.exe -m pytest -q tests/test_smoke.py` passed the schema check and failed the ten expected package and CLI cases before the package existed.

The setup and validation commands below ran successfully. The setup was also replayed using an empty venv at `.venv/phase01-verification`. The clean run tested the installed package import and console script from outside the project root.

```powershell
git init --initial-branch=main
py -3.12 -m venv .venv
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -X utf8 -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --progress-bar off --constraint requirements-dev.lock --editable ".[dev]"
& $TcaqaPython -m pip check
& $TcaqaPython -c "import tcaqa; print(tcaqa.__file__)"
& .\.venv\Scripts\tcaqa.exe --help
& .\.venv\Scripts\tcaqa.exe
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
git diff --check
git ls-files
git check-ignore -v -- .venv/Scripts/python.exe data/raw/Time-Sensitive-QA-main.zip data/processed/canonical.jsonl Time-Sensitive-QA-main.zip checkpoints/model.bin models/model.safetensors model.safetensors .pytest_cache/cache .ruff_cache/cache logs/run.log .env .env.local secrets/token.txt key.pem
Get-FileHash -Algorithm SHA256 -LiteralPath 'D:/D;Download/Time-Sensitive-QA-main.zip'
```

- **Results:** The fresh install resolved all 13 pinned dependencies and exposed `tcaqa` 0.1.0. Import, CLI help, JSON startup output, and `pip check` passed. All 11 tests passed. Ruff lint passed and all five Python files passed format checking.
- **Repository and data:** The Git index was empty and the ignore checks matched all listed artifacts and secrets. The archive SHA-256 remained `DC2D0F40E889218135E860D00D2EFAD3A84C13FADB5BECCA74E4ECCC09CAA3B5`.
- **Validation scope:** Windows 11 x64 and CPython 3.12.1. The ignored `.venv` contains the development environment and the separate clean installation used for verification.
- **Next:** Review and approve Phase 02 before starting dataset ingestion.

## Phase 02 — 2026-11-23

- **Status:** DONE. The owner approved the foundation before this phase.
- **Scope:** Added streaming QA loaders, annotation loading, canonical adaptation and schema validation, source locators for validation errors, deterministic artifacts, and split integrity reporting.
- **Source and tests:** `src/tcaqa/data/__init__.py`, `src/tcaqa/data/loaders.py`, `src/tcaqa/data/normalize.py`, `src/tcaqa/data/timeqa.py`, `src/tcaqa/cli.py`, and `tests/test_timeqa.py`.
- **Documentation:** `README.md`, `NEXT_ACTION.md`, `STATUS.md`, `DECISIONS.md`, and this log.
- **Test-first result:** `.venv\Scripts\python.exe -m pytest -q tests/test_timeqa.py --tb=line` produced five expected failures because the normalization subcommand was missing. The final seven targeted cases and all 18 repository tests passed.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
& .\.venv\Scripts\tcaqa.exe normalize-timeqa --help
& .\.venv\Scripts\tcaqa.exe normalize-timeqa --archive $TcaqaArchive --output data/processed/timeqa-v1
& $TcaqaPython -m pytest -q tests/test_timeqa.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
git diff --check
git check-ignore -v -- data/processed/timeqa-v1/validation_report.json
Get-FileHash -Algorithm SHA256 -LiteralPath $TcaqaArchive
```

- **Full archive:** 45,492 out of 45,492 source QA rows validated and were written, with 5,638 valid annotation records and zero validation issues. There are 6,230 unanswerable rows, including 520 generated Hard negatives, and 3,136 rows with multiple distinct answers.
- **Independent output checks:** Reread the ten JSONL files and matched every file count against Phase 00. Verified 45,492 unique canonical IDs, the expected split and variant in each file, and 42,910 exact character slices, including 13,308 spans derived from held-out annotations. Train/Test and Dev/Test each share five raw IDs in one page–relation group.
- **Reproduction:** Re-ran `tcaqa normalize-timeqa --archive $TcaqaArchive --output $ReplayDirectory` with a fresh directory under `data/processed/`. Compared SHA-256 by filename with the primary run. All 12 files matched. The temporary replay was removed after comparison. The SHA-256 of the raw ZIP matched `DC2D0F40E889218135E860D00D2EFAD3A84C13FADB5BECCA74E4ECCC09CAA3B5` before and after.
- **Output:** `data/processed/timeqa-v1/` holds the ten canonical files, validation report, and empty validation error log. Official splits are retained. The overlap report counts accepted rows.
- **Next:** Review and approve Phase 03 standard QA baseline work.

## Phase 03 — 2026-11-23

- **Status** DONE. The owner approved Phase 03 after Phase 02.
- **Source and tooling** `requirements-baseline.lock`, `src/tcaqa/baseline/__init__.py`, `scoring.py`, `metrics.py`, `model.py`, `evaluation.py`, `src/tcaqa/cli.py`, and `tests/test_baseline.py`.
- **Documentation** `README.md`, `NEXT_ACTION.md`, `STATUS.md`, `DECISIONS.md`, and this log.
- **Model** Verified the five pinned MiniLM files and the official CPU wheel by SHA-256. PyTorch 2.8.0+cpu and Transformers 4.57.6 ran in `.venv/baseline` on Windows x64 with CPython 3.12.1. The two unused checkpoint pooler tensors are expected for the QA model. Loading checks reject missing or mismatched QA tensors.
- **Test-first evidence** `.venv\Scripts\python.exe -m pytest -q tests/test_baseline.py --tb=line` failed collection before the baseline package existed. All seven baseline tests and 25 repository tests passed after implementation.

The [setup instructions](README.md#standard-extractive-qa-baseline) record the dependency lock, model revision and download commands. These commands drove the validation and evaluation.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
$TcaqaBaselinePython = '.\.venv\baseline\Scripts\python.exe'
$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
& $TcaqaBaselinePython -m pip check
& $TcaqaPython -m pytest -q tests/test_baseline.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
git diff --check
& .\.venv\baseline\Scripts\tcaqa.exe baseline-answer --model-dir $TcaqaModel --document $TcaqaSmokeFile --question 'What is the capital of France?'
& .\.venv\baseline\Scripts\tcaqa.exe baseline-eval --data-dir data/processed/timeqa-v1 --model-dir $TcaqaModel --output data/processed/baseline-phase03 --per-variant 32
```

The two smoke fixtures contained the same Paris answer in a short passage and after 100 repetitions of a distractor sentence. Real inference returned the exact source slices at `25:30` in one window and `5327:5332` across four windows.

| Dev report | Rows | EM | Token F1 | Coverage | Selective risk |
|---|---:|---:|---:|---:|---:|
| Overall | 64 | 28.1% | 35.8% | 95.3% | 72.1% |
| Easy | 32 | 28.1% | 40.5% | 93.8% | 73.3% |
| Hard | 32 | 28.1% | 31.2% | 96.9% | 71.0% |

- **Answerability** The reporting sample had 53 true positives, one true negative, eight false positives and two false negatives. Balanced accuracy was 53.7%. Abstention recalled one of nine unanswerable rows. Top candidate exact-offset recall was 18.2% over the 55 rows with gold spans.
- **Calibration and cost** The 64 calibration rows came from 59 pages. The 64 reporting rows came from 60 different pages. The frozen threshold is `-7.928755164146423`. Calibration included three unanswerable rows, which limits the stability of that estimate. The CPU run took 267.08 seconds for 1,014 windows across the two samples, including setup and source scanning.
- **Reproduction** Independently reconstructed all 128 selected rows, verified their source offsets and decisions, and recomputed the threshold and all aggregate metrics from saved scores. A fresh model process reproduced the scores exactly for the shortest and longest documents in each variant–partition bucket, eight examples total. Official Test files were outside the evaluation.
- **Artifacts** [Metrics](data/processed/baseline-phase03/metrics.json), [predictions](data/processed/baseline-phase03/predictions.jsonl), and [frozen configuration](data/processed/baseline-phase03/frozen_config.json) are in the ignored processed output directory. The model directory and optional environment are also ignored.
- **Next** Review and approve Phase 04 temporal extraction.

## Phase 04 — 2026-11-23

- **Status** DONE. The owner approved Phase 04 after Phase 03.
- **Source and tests** Added `src/tcaqa/temporal/__init__.py`, `normalization.py`, `parser.py`, `evaluation.py`, `tests/test_temporal.py`, and `tests/test_temporal_eval.py`. Updated `src/tcaqa/cli.py` and the project README, next action, status and decisions.
- **Test-first evidence** The targeted suite initially failed collection for the missing temporal modules. Added failing boundary tests during development, then verified all 41 targeted tests and the full suite.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -m pytest -q tests/test_temporal.py tests/test_temporal_eval.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
git diff --check
& .\.venv\Scripts\tcaqa.exe temporal-parse --question 'Which office did she hold between Jan 2010 and 2011?'
& .\.venv\Scripts\tcaqa.exe temporal-eval-dev --archive 'D:/D;Download/Time-Sensitive-QA-main.zip' --data-dir data/processed/timeqa-v1 --output data/processed/temporal-phase04
```

| Dev operator | Gold | Exact matches | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| range | 4,009 | 3,912 | 100% | 97.58% | 98.78% |
| point | 1,622 | 1,584 | 100% | 97.66% | 98.81% |
| before | 229 | 223 | 100% | 97.38% | 98.67% |
| after | 248 | 242 | 100% | 97.58% | 98.78% |
| Overall | 6,108 | 5,961 | 100% | 97.59% | 98.78% |

- **Reference and scope** Matched the exact span and operator against the aligned generator template slot. There were no missing references. Dev produced 5,752 normalized, 198 approximate and 158 unresolved question results. The 158 include 147 questions with multiple date-like mentions and 11 ambiguous short-year expressions. The separate diagnostic normalized 3,015 of 3,021 unique source fact intervals and left six unresolved. Both Main Test and Human Test were outside this evaluation.
- **Human and evidence checks** The Human Train tests use Newton D. Baker House and Engelbert Endrass examples from the audited paraphrases. A review of four Dev paragraphs matched all nine expected lexical mentions and their offsets. The checked paragraphs were Ian Gibson `1`, Esperanza Aguirre `1`, and Givanildo Oliveira `1` and `4` in zero-based source paragraph numbering.
- **Reproduction** Validated all 6,108 emitted question intervals against the unchanged temporal interval schema. Replayed `temporal-eval-dev` with a temporary fresh output and verified byte-identical `metrics.json`. The source archive SHA-256, Dev file hashes, and frozen baseline implementation hashes matched.
- **Result** All 66 tests and Ruff and Git whitespace checks passed. The local [temporal metrics](data/processed/temporal-phase04/metrics.json) include the operator counts, normalization diagnostics and mismatches.
- **Next** Review and approve Phase 05 deterministic temporal reasoning.

## Phase 05 — 2026-11-23

- **Status** DONE. The owner approved Phase 05 after Phase 04.
- **Source and tests** Added `src/tcaqa/temporal/intervals.py` and `tests/test_intervals.py`. Updated `src/tcaqa/cli.py` with `temporal-match` and recorded the policy in `README.md`, `DECISIONS.md`, `STATUS.md`, `NEXT_ACTION.md` and this log.
- **Test-first evidence** `.venv\Scripts\python.exe -m pytest -q tests/test_intervals.py --tb=line` failed collection before the interval engine existed. A later failing mixed-decade test reproduced the loss of endpoint precision in serialized inputs and passed after the wrapper adapter and unknown-precision guard were added.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -m pytest -q tests/test_intervals.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
& $TcaqaPython -m pip check
git diff --check
& .\.venv\Scripts\tcaqa.exe temporal-match --question 'Who served from Dec 2010 to Feb 2011?' --evidence-start 2010 --evidence-end 2013
& .\.venv\Scripts\tcaqa.exe temporal-match --question 'Who served in February 2010?' --evidence-start 2010 --evidence-end 2013
```

- **Results** 58 interval tests and 124 repository tests passed. All 13 relation fixtures and 225 exhaustive day-window pairs passed. Checks included leap days, the final supported calendar day, inclusive and exclusive labels, open sides, mixed precision, and guaranteed interiors. CLI results were `PARTIAL` for the first example and `UNKNOWN` for the second.
- **Integration diagnostic** Read both official Dev files and passed all 6,108 parsed questions and corresponding source annotations through the engine. The output counts were 4,155 `MATCH`, 630 `PARTIAL`, 13 `NO_MATCH` and 1,310 `UNKNOWN`. These counts describe parser-to-engine compatibility. The generated question and fact labels serve distinct purposes, and matching accuracy requires a labeled evaluation. Frozen Phase 03 and Phase 04 source hashes matched.
- **Validation** Ruff, dependency checks and Git whitespace checks passed. The implementation requires no model and uses the existing canonical schemas. The Allen classifier operates on comparison geometry. Evidence sufficiency and conflicts are addressed in later phases.
- **Next** Review and approve Phase 06 consistency verification.

## Phase 06 — 2026-11-23

- **Status** DONE. The owner approved Phase 06 after Phase 05.
- **Source and tests** Added `src/tcaqa/verification/__init__.py`, `evidence.py`, `consistency.py`, and `tests/test_verification.py`. Added the validity window interface in `src/tcaqa/temporal/intervals.py` and `verify-evidence` in `src/tcaqa/cli.py`. Updated README, next action, status and decisions.
- **Relation audit** Inspected the attached archive's 102 properties and confirmed 76 accumulate, eight pointwise, and 18 n/a modes. The existing audit documents pointwise multi-answer cases. Explicit reviewed cardinality and object identifiers govern conflict checks.
- **Test-first evidence** The verification tests initially failed collection before implementation. Additional failing fixtures reproduced cross-sentence linkage, an ambiguous glued sentence boundary, relative rather than document-relative time offsets, and a bare date being taken as a validity assertion.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -m pytest -q tests/test_verification.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
& $TcaqaPython -m pip check
git diff --check
& .\.venv\Scripts\tcaqa.exe verify-evidence --help
& .\.venv\Scripts\tcaqa.exe verify-evidence --input $TcaqaSmokeInput
```

- **Results** All 24 verification tests and 148 repository tests passed. Installed CLI smoke fixtures returned `ANSWER/CONSISTENT` for succession and simultaneous awards, `ABSTAIN/CONFLICT` for reviewed exclusive overlap, and `ABSTAIN/UNKNOWN` for shared coarse boundaries. The smoke harness validated both canonical schemas and checked every emitted assertion, answer, and time slice against its source.
- **Scope** The verifier accepts a single supplied document and checked claim hypotheses. Literal linkage is implemented for four audited properties. The strict gate preserves partial and uncertain findings for the later answerability policy. This validation used synthetic fixtures and the relation metadata audit.
- **Next** Review and approve Phase 07 answerability and abstention.

## Phase 07 — 2026-11-23

- **Status** DONE. The owner approved Phase 07 after Phase 06.
- **Source and tests** Added `src/tcaqa/answerability/{__init__,policy,evaluation}.py` and `tests/test_answerability.py`. Added `decide-answerability` and `answerability-eval-dev` in `src/tcaqa/cli.py`. Recorded the policy and handoff in README, decisions, status, and next action.
- **Decision** D-015 requires verified evidence, full temporal support, and consistent facts. Partial support triggers an abstention with the established window when available. An optional calibrated null margin can veto a verified answer. `UNANSWERABLE` is scoped to proven disjointness of all supplied candidates. Gold benchmark answerability uses the canonical empty-answer convention and its checked flag.
- **Test-first evidence** The initial Phase 07 tests failed collection before the package existed. Subsequent failing tests exposed an insufficient consistency explanation, a disjoint assertion masking approximate support in another assertion, and an unhandled malformed calibration file. The fixes passed the targeted suite.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
$TcaqaCli = '.\.venv\Scripts\tcaqa.exe'
& $TcaqaPython -m pytest -q tests/test_answerability.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
& $TcaqaPython -m pip check
git diff --check
& $TcaqaCli decide-answerability --help
& $TcaqaCli answerability-eval-dev --data-dir data/processed/timeqa-v1 --baseline-dir data/processed/baseline-phase03 --output data/processed/answerability-phase07.json
& $TcaqaCli answerability-eval-dev --data-dir data/processed/timeqa-v1 --baseline-dir data/processed/baseline-phase03 --output data/processed/answerability-phase07-replay.json
Get-FileHash data/processed/answerability-phase07*.json
& $TcaqaCli decide-answerability --input $TcaqaSmokeInput --calibration data/processed/answerability-phase07.json
```

- **Validation** On Windows with Python 3.12.1, all 23 Phase 07 tests and all 171 repository tests passed. Ruff, dependency, and Git whitespace checks passed. The installed decision CLI returned source-cited `ANSWER` for verified support with a passing score. It returned the expected abstention reasons for low and missing scores, disjoint intervals, coarse boundaries, and partial support. Tests cover missing time, conflicting and unresolved consistency, multiple values, canonical schema validation, and malformed replay inputs. The supplied archive retained its verified SHA-256.
- **Combined gate on synthetic cases** The labeled six-case fixture had two fully supported answers and four unsupported or unresolved cases. Coverage was 0/6, 1/6, and 2/6 at fixed thresholds 4, 1, and 0. Selective risk was undefined at zero coverage and 0/1 and 0/2 at the other points. Every unsupported case had a higher margin than either supported case.
- **Dev score replay** The report reuses pinned Phase 03 MiniLM predictions and verifies the canonical Dev hashes, seeded partition membership, gold labels, and top span source offsets. The 64 calibration rows came from 59 pages. The 64 reporting rows came from 60 separate pages. The threshold `-7.928755164146423` and aggregate score-only metrics reproduced Phase 03. The calibration bins contained 60 answerable of 62 rows above the threshold and one of two at or below it. Only three calibration rows were gold unanswerable.

| Dev reporting rows | Answerability precision | Answerability recall | Answerability F1 | Abstention precision | Abstention recall | Coverage | Selective risk |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 86.89% | 96.36% | 91.38% | 33.33% (1/3) | 11.11% (1/9) | 95.31% (61/64) | 72.13% (44/61) |

| Answered Dev rows | Coverage | Selective risk |
|---:|---:|---:|
| 0 | 0% | Undefined |
| 8 | 12.50% | 37.50% |
| 16 | 25% | 68.75% |
| 32 | 50% | 62.50% |
| 48 | 75% | 68.75% |
| 61 | 95.31% | 72.13% |
| 64 | 100% | 73.44% |

- **Reproducibility** The [local Dev artifact](data/processed/answerability-phase07.json) includes all 65 risk–coverage points, Easy and Hard breakdowns, source and code hashes, and model configuration. The two output files matched SHA-256 `3A73F1ADDAD4C4B149E1BFE31C7DBEEE458C6D19EDD9BD7FACAA0414DB43D8F8`. Selective risk counts returned spans that miss normalized exact match among answers. The Dev replay measures the score-only reference, and the combined policy results come from synthetic evidence. Official Test was held out.
- **Next** Review Phase 07 and approve Phase 08 end-to-end integration.

## Phase 08 — 2026-11-23

- **Status** DONE. The owner approved Phase 08 after Phase 07.
- **Source and tests** Added `src/tcaqa/pipeline.py`, `tests/test_pipeline.py`, and `examples/temporal-qa.txt`. Added `ask` in `src/tcaqa/cli.py` and automatic literal claim extraction in `src/tcaqa/verification/evidence.py`. Updated the README, decisions, status, and next action.
- **Pipeline** Accepts one English question and one document through the existing request contract. Resolves subject, relation, and time, extracts source-addressed assertions, and reuses the verifier, interval engine, and answerability policy. JSON exposes the canonical result with evidence and diagnostics. Text shows the decision, requested time, checks, citations, and explanations. Optional pinned MiniLM scores one exact source occurrence and accepts the matching frozen Dev calibration.
- **Test-first evidence** The integration tests initially failed collection before the pipeline existed. Additional failing fixtures exposed unhandled negated validity, indefinite objects, ambiguous location modifiers, and an answer whose capitalization came from an earlier disjoint occurrence. All passed after the extraction and source binding fixes.

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
$TcaqaCli = '.\.venv\Scripts\tcaqa.exe'
& $TcaqaPython -m pytest -q tests/test_pipeline.py tests/test_verification.py tests/test_answerability.py
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
& $TcaqaPython -m pip check
git diff --check
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'Which awards did Mira receive in 2012?' --format text
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2020?' --format text
& .\.venv\baseline\Scripts\tcaqa.exe ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2012?' --model-dir models/minilm-uncased-squad2-934656c --calibration data/processed/answerability-phase07.json --format text
```

- **Validation** The targeted suite passed 85 tests, including all 38 Phase 08 tests. All 209 repository tests passed. Ruff, dependency, and Git whitespace checks passed. Tests cover canonical request/result/evidence schemas, exact Unicode and CRLF offsets, repeated answers, malformed paragraphs, conflicting or missing evidence, multiple values, and unusable calibration.
- **Installed CLI smoke** The rules path answered `archivist` for 2012 and returned both awards. It abstained for 2020 and for a wider period with partial support. With offline flags and the frozen calibration, the local CPU MiniLM answered the 2012 question at margin `-3.470561146736145` and abstained for 2020 with `DISJOINT_INTERVALS` at margin `-8.128096461296082`. The smoke verified every emitted evidence slice against the fixture. The Phase 07 report and raw archive retained their recorded hashes.
- **Limitations** Automatic extraction covers four literal assertion families and leaves ambiguous scope or unresolved evidence for abstention. Award receipt is reviewed as multi-valued. Other automatic scopes have unknown cardinality. Scoped exclusivity remains available through the existing verifier for reviewed inputs. This phase validated synthetic fixtures. Benchmark performance and ablations remain Phase 09 work.
- **Next** Review Phase 08 and approve Phase 09 evaluation and ablations.

## Phase 09 — 2026-11-23

- **Status** DONE for evaluation. The owner approved Phase 09 after Phase 08. The strict pipeline failed to produce usable coverage on TimeQA.
- **Source and tests** Added `src/tcaqa/benchmark.py`, `benchmark_metrics.py`, `benchmark_fixtures.py`, and `tests/test_benchmark.py`. Added the frozen configuration and evaluation report under `reports/`. Updated README, decisions, status, and next action. The production pipeline was unchanged during held-out evaluation.
- **Test-first evidence** The six new tests initially failed collection before the benchmark modules existed. They passed after implementation and cover metric denominators, controlled ablations, label-free inference inputs, split checks, fixed ID sampling, and synthetic labels. An eight-example Dev harness ran before Test access.

```powershell
$TcaqaPy = '.\.venv\Scripts\python.exe'
$TcaqaModelPy = '.\.venv\baseline\Scripts\python.exe'
$TcaqaData = 'data/processed/timeqa-v1'
$TcaqaDev = 'data/processed/answerability-phase07.json'
$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
& $TcaqaPy -m pytest -q tests/test_benchmark.py
& $TcaqaPy -m pytest -q
& $TcaqaPy -m ruff check src tests
& $TcaqaPy -m ruff format --check src tests
& $TcaqaPy -m pip check
git diff --check
& $TcaqaPy -m tcaqa.benchmark freeze --data $TcaqaData --calibration $TcaqaDev --model $TcaqaModel --model-rows-per-file 32 --output reports/PHASE_09_FROZEN.json
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $TcaqaModelPy -m tcaqa.benchmark run --data $TcaqaData --archive $TcaqaArchive --calibration $TcaqaDev --model $TcaqaModel --frozen reports/PHASE_09_FROZEN.json --output data/processed/benchmark-phase09
```

- **Freeze and validation** The frozen configuration recorded source hashes, the ID sampling rule, model settings, and the Dev threshold before held-out rows were opened. Re-freezing produced the same bytes. A modified threshold was rejected before archive access. All 215 tests passed. Ruff, dependency, and Git whitespace checks passed. The raw archive and Phase 07 Dev report retained their verified hashes.
- **Original benchmark** The rules track covered all four files and 8,053 rows. The paired methods used 32 frozen MiniLM rows per file and 128 total. The standard baseline had 23.44% EM, 27.05% token F1, 97.66% coverage, and 77.60% selective risk. Temporal QA had 15.63% EM, 3.13% coverage, and 25.00% selective risk. Full TCA-QA answered zero in both tracks. Extraction, temporal reasoning, consistency, and confidence ablations did not recover answers from the upstream coverage failure.
- **Robustness** Exact lexical temporal-cue extraction reached 99.10% F1 on 6,075 official generated questions. All 15 independent synthetic fixtures matched their temporal, consistency, and decision labels, including one reviewed conflict. Paired Human Test and known-overlap sensitivity results are documented separately.
- **Reproducibility** An independent pass rechecked input hashes, all 8,053 rows, the 128 selected IDs, source offsets, 11 method aggregates, subgroup denominators, and the synthetic labels. Re-running MiniLM over two recorded examples per file reproduced all eight margins, window counts, and variant decisions exactly. [Evaluation report](reports/PHASE_09_EVALUATION.md)
- **Next** Review the benchmark limitation and approve Phase 10 handoff.

## Phase 10 — 2026-11-23

- **Status** Research handoff delivered. Phase 10 is blocked at product acceptance because the strict pipeline's held-out TimeQA coverage is zero.
- **Scope and files** Updated `README.md`, `STATUS.md`, `NEXT_ACTION.md`, and `DECISIONS.md`. Added `docs/HANDOFF.md` for setup, demos, source attribution, reproduction, and known issues. Added `.gitattributes` to preserve the LF bytes used by the frozen source and schema hashes and the demo offsets.

```powershell
$TcaqaClean = '.\.venv\phase10-verification'
py -3.12 -m venv $TcaqaClean
$TcaqaPython = "$TcaqaClean\Scripts\python.exe"
$TcaqaCli = "$TcaqaClean\Scripts\tcaqa.exe"
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
$TcaqaData = 'data/processed/timeqa-phase10-replay'
$TcaqaBaseline = 'data/processed/baseline-phase10-dev-replay'
$TcaqaDev = 'data/processed/answerability-phase10-replay.json'
$TcaqaFrozen = 'data/processed/phase10-frozen-replay.json'
$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
& $TcaqaPython -X utf8 -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --progress-bar off --constraint requirements-dev.lock --editable ".[dev]"
& $TcaqaPython -m pip check
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2012?' --format text
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2020?'
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'Which awards did Mira receive in 2012?' --format text
& $TcaqaCli normalize-timeqa --archive $TcaqaArchive --output $TcaqaData
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& .\.venv\baseline\Scripts\tcaqa.exe baseline-eval --data-dir data/processed/timeqa-v1 --model-dir $TcaqaModel --output $TcaqaBaseline --per-variant 32
& $TcaqaCli answerability-eval-dev --data-dir $TcaqaData --baseline-dir $TcaqaBaseline --output $TcaqaDev
& $TcaqaPython -m tcaqa.benchmark freeze --data $TcaqaData --calibration $TcaqaDev --model $TcaqaModel --model-rows-per-file 32 --output $TcaqaFrozen
& .\.venv\baseline\Scripts\python.exe -m tcaqa.benchmark run --data $TcaqaData --archive $TcaqaArchive --calibration $TcaqaDev --model $TcaqaModel --frozen $TcaqaFrozen --output data/processed/benchmark-phase10-replay
git diff --check
```

- **Clean environment and demo** Installed from the model-free Windows lock into a new Python 3.12.1 x64 environment. All 215 tests passed. Ruff and dependency checks passed. The installed CLI returned `archivist` for 2012, abstained for 2020 with `DISJOINT_INTERVALS`, and returned both awards in 2012. The check ran JSON and text formats from outside the repository and verified the cited source offsets.
- **Input and Dev replay** Fresh normalization wrote 45,492 validated QA rows. All 12 generated files matched the original hashes, and the source ZIP retained its audit hash. The existing pinned CPU environment rescored the Phase 03 Dev sample from canonical files identical to the fresh export. Predictions, metrics, and model provenance matched byte for byte. Rebuilding the answerability report against the fresh export reproduced the archived Dev calibration and Phase 09 configuration exactly.
- **Held-out replay** Ran all 8,053 rules rows and the 128 fixed neural rows from the fresh export. The metrics, predictions, and synthetic fixtures all matched the Phase 09 hashes. The strict pipeline still returned zero answers.
- **Handoff checks** The reproduction block parsed under PowerShell 7. Local README and handoff links resolved. All 28 frozen Python source hashes matched, and Git reported LF checkout rules for the hashed files and demo. Whitespace and preflight inventory checks limited the diff to the seven handoff files.
- **Next** Improve question scope and source fact extraction on Train and Dev, then evaluate a new frozen run on independently held-out data.

## Build entry template

```markdown
## Phase NN — YYYY-MM-DD
- Status: DONE / BLOCKED / IN PROGRESS
- Scope:
- Files changed:
- Decisions:
- Commands run:
- Test results:
- Evaluation results:
- Risks/limitations:
- Next recommended task:
```
