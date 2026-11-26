# TCA-QA Decision Log

Append new material decisions; do not erase history. Use status `ACCEPTED`, `PROPOSED`, `REJECTED`, or `SUPERSEDED`.

## Accepted decisions

### D-001 — Single-document scope
- **Status:** ACCEPTED
- **Decision:** MVP answers from one supplied document/context.
- **Rationale:** keeps evidence provenance and temporal reasoning bounded.
- **Implication:** paragraph chunking within the same document is allowed; multi-document retrieval is out of scope.

### D-002 — Hybrid neuro-symbolic approach
- **Status:** ACCEPTED
- **Decision:** neural NLP components for language/evidence extraction; deterministic logic for interval reasoning, consistency, and decision policy.
- **Rationale:** combines language flexibility with inspectable, testable temporal logic.

### D-003 — English-first
- **Status:** ACCEPTED
- **Decision:** initial questions and evidence are English.
- **Rationale:** aligns with the selected TimeQA dataset.

### D-004 — TimeQA as primary dataset direction
- **Status:** ACCEPTED AS PROJECT DIRECTION; RAW DETAILS REQUIRE AUDIT
- **Decision:** use the supplied TimeQA archive as the main benchmark/data source.
- **Rationale:** contains temporal QA examples and Easy/Hard variants.
- **Caveat:** exact schemas, counts, labels, and leakage risks must be verified from the archive.

### D-005 — Evidence-based abstention
- **Status:** ACCEPTED
- **Decision:** do not answer when temporal/evidence support is insufficient.
- **Rationale:** reliability is a core product differentiator.

## Proposed decisions pending Phase 00 / owner review

### P-001 — Python project stack
- **Status:** PROPOSED
- **Proposal:** Python package with typed models, pytest, formatter/linter, CLI first.
- **Open:** exact Python/dependency versions and CLI/UI framework after environment audit.

### P-002 — Internal character offset convention
- **Status:** PROPOSED
- **Proposal:** zero-based, end-exclusive offsets in canonical internal schemas.
- **Open:** confirm source TimeQA offset convention and implement a tested adapter.

### P-003 — Interval endpoint semantics
- **Status:** PROPOSED / OPEN
- **Proposal:** explicitly store inclusivity and normalize each temporal operator according to documented semantics.
- **Open:** decide precise handling for `from`, `between`, `before`, `after`, and coarse year/month granularity.

### P-004 — CLI before UI
- **Status:** PROPOSED
- **Proposal:** deliver reliable Python pipeline and CLI before building a lightweight UI.
- **Rationale:** core correctness and reproducibility should precede presentation.

## Decisions accepted for Phase 01

### D-006 — Python foundation and reproducible tooling
- **Status:** ACCEPTED
- **Decision:** Use CPython 3.12 x64, `venv` and pip for the CPU-first foundation. Use Setuptools for packaging, `jsonschema` for Draft 2020-12 schema checks, and pytest and Ruff for development.
- **Rationale:** The Phase 00 audit verified Python 3.12 availability on the Windows host. This stack keeps development and tests independent of model runtimes and weights.
- **Implementation:** `pyproject.toml` pins the backend and direct dependencies. `requirements-dev.lock` constrains the tested Windows x64 dependency resolution. Validation used Python 3.12.1.
- **Scope:** Resolves P-001 for Phase 01. The neural runtime and checkpoint are Phase 03 decisions.
- **Owner approval:** The owner accepted the Phase 00 recommendations and authorized Phase 01 on 2026-11-23.

### D-007 — CLI-first foundation
- **Status:** ACCEPTED
- **Decision:** Use the standard-library `argparse` CLI with optional TOML settings and JSON startup logs.
- **Rationale:** An installed command and predictable configuration establish a testable entry point for the pipeline.
- **Scope:** Resolves P-004 for Phase 01. UI framework selection remains open.
- **Owner approval:** Included in the approved Phase 00 foundation recommendation on 2026-11-23.

## Decisions applied in Phase 02

### D-008 — Canonical character offsets
- **Status:** ACCEPTED
- **Decision:** Use zero-based, end-exclusive Unicode character offsets into the exact canonical document. Verify stored Train offsets against the source slice and annotation. Translate missing Dev/Test offsets from the matching source-scope annotation and verify the joined document and ordered targets.
- **Rationale:** Phase 00 verified both raw offset conventions. Phase 02 verified all emitted spans against their canonical documents.
- **Scope:** Resolves P-002. Raw time labels retain their source precision and unresolved status. Interval boundary policy remains open under P-003.
- **Owner approval:** Phase 02 implementation authorized on 2026-11-23.

