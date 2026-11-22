# Product Requirements Document — TCA-QA

**Version:** 0.1  
**Status:** Agreed direction; detailed policies to be finalized through phase gates  
**Product:** Temporal Consistency-Aware Question Answering

## 1. Product vision

Build an explainable English question-answering system that answers from one supplied document only when the answer is supported by evidence valid for the temporal constraint in the question. When evidence is missing, temporally invalid, too imprecise, or irreconcilably conflicting, the system must abstain and explain why.

## 2. Problem statement

Conventional QA may select a plausible answer because it appears in a passage, even when that fact belongs to a different time period. It may also hallucinate an answer when the document does not support the requested period. TCA-QA adds explicit temporal representations and a verification/decision layer before producing an answer.

## 3. Target users and use cases

### Primary user
A student/researcher or evaluator who asks temporal questions about a supplied English document and wants a traceable answer or an evidence-based abstention.

### Core use cases
1. Ask who held a role at a specified time.
2. Ask which fact applied during a time interval.
3. Ask about facts before or after a temporal boundary.
4. Receive multiple valid answers when the relation permits them.
5. Receive a qualified answer when only a clearly bounded portion is supported (subject to the final partial-coverage policy).
6. Receive an abstention explanation when the document does not support the requested period.
7. Inspect evidence spans and the temporal checks behind the decision.

## 4. Agreed scope

### In scope
- Single-document QA (paragraph chunking within the same document is allowed; cross-document retrieval is not).
- English questions and evidence.
- TimeQA as the primary benchmark/data source.
- Temporal interval extraction and normalization.
- Temporal fact/evidence representation.
- Deterministic interval reasoning.
- Relation-aware consistency verification.
- Answerability detection.
- Evidence-based abstention.
- Reproducible offline evaluation and a runnable demo interface.

### Out of scope for MVP
- Open-domain web search.
- Multi-document temporal RAG.
- Live freshness guarantees or publication-time ranking.
- Multilingual support.
- Mandatory reinforcement learning.
- Unsupported answer generation without traceable evidence.

## 5. Product principles

1. **Evidence before fluency:** a fluent answer is not sufficient.
2. **Time-aware validity:** answer candidates must match the requested temporal constraint.
3. **No temporal extrapolation:** do not carry a fact beyond its evidence-supported interval.
4. **Explicit uncertainty:** preserve unknown endpoints, approximate dates, and granularity.
5. **Relation-aware conflict detection:** changing values over time is not automatically a contradiction.
6. **Auditable decisions:** answer and abstention decisions must expose supporting evidence and reason codes.
7. **Reproducibility:** preprocessing, model versions, thresholds, seeds, and metrics must be recorded.

## 6. User-facing behavior

### 6.1 Input
The user provides:
- An English question.
- One document/context (plain text or a supported document representation).
- Optional document title/identifier.

The MVP must not silently fetch external documents.

### 6.2 Output
Every request returns a structured decision with:
- `decision`: `ANSWER`, `QUALIFIED_ANSWER`, or `ABSTAIN`.
- Candidate answer(s), if any.
- Parsed temporal constraint.
- Evidence span(s) and provenance.
- Temporal match status.
- Consistency status.
- Answerability status.
- Explanation or abstention reason code.

### 6.3 Decision behavior
- **ANSWER:** evidence supports the answer for the requested time and passes verification.
- **QUALIFIED_ANSWER:** only use when the system can state exactly which portion/time is supported and the policy permits partial answers.
- **ABSTAIN:** use when evidence is absent, insufficient, temporally invalid, ambiguous, too coarse, or conflicting.

Do not use model confidence alone to decide. The decision gate must include evidence and temporal validation.

## 7. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Accept a question and one document/context | Must |
| FR-02 | Parse entity, relation/answer intent, and temporal constraint | Must |
| FR-03 | Normalize supported temporal expressions while preserving granularity | Must |
| FR-04 | Extract candidate answer/evidence spans from the document | Must |
| FR-05 | Represent facts with subject, relation, object, valid-time, and evidence | Must |
| FR-06 | Compare query constraints and fact intervals deterministically | Must |
| FR-07 | Detect temporal mismatches and unsupported time ranges | Must |
| FR-08 | Detect conflicts using relation semantics/cardinality, not string inequality alone | Must |
| FR-09 | Detect answerability from evidence sufficiency | Must |
| FR-10 | Abstain with a reason code and explanation | Must |
| FR-11 | Return evidence provenance for every non-abstained answer | Must |
| FR-12 | Support multiple answers where gold data/relation semantics allow them | Must |
| FR-13 | Log model/preprocessing/config versions for reproducibility | Should |
| FR-14 | Provide CLI/API demo for repeatable evaluation | Must |
| FR-15 | Provide a lightweight interactive UI after core correctness is established | Should; exact framework after Phase 00 |

## 8. Non-functional requirements

- Deterministic interval engine for identical normalized inputs.
- Clear module boundaries and typed internal contracts.
- Unit tests must run without downloading large model weights.
- Model inference/training must be configurable and resource-aware.
- Dataset processing must be reproducible and must not mutate raw files.
- Evaluation must preserve train/dev/test boundaries.
- Error states and abstention reasons must be inspectable.
- Documentation must explain setup, execution, evaluation, limitations, and model requirements.

## 9. Success criteria

The project is successful when:
1. The complete pipeline accepts one document and one question.
2. It produces structured temporal and evidence representations.
3. The interval engine passes all agreed boundary/operator unit tests.
4. Every returned answer has evidence that supports both the answer and the requested time.
5. Unsupported temporal questions are abstained on according to the calibrated policy.
6. Legitimate changes across different intervals are not incorrectly marked as contradictions.
7. Multi-answer cases are handled without forced single-answer assumptions.
8. The evaluation report includes answer quality, temporal extraction/reasoning, consistency, answerability, coverage, and selective risk.
9. Baselines and ablations are reproducible.
10. All project-level Definition of Done requirements are satisfied.

No arbitrary target accuracy is set before the dataset audit and baseline. Establish measurable targets after Phase 03 using validation results and the project's available compute.

## 10. Constraints and assumptions

- TimeQA is the initial data source; exact raw schema and labels must be audited.
- The supplied TimeQA repository contains historical baseline code with legacy dependency versions. Do not blindly install those dependencies into the new environment.
- The dataset primarily supplies valid-time evidence; publication/observation time may be unavailable.
- The system therefore makes claims about the supplied document's evidence, not guaranteed current real-world truth.
- Initial model stack and interface framework are not locked until Phase 00.

## 11. MVP release boundary

MVP means a reproducible Python pipeline and CLI/demo that can:
- Load one normalized example/document.
- Parse a temporal question.
- Extract or consume evidence facts.
- Run interval reasoning and consistency checks.
- Decide answerability and abstention.
- Return answer/evidence/reason.
- Run automated tests and benchmark evaluation.

A polished frontend, multi-document retrieval, external web access, and production deployment are not MVP blockers.
