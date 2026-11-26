# TCA-QA Project Status

**Active work** Temporal Knowledge Graph Builder pilot.

**Last updated** 2026-11-26.

## Graph builder pilot

- The CLI converts one UTF-8 text document or TimeQA article into JSON nodes and edges with time and exact source quotes. The first rule baseline declares five relation types.
- The Dev article for Richard Court yielded two dated positions. A diagnostic scan of 748 unique Dev articles produced three edges across two articles, all `P39`. This measures how often the current baseline builds a nonempty graph.
- The local browser demo builds both sample and pasted articles. It displays selectable relations, a year filter, chronological facts, and exact evidence quotes. Its end-to-end flow passed on desktop and mobile Chrome. [Browser demo](README.md#explore-the-graph-in-a-browser)
- The Dev evaluator matched 2 of 2,603 annotated triples and 1 of 2,913 exact temporal facts across 748 articles. The three emitted edges covered one of 52 annotated relation types. The report was reproduced byte-for-byte. [Dev metrics](data/processed/graph-eval-dev/baseline.json) · [Definitions and cases](BUILD_LOG.md#graph-evaluator-and-dev-baseline--2026-11-26)
- The browser catalogue contains 4,931 distinct articles from the three official local files. It loads a selected article and sends its text to the baseline for live extraction. [Browser demo](README.md#explore-the-graph-in-a-browser)
- The local preparation run exported 13,508 positive Train examples across 70 relation types after excluding 58 articles shared with Dev or Test. It sampled 10 date-alignment cases for manual review. [Preparation report](data/processed/graph-training-v1/report.json)
- The optional MiniLM and DistilBERT-NER graph modes ran offline on all 748 Dev articles. Both returned the same three facts as the rule baseline. The current subject, relation, and date rules admitted only three candidate contexts. The next task is broader context selection grounded in article text. [Hybrid Dev comparison](BUILD_LOG.md#hybrid-graph-extraction-on-dev--2026-11-26)
- The proposed next-stage requirements define how to measure candidate recall and verify that broader selection improves the final graph. [Requirements](docs/phases/GRAPH_CONTEXT_SELECTION_REQUIREMENTS.md)

## Historical QA project settings

The Phase 10 QA research handoff was delivered on 2026-11-23. Its product acceptance gate remained open after the frozen benchmark.
- Single-document QA
- Hybrid neuro-symbolic
- English
- TimeQA primary dataset direction

## Historical QA implementation
- Project knowledge file prepared.
- PRD, architecture, roadmap, contracts, evaluation plan, and Codex workflow prepared.
- The [Phase 00 audit report](reports/dataset_audit/PHASE_00_AUDIT.md) includes the archive inventory, exhaustive span checks, split comparisons, temporal and relation diagnostics, source review, environment report, and reproduction commands.
- The supplied archive passed CRC validation for all 40 entries. It contains 45,492 QA rows across 10 files and 5,638 annotation records across five files.
- All 29,602 nonempty stored QA spans and 21,455 nonempty annotation spans matched their zero-based, end-exclusive source slices. QA dev/test files omit offsets, which can be recovered from matching annotations.
- Main train/test and main dev/test each share one page–relation group and five QA IDs, with annotation disagreements in both groups. Human Train and Human Test reuse same-split official annotation IDs and passages.
- The owner accepted the Phase 00 audit and approved the Python 3.12 CPU-first foundation.
- The local Git repository and installable `tcaqa` package are ready. The CLI supports help, optional TOML settings, and JSON startup logs. Git ignore rules cover raw and processed data, model artifacts, caches, logs, and local secrets.
- A fresh Windows x64 environment passed package installation, import, CLI help, dependency checks, all 11 tests and Ruff lint and format checks. Commands and results are in [BUILD_LOG.md](BUILD_LOG.md).
- Phase 02 normalized all 45,492 TimeQA QA rows from ten files using 5,638 annotation records. The [local validation report](data/processed/timeqa-v1/validation_report.json) records zero validation issues, 42,910 exact answer spans, and 520 tagged generated Hard negatives.
- The full run kept the official splits and variants separate. It reproduced the known cross-split overlaps. A second complete run matched all 12 artifact hashes, and the raw archive hash matched before and after.
- The pinned CPU MiniLM baseline extracts spans with exact character offsets. A 128-row Dev run used 64 calibration rows and 64 reporting rows from separate document groups. The reporting sample scored 28.1% EM and 35.8% token F1, with 95.3% coverage and 72.1% selective risk. [Dev metrics](data/processed/baseline-phase03/metrics.json)
- The Dev threshold and model configuration are frozen. All 25 unit tests passed in the model-free environment. Recomputed aggregate metrics and eight independent model replays matched the recorded results. [Frozen baseline](data/processed/baseline-phase03/frozen_config.json)
- The temporal parser preserves raw expressions, exact source offsets, granularity, and uncertainty. All 6,108 generated Dev questions had template references. Exact operator and span extraction achieved 100% precision, 97.59% recall, and 98.78% F1. [Temporal extraction metrics](data/processed/temporal-phase04/metrics.json)
- All 6,108 question intervals passed the canonical schema. Nine reviewed lexical evidence mentions matched in four Dev paragraphs. The evaluation report replayed byte-for-byte. The full model-free test suite passed with 66 tests.
- The interval engine returns `MATCH`, `PARTIAL`, `NO_MATCH`, and `UNKNOWN` with reasons and known overlap where available. It covers year, month, day and decade labels, explicit boundaries, open sides, and all 13 Allen relations. [Interval policy](DECISIONS.md#d-013--calendar-interval-comparison-policy)
- All 58 interval tests and 124 repository tests passed. The installed CLI and all 6,108 normalized Dev question and annotation inputs passed parser-to-reasoner compatibility checks. [Build log](BUILD_LOG.md)
- The verifier checks exact assertion, answer, and time provenance in one supplied document. It preserves legitimate succession and simultaneous values in reviewed multi-valued relations. Exclusive conflicts require distinct reviewed values and proven overlap in the query window. [Verification policy](DECISIONS.md#d-014--grounded-facts-and-conflict-policy)
- All 24 verification tests and 148 repository tests passed. The installed CLI passed four fixture scenarios and emitted schema-valid evidence and result records with verified source offsets. [Build log](BUILD_LOG.md)
- Phase 07 combines source support, full temporal matching, consistency, and an optional Dev-calibrated confidence veto. Partial, missing, imprecise, and conflicting support trigger reason-coded abstentions. [Answerability policy](DECISIONS.md#d-015--strict-temporal-sufficiency-and-optional-dev-confidence-veto)
- The document-disjoint Dev replay recorded 91.38% answerability F1, 33.33% abstention precision, 11.11% abstention recall, 95.31% coverage, and 72.13% selective risk for the score-only baseline. All 23 Phase 07 tests and 171 repository tests passed. [Phase 07 validation](BUILD_LOG.md#phase-07--2026-11-23)
- The single-document `ask` CLI and Python service resolve four literal question and assertion families, verify exact source spans and validity, and return evidence-backed answers or reason-coded abstentions. The CLI supports readable text and canonical JSON with evidence. [Demo and setup](README.md#ask-a-question-about-one-local-document)
- The default rules path returned simultaneous awards. The local pinned MiniLM path returned a temporally verified answer and abstained on the same question outside the documented role periods. All 38 integration tests and all 209 repository tests passed. [Phase 08 validation](BUILD_LOG.md#phase-08--2026-11-23)
- Phase 09 ran the rules track on all 8,053 held-out rows and the matched neural comparison on 128 frozen rows. Full TCA-QA returned zero answers in both tracks. Standard QA reached 97.66% coverage and 77.60% selective risk. The sentence-time baseline reached 3.13% coverage and 25.00% selective risk over four answers. [Evaluation report](reports/PHASE_09_EVALUATION.md)
- Exact cue extraction reached 99.10% F1 on 6,075 generated Test questions. All 15 synthetic cases passed their temporal, consistency, and decision labels. All 215 repository tests passed. [Phase 09 validation](BUILD_LOG.md#phase-09--2026-11-23)
- The handoff guide documents setup, demos, upstream notices, the benchmark replay, and known issues. A new model-free Windows environment passed all 215 tests and all three installed CLI demos. [Handoff guide](docs/HANDOFF.md)
- The new TimeQA export, Dev scoring and calibration, frozen configuration, and all three benchmark outputs reproduced byte for byte. The held-out replay confirmed zero coverage for the strict pipeline. [Phase 10 validation](BUILD_LOG.md#phase-10--2026-11-23)

## QA handoff recommendation

**Improve question scope resolution and source fact extraction on Train and Dev, then evaluate the frozen revision on an independently held-out set.**

## Blockers / owner decisions
- Zero TimeQA coverage blocks product acceptance. The primary failures were unresolved question scope and absence of recognized source assertions. The bundled demonstration uses a small set of literal facts and questions.
- The Dev calibration subset had three unanswerable rows. The score-only Dev baseline caught one of nine gold unanswerable reporting rows. Final Test metrics use the frozen Dev threshold.
- The extraction benchmark uses generated templates. The parser leaves questions with multiple date-like mentions unresolved, including cases with years in entity names or biographical descriptions.

## Progress table

| Phase | Status | Evidence |
|---|---|---|
| 00 Repository/data audit | DONE | [Phase 00 audit](reports/dataset_audit/PHASE_00_AUDIT.md), owner approved |
| 01 Project foundation | DONE | [Build log](BUILD_LOG.md), clean setup and 11 passing tests |
| 02 Dataset pipeline | DONE | [Build log](BUILD_LOG.md), 45,492 QA rows and deterministic replay |
| 03 QA baseline | DONE | [Build log](BUILD_LOG.md), real model smoke, Dev metrics, frozen configuration |
| 04 Temporal extraction | DONE | [Build log](BUILD_LOG.md), Dev operator metrics, schema and evidence checks |
| 05 Temporal reasoning | DONE | [Build log](BUILD_LOG.md), 58 interval tests and CLI smoke |
| 06 Consistency verification | DONE | [Build log](BUILD_LOG.md), 24 verifier tests and provenance checks |
| 07 Answerability/abstention | DONE | [Build log](BUILD_LOG.md#phase-07--2026-11-23), 23 phase tests and reproducible Dev replay |
| 08 End-to-end integration | DONE | [Build log](BUILD_LOG.md#phase-08--2026-11-23), 38 integration tests and offline CLI smoke |
| 09 Evaluation/ablation | DONE | [Evaluation report](reports/PHASE_09_EVALUATION.md), frozen Test results and coverage limitation |
| 10 Final handoff | BLOCKED at acceptance | [Handoff guide](docs/HANDOFF.md) delivered. [Benchmark usefulness](reports/PHASE_09_EVALUATION.md#results-on-timeqa) remains open. |