### D-009 — Versioned TimeQA exports and split provenance
- **Status:** ACCEPTED
- **Decision:** Publish one JSONL artifact per official source split and variant. Canonical IDs combine dataset, split, variant and raw ID. Human variants retain separate files and source metadata, with canonical Train/Test membership.
- **Implementation:** Record `schema_version` under the existing open `source_metadata` object and record the preprocessing version and source/schema hashes in the report. Preserve exact raw targets, deduplicate gold answer strings in source order, and retain individual evidence occurrences. Tag generated Hard negatives using the verified source generation rule.
- **Rationale:** The canonical schema remains compatible and the outputs preserve split boundaries despite source overlap. Known cross-split intersections remain visible in the report.
- **Owner approval:** Phase 02 implementation authorized on 2026-11-23.

## Decisions applied in Phase 03

### D-010 — CPU MiniLM extractive reference

- **Status** ACCEPTED
- **Decision** Use frozen `deepset/minilm-uncased-squad2` revision `934656cdda79824eabf503ed56e15c01ddbdbe3f` with SHA-256-verified local safetensors and tokenizer files, PyTorch 2.8.0 CPU, and Transformers 4.57.6.
- **Implementation** Use 384-token windows, 128 context tokens of overlap, a 30-token span limit, batches of four, and four CPU threads. Candidate offsets index the original text.
- **Authority** The owner authorized the Phase 03 implementation following the Phase 00 model recommendation on 2026-11-23.

### D-011 — Dev calibration and frozen baseline

- **Status** ACCEPTED
- **Decision** Use seed 17 and select 32 examples per official Dev variant per document-group partition. Calibrate one null margin threshold using balanced answerability accuracy, followed by answer F1, distance from zero, and the larger threshold for ties.
- **Implementation** Freeze the threshold with model, tokenizer, settings, code hashes, and dataset provenance. Report the metric estimates from separate Dev documents. Reserve the official Test files for the later frozen benchmark.
- **Scope** The sampled Dev report establishes a text-only reference. The small number of unanswerable examples limits the calibration and reporting estimates.
- **Authority** The owner authorized Phase 03 on 2026-11-23.

## Decisions applied in Phase 04

### D-012 — Lexical temporal extraction and normalization

- **Status** ACCEPTED
- **Decision** Use deterministic rules for the audited English time forms. Preserve literal source text, original precision, and any recognized open side. Leave ambiguous, negated, compound, or unresolvable constraints uncertain. Keep approximate decade parts without a numeric subrange.
- **Implementation** Keep the canonical interval schema and carry character offsets, raw bounds, and per-endpoint granularity in the extraction wrapper. Record inclusivity only when the wording supplies it. Use question template slots as independent Dev extraction references and audit source fact annotations separately.
- **Scope** P-003 remains open for Phase 05 interval matching, boundary policy, and partial coverage decisions.
- **Authority** The owner authorized Phase 04 on 2026-11-23.

## Decisions applied in Phase 05

### D-013 — Calendar interval comparison policy

- **Status** ACCEPTED. Resolves P-003 for the deterministic interval engine.
- **Calendar projection** Compare nonempty half-open Gregorian day windows. A normalized year, month, day or decade label denotes its calendar bucket. Included lower bounds use the bucket start and included upper bounds use the bucket's exclusive end. Excluded bounds discard the whole labeled bucket. The original source labels retain their stated precision.
- **Default boundaries** Include unspecified bounded sides for points, ranges, during and overlap. Exclude the cutoff by default for before, after and until. Include the lower bucket by default for since. An explicit Boolean inclusivity flag overrides the default. Directional operators supply their unbounded side. Other operators need an explicit open flag for a missing side. An interval requires at least one finite bound.
- **Coverage and cutoff semantics** Point, range, during, since and until require coverage of the requested window for a full match. Before and after require the evidence window to lie wholly on the requested side for a full match. Overlap requires an established shared time. Partial positive support includes its guaranteed intersection when available. The answer policy decides later whether a partial result justifies a qualified answer.
- **Granularity and uncertainty** The finest query bound determines required precision. If an included evidence boundary is coarser, its bucket contributes only possible support. Interior days remain guaranteed. `NO_MATCH` requires disjoint possible evidence and query windows. Uncertain overlap, unresolved or approximate expressions, contradictory shapes, and unspecified finite bounds yield `UNKNOWN`. Keep per-endpoint precision for mixed ranges, especially when a year label can encode a decade boundary.
- **Authority** The owner authorized Phase 05 on 2026-11-23.

## Decisions applied in Phase 06

### D-014 — Grounded facts and conflict policy

- **Status** ACCEPTED.
- **Evidence linkage** Use caller-supplied subject, relation, candidate values, and claim spans from one document. Verify the exact slice, paragraph attribution when supplied, and one complete affirmative assertion. The literal predicate rules cover a small set of audited properties. Answer and time offsets retain source provenance, and evidence time requires a linked expression with established validity. Open-ended language and bare dates remain unresolved for evidence validity.
- **Conflict** Require an explicit reviewed exclusive scope, distinct reviewed object IDs, and a guaranteed common day within the query window. Trim coarser evidence boundary buckets for conflict proof. Equal reviewed IDs can refer to aliases. Missing cardinality, uncertain object identity, and possible overlap without guaranteed days produce an unknown finding. Facts disjoint from the query cannot establish a conflict for that query.
- **Relation metadata** TimeQA `pointwise` and `accumulate` describe generation. Preserve the mode as provenance. [Phase 00 relation audit](reports/dataset_audit/PHASE_00_AUDIT.md#relation-metadata)
- **Gate** Return fully matched, source-supported candidates when relevant supplied facts are consistent. Carry unresolved, partial and conflicting findings for the answerability layer. Confidence calibration and qualified-answer policy belong to Phase 07.
- **Authority** The owner authorized Phase 06 on 2026-11-23.

## Decisions applied in Phase 07

### D-015 — Strict temporal sufficiency and optional Dev confidence veto

- **Status** ACCEPTED.
- **Answer policy** Release a candidate only when exact supplied evidence verifies that value, its validity fully satisfies the requested operator at the required precision, and the consistency check passes. Abstain on partial or unresolved support, including coarse boundaries that leave overlap uncertain. Report established partial windows as comparison days when available. This release uses `ANSWER` and `ABSTAIN`.
- **Answerability status** Return `UNANSWERABLE` only when supplied scoped evidence establishes temporal disjointness for every supplied candidate. Treat incompleteness, unresolved or conflicting evidence, and confidence vetoes as `UNCERTAIN`. Runtime status is scoped to the supplied claims. TimeQA evaluation uses the audited normalized empty gold answer array and its verified `is_unanswerable` flag.
- **Confidence** Accept a margin from the pinned Phase 03 model for one top-span candidate when calibration is configured. Refit the margin operating point on document-disjoint Dev calibration rows using the D-011 objective. Report empirical calibration answerability rates above and at or below the threshold. The score can veto otherwise sufficient evidence. The unscored rule remains available, including for multiple verified values.
- **Evidence** Measure the confidence signal on separate Dev reporting documents and measure the combined policy on labeled synthetic fixtures. The calibration sample contains three gold unanswerable rows. The rates are descriptive and sparse.
- **Authority** The owner authorized Phase 07 on 2026-11-23.

## Decisions applied in Phase 08

### D-016 — Offline single-document service and CLI

- **Status** ACCEPTED.
- **Input** Expose `tcaqa.pipeline.answer_question` for the canonical question request. `tcaqa ask` reads one UTF-8 file and one English question. Optional paragraph metadata must correspond to exact, nonoverlapping source slices.
- **Extraction** Resolve scope from supported English question templates and propose claim hypotheses from complete, literal source statements. Use the Phase 06 verifier to establish support and the Phase 07 policy to release answers. Keep potentially relevant unresolved statements visible and abstain on them. Returned rule-mode answer text comes from a cited positive match.
- **Cardinality** Treat explicit award receipt (`P166`) as multi-valued. The TimeQA audit recorded simultaneous award values. Leave cardinality unknown for automatically extracted roles, teams, and employers. Reviewed exclusivity and object identity remain available through the supplied-claims verifier interface.
- **Neural mode** Offer the pinned offline MiniLM as an optional top-span scorer. Its exact occurrence must be among verified temporal matches, and other scoped statements stay visible to consistency checking. The optional Dev calibration must match the local model, tokenizer, runtime packages, and scoring settings. The rules path preserves multiple verified values.
- **Scope** CLI outputs readable text or the existing canonical result with an evidence wrapper. Partial validity still triggers abstention under D-015. TimeQA benchmark evaluation belongs to Phase 09.
- **Authority** The owner authorized Phase 08 on 2026-11-23.

## Decisions applied in Phase 09

### D-017 — Frozen TimeQA evaluation and ablation protocol

- **Status** ACCEPTED.
- **Freeze** Record source and data provenance, the pinned MiniLM environment, and the Phase 07 Dev threshold before reading Test rows. Use official Test and Human Test files for final reporting. The production pipeline receives only the question and source document.
- **Coverage** Run the rule-based pipeline and its temporal and consistency ablations on every held-out row. Use 32 fixed, label-independent rows per file for the matched MiniLM comparison within the available CPU budget. The evaluator supports a separate exhaustive neural run.
- **Comparisons** Share each top span and model margin across neural variants. Remove one release requirement at a time where defined. Disabling temporal extraction retains strict sufficiency and therefore blocks temporal release. Removing evidence-based abstention produces the same output as standard QA in the single-span comparison.
- **References** Use benchmark gold answers and offsets for QA and evidence metrics. Use generated template slots for original temporal-cue extraction and hand-labeled fixtures for temporal match and consistency. Report Human Test separately, pair its shared IDs where gold answer sets agree, and record the audit's two known cross-split group exclusions as a sensitivity view.
- **Authority** The owner authorized Phase 09 on 2026-11-23.

## Decisions applied in Phase 10

### D-018 — Deliver the research handoff with the acceptance blocker recorded

- **Status** ACCEPTED.
- **Handoff** Document the Windows setup, local CLI examples, dataset and model notices, and full replay from the source archive through Dev calibration and Test evaluation.
- **Reproducibility** Preserve LF for frozen Python sources, schemas, the archived configuration, and the demo fixture. Distinguish byte-identical replay from a locally frozen experiment whose runtime fingerprint differs.
- **Acceptance** Keep the project-level gate open because both strict TimeQA tracks had zero coverage. Record Phase 10 as blocked at acceptance once the documentation and validation are delivered. Continue to use the frozen run as the historical result.
- **Authority** The owner authorized Phase 10 on 2026-11-23.

## Temporal Knowledge Graph Builder pivot

### D-019 — Start with a single-article graph pilot

- **Status** Accepted for the first implementation on 2026-11-25.
- **Product direction** Build temporal graphs from English TimeQA documents. The first entry point emits document-scoped nodes and edges with time and source evidence. TimeQA annotations are reserved for future supervised development and evaluation. The graph builder reads the title and article text at inference.
- **Pilot** Use a deterministic baseline for a few explicit relation and time patterns. Demonstrate two independently dated facts in a real Dev article. Retain the frozen QA package modules and evaluation artifacts as the historical reference.
- **Open** The broad relation extractor, graph evaluation protocol, UI, and revised product acceptance criteria need their own decisions after the pilot.

### D-020 — Expose the graph pilot through a local browser demo

- **Status** Accepted for the demo on 2026-11-26.
- **Scope** Serve a single-document demo on loopback with the existing graph builder. Use and label a TimeQA Dev example when available, a synthetic example, or pasted English text with a subject name.
- **Interaction** Allow year filtering and source inspection for each edge. The filter projects existing source intervals to calendar years. The UI highlights literal time cues when present in a quote.
- **Implementation** Use a standard-library Python HTTP server and packaged HTML, CSS, and JavaScript assets for local use.

### D-021 — Measure graph annotation agreement on official Dev

- **Scope** Use all official Dev articles for the first descriptive baseline. Build graphs from each distinct document's title and text. Use annotation records to derive references only. Keep a document-disjoint development and final evaluation protocol for later model selection.
- **Scoring** Score unique document–subject–relation–object keys within annotated document–relation pairs using normalized exact text. Score exact normalized endpoint pairs in addition to triples. Nonempty targets with unusable dates still contribute triple references. Calendar overlap and exact source-slice counts are diagnostics.
- **Interpretation** TimeQA annotations cover selected facts. Review output against the document to establish the validity of predictions absent from annotations.

### D-022 — Index official articles and prepare document-disjoint Train examples

- **Catalogue** Index the three official annotation files locally by page ID and require identical paragraph text when an ID repeats. The UI fetches individual article text on selection and runs the graph baseline from that text.
- **Preparation** Exclude Train articles that share a page ID or exact joined text with Dev or Test. Retain positive Train object offsets and annotated periods as distinct fields. Record same-sentence date alignment as a diagnostic and sample unresolved cases for source review.
- **Open** A pretrained experiment and any subsequent fitting require checkpoint and runtime selection. Downloads are pending owner approval.

### D-023 — Pilot local MiniLM and NER in graph extraction

- **Scope** The owner approved the pinned MiniLM, DistilBERT-NER, and CPU dependency downloads on 2026-11-26. Enable local model inference through the graph CLI, web server, and Dev evaluator.
- **Candidate and evidence policy** Select explicit temporal clauses for the initial four relation types. NER prioritizes contexts with relevant named entities within the inference budget. MiniLM supplies candidate object spans, which must match the grounded clause before building graph edges.
- **Evaluation** Compare rule, MiniLM, and NER plus MiniLM on official Dev as a descriptive baseline. Keep the rule engine as the default while context selection is limited.

## Decision template

```text
### D-XXX — Short title
- Status: PROPOSED / ACCEPTED / REJECTED / SUPERSEDED
- Date:
- Context:
- Decision:
- Alternatives:
- Rationale:
- Consequences:
- Owner approval:
```
