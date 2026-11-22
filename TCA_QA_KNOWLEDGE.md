# TCA-QA Knowledge Base
## Temporal Consistency-Aware Question Answering

**Document type:** Project knowledge-transfer / agent context  
**Status:** Initial agreed project specification  
**Intended audience:** AI agents, developers, NLP researchers, and project collaborators  
**Last updated:** 2026-11-23  
**Primary language of the system:** English

---

## 1. Purpose of This Document

This file is the shared knowledge base for the **Temporal Consistency-Aware Question Answering (TCA-QA)** project. It is intended to be provided to other AI agents so they can continue the project with a consistent understanding of its purpose, agreed scope, technical direction, dataset, architecture, evaluation plan, and unresolved questions.

Treat this document as the project's working source of truth. Preserve explicit decisions unless the project owner changes them. Do not silently reinterpret a proposal as an approved decision.

### 1.1 How to read decision status

The document uses the following labels:

- **[AGREED]** Explicitly selected or accepted by the project owner.
- **[RECOMMENDED]** A design recommendation made during project discussion, accepted as the project's current direction unless later revised.
- **[PROPOSED]** A candidate design that still needs discussion or validation.
- **[VERIFY]** A dataset or implementation detail reported during earlier analysis that must be independently checked against the actual repository/files before it is used as a hard fact.
- **[OPEN]** An unresolved question or decision.

---

## 2. Project Identity

### 2.1 Project title

**Temporal Consistency-Aware Question Answering (TCA-QA)**

### 2.2 Project summary

TCA-QA is a temporal question-answering system that checks whether a candidate answer is supported by evidence that is valid during the time period requested by a question. It should not answer solely because a passage contains a plausible answer string. It must consider temporal expressions, the validity intervals of facts, the relationship between intervals, evidence sufficiency, and possible conflicts.

The system should be able to:

1. Extract temporal constraints from a question.
2. Extract temporal information associated with facts in a document.
3. Represent facts together with their validity intervals and supporting evidence.
4. Reason over temporal intervals.
5. Verify whether candidate answers are temporally and evidentially consistent.
6. Detect whether the available evidence is sufficient to answer.
7. Abstain when the evidence does not support a reliable answer, and explain why.

### 2.3 Core principle

> A fact can be correct for one period and incorrect or unsupported for another period. TCA-QA must verify that an answer is valid for the requested time, not merely that the answer appears in the document.

### 2.4 Intended decision outcomes

The system should support three high-level outcomes:

- **ANSWER:** The available evidence supports the answer for the requested temporal constraint.
- **QUALIFIED_ANSWER:** The evidence supports an answer only for part of the requested period, or the answer needs an explicit temporal qualification.
- **ABSTAIN:** Evidence is missing, insufficient, ambiguous, temporally invalid, or involved in an unresolved conflict.

The exact policy for partial-period answers and interval boundaries remains subject to formal specification and testing.

---

## 3. Agreed Project Decisions

The following decisions were explicitly selected by the project owner.

| Decision | Agreed choice |
|---|---|
| System scope | **[AGREED] Single-document QA** |
| Technical approach | **[AGREED] Hybrid Neuro-Symbolic** |
| Initial system language | **[AGREED] English** |
| Primary dataset direction | **[RECOMMENDED] TimeQA** |
| Core product emphasis | Temporal validity, consistency verification, answerability, and evidence-based abstention |
| Development mode | Incremental, modular development; do not implement all modules at once |

### 3.1 What single-document QA means

The initial system answers questions using one supplied/source document or one document context associated with a TimeQA example. It does not initially retrieve and reconcile evidence from an unrestricted collection of documents.

This scope is deliberate. It keeps evidence provenance and temporal evaluation manageable and allows the project to focus on temporal understanding and verification.

### 3.2 What hybrid neuro-symbolic means

The system combines:

- **Neural/NLP components** for language understanding, entity/relation identification, temporal expression recognition, and answer/evidence extraction.
- **Symbolic/deterministic components** for interval normalization, interval comparison, temporal validity checks, consistency rules, and decision logic.

Do not force every subproblem into a large language model. Deterministic interval operations should be handled by explicit, testable code.

### 3.3 What English-first means

The initial dataset and system use English. Do not add Indonesian or bilingual support to the MVP unless the project owner explicitly expands the scope.

---

## 4. Problem Definition and Scope

### 4.1 Problem

Conventional QA systems can return an answer that is textually plausible but temporally wrong. For example, a person may have held Position A during 2010–2013 and Position B during 2013–2017. A question about 2015 should not be answered with Position A simply because Position A appears first or is retrieved strongly.

A second failure mode occurs when a question asks about a period for which the document contains no supporting evidence. A QA model may still produce a confident answer by extrapolating from nearby facts. TCA-QA must avoid unsupported extrapolation.

A third failure mode occurs when evidence conflicts. The system should detect unresolved conflicts rather than arbitrarily selecting one candidate.

### 4.2 In scope for the initial version

- Single-document/context QA.
- English questions and documents.
- Explicit and selected implicit temporal expressions represented in the dataset.
- Temporal interval extraction and normalization.
- Fact/evidence representation.
- Interval-based temporal reasoning.
- Relation-aware consistency verification.
- Answerability detection.
- Evidence-based abstention with an explanation.
- Evaluation using TimeQA and carefully designed additional tests.

### 4.3 Out of scope for the initial version

- Open-web search or unrestricted multi-document retrieval.
- Full temporal RAG over live news streams.
- Guaranteeing that a document reflects the latest real-world state.
- Multilingual QA.
- Reinforcement learning as a required first implementation.
- Treating an LLM's self-reported confidence as sufficient evidence.
- Automatically resolving all source conflicts using recency without publication-time metadata.

These may be future extensions, not MVP requirements.

---

## 5. Dataset Knowledge: TimeQA

### 5.1 Dataset identity

The project dataset archive is named `Time-Sensitive-QA-main.zip`. Earlier discussion identified it as the **TimeQA** repository/dataset associated with the paper:

**“A Dataset for Answering Time-Sensitive Questions”** (NeurIPS 2021), by Wenhu Chen, Xinyi Wang, and William Yang Wang.

This dataset is appropriate because it contains questions whose answers depend on temporal constraints and includes Easy/Hard question variants.

**Important:** The archive must be inspected directly before implementation. Dataset statistics and edge-case counts recorded in previous discussion are not yet treated as authoritative in this knowledge file; see Section 5.7.

### 5.2 Repository structure previously observed/reported

The earlier repository review described the following high-level structure. Verify exact paths and filenames against the supplied archive before relying on this list.

```text
Time-Sensitive-QA-main/
├── dataset/
│   ├── annotated_train.json
│   ├── annotated_dev.json
│   ├── annotated_test.json
│   ├── human_annotated_train.json
│   ├── human_annotated_test.json
│   ├── train.easy.json.gzip
│   ├── train.hard.json.gzip
│   ├── dev.easy.json
│   ├── dev.hard.json
│   ├── test.easy.json
│   ├── test.hard.json
│   ├── human_train.easy.json.gzip
│   ├── human_train.hard.json.gzip
│   ├── human_test.easy.json
│   └── human_test.hard.json
├── BigBird/
├── FiD/
├── Process.ipynb
├── relations.json
├── utils.py
├── README.md
└── LICENSE
```

The repository was also reported to include baseline implementations using BigBird and Fusion-in-Decoder (FiD). Treat them as reference baselines, not mandatory choices.

### 5.3 QA record schema previously observed

A representative QA record was reported in this general shape:

```json
{
  "idx": "/wiki/Knox_Cunningham#P39#0",
  "question": "Which position did Knox Cunningham hold from May 1955 to Apr 1956?",
  "context": "...",
  "targets": [
    "Ulster Unionist MP for South Antrim"
  ],
  "from": [2162],
  "end": [2197],
  "paragraphs": [
    {
      "title": "Knox Cunningham",
      "text": "..."
    }
  ]
}
```

Reported field meanings:

| Field | Meaning |
|---|---|
| `idx` | Example/fact identifier; may encode page, relation, and segment index |
| `question` | Natural-language question |
| `context` | Source context/document text |
| `targets` | Gold answer(s); an empty target may encode an unanswerable question |
| `from` | Character start offset(s) for answer span(s) in context |
| `end` | Character end offset(s) for answer span(s) in context |
| `paragraphs` | Paragraph-level representation of the context |

**Critical distinction:** `from` and `end` are answer-span offsets, not temporal interval endpoints. Never confuse these fields with a fact's valid-from and valid-to times.

The exact offset convention (inclusive/exclusive end) must be checked in the repository preprocessing/evaluation code before implementing span extraction.

### 5.4 Annotated fact schema previously observed

A representative annotation was reported in this general shape:

```json
{
  "index": "/wiki/Knox_Cunningham#P39",
  "type": "P39",
  "link": "/wiki/Knox_Cunningham",
  "questions": [
    [
      ["May 1955", "Apr 1956"],
      [
        {
          "para": 7,
          "from": 64,
          "end": 99,
          "answer": "Ulster Unionist MP for South Antrim"
        }
      ]
    ]
  ],
  "paras": []
}
```

Reported field meanings:

| Field | Meaning |
|---|---|
| `index` | Entity/page plus relation identifier |
| `type` | Relation identifier, e.g. a Wikidata property code |
| `link` | Source page reference |
| `questions` | Temporal segment(s) and associated answer annotations |
| `paras` | Paragraphs/headings or paragraph-level source material |
| `para` | Paragraph index |
| `from`, `end` | Answer character offsets within the annotated paragraph, subject to verification |
| `answer` | Annotated answer string |

The precise nesting and semantics of `questions` and `paras` must be verified in the actual files and `Process.ipynb` before writing loaders.

### 5.5 Easy, Hard, and human-paraphrased data

Earlier analysis described the following broad interpretation:

- **Easy:** often contains explicit temporal intervals or relatively direct temporal constraints.
- **Hard:** includes more challenging temporal forms and reasoning such as `before`, `after`, `between`, and other temporal formulations.
- **Human-paraphrased:** provides more naturally phrased questions and can be used to test robustness to linguistic variation.

Do not assume that Easy and Hard are fully independent datasets. Inspect IDs and contexts to determine overlap and the precise construction of each split.

Human-paraphrased examples may be useful for robustness evaluation, but check whether the underlying facts/examples overlap with the main train/dev/test data. Do not describe Human Test as fully independent unless this is demonstrated.

### 5.6 Unanswerable and multiple-answer examples

Earlier review reported that an empty answer target, e.g. `targets: [""]`, is used for some unanswerable examples. Verify this convention and any alternative encodings in every split.

The dataset may contain multiple valid answers for a question. Therefore:

- Do not assume every question has exactly one answer.
- Use set-aware answer comparison where appropriate.
- Do not flag different answers as contradictory merely because their strings differ.
- Consider relation semantics/cardinality when checking whether simultaneous values constitute a conflict.

### 5.7 Dataset facts requiring verification

The previous conversation included numerical claims about record counts, relation distributions, temporal annotation distributions, duplicate entities/relations across splits, malformed intervals, human-paraphrase parsing failures, and answer-span validation.

**These values must be independently recomputed from the actual archive before being used in a report, implementation decision, or paper.** Do not copy them as verified facts.

Verification checklist:

1. List archive contents and exact file sizes.
2. Load all JSON and gzip files safely.
3. Count records by split and question type.
4. Check unique IDs, duplicate IDs, and overlapping entity/relation groups across splits.
5. Inspect all target encodings, including empty and multiple answers.
6. Validate every answer span against its source context.
7. Reconstruct annotated temporal intervals from annotation files.
8. Check date normalization failures, reversed intervals, unknown/open endpoints, and approximate dates.
9. Inspect Easy/Hard construction in `Process.ipynb`.
10. Inspect `relations.json`, including relation `mode` semantics.
11. Determine whether the annotation files can supply gold evidence/temporal labels for dev and test.
12. Check whether human-paraphrased examples overlap with main split facts.
13. Record all findings in a reproducible dataset audit report.

A previous analysis reported a small number of repeated entity/relation groups across splits and some malformed or unusual date values. Treat these as leads for the audit, not as confirmed final results.

### 5.8 Important dataset limitation: valid time vs publication time

The dataset appears to encode when facts are valid (often called **valid time**). It does not necessarily provide the document publication/observation time required to establish which source is newest.

Therefore, the MVP should be described as **document-grounded temporal QA**, not as a system that guarantees the latest real-world answer.

Do not infer source recency from the fact's valid-time interval. If publication-time reasoning is added later, it requires suitable metadata such as `published_at` or `observed_at`.

---

## 6. Core System Architecture

### 6.1 Architectural approach

**[AGREED] Hybrid Neuro-Symbolic architecture.**

High-level pipeline:

```text
User Question + Single Context Document
                  |
                  v
        1. Question Understanding
                  |
                  v
      2. Query Temporal Extraction
                  |
                  v
       3. Evidence / Fact Extraction
                  |
                  v
      4. Temporal Fact Representation
                  |
                  v
       5. Temporal Reasoning Engine
                  |
                  v
    6. Consistency + Answerability Checks
                  |
                  v
          Evidence Decision Gate
              /          \
             v            v
          ANSWER        ABSTAIN
             |
             v
     Evidence-grounded response
```

A `QUALIFIED_ANSWER` outcome may be emitted when the evidence supports only a bounded/subset period and the response explicitly states that limitation.

### 6.2 Module 1 — Question Understanding

**Purpose:** Parse the question into structured semantic components.

Expected information:

- Entity or subject.
- Relation being asked about.
- Temporal operator/intent.
- Requested time point or interval.
- Optional answer type or expected granularity.

Example:

Question:  
`Which position did Knox Cunningham hold from May 1955 to Apr 1956?`

Possible structured output:

```json
{
  "entity": "Knox Cunningham",
  "relation": "position held",
  "temporal_operator": "between",
  "time_start": "1955-05",
  "time_end": "1956-04",
  "time_granularity": "month"
}
```

This is an illustrative target representation, not a dataset-native schema.

Candidate methods:

- Rule-based question parsing for known TimeQA templates.
- Named Entity Recognition.
- Relation classification, potentially using relation metadata/templates.
- A pretrained transformer or LLM as an optional parser for more varied wording.

The system must retain the original question and parsed output so parsing errors can be inspected.

### 6.3 Module 2 — Temporal Interval Extraction

Extract temporal expressions from both:

1. The **question** (query interval/constraint).
2. The **document evidence** (fact validity interval).

Candidate expressions include:

- `in 2010`
- `from 2010 to 2015`
- `between 2010 and 2015`
- `before 2010`
- `after 2010`
- `early 1980s`
- `late 1980s`
- `since 2010`
- `prior to 2010`

The parser should preserve uncertainty and granularity. A year-only expression must not be silently converted into an exact day.

Suggested normalized representation:

```json
{
  "start": "2010",
  "end": "2015",
  "granularity": "year",
  "operator": "between",
  "is_approximate": false,
  "is_open_start": false,
  "is_open_end": false,
  "confidence": 0.95
}
```

The fields and confidence calibration are proposed and may be revised.

Potential methods:

- Rule-based extraction/normalization.
- HeidelTime or another TIMEX3-capable temporal tagger as a reference/alternative.
- Custom parser for dataset-specific temporal templates.
- Transformer/LLM assistance for difficult expressions, with deterministic validation afterward.

### 6.4 Module 3 — Evidence and Temporal Fact Extraction

Convert document statements and dataset annotations into structured fact records.

Suggested internal representation: **Temporal Evidence Record (TER)**.

```json
{
  "subject": "Knox Cunningham",
  "relation": "position held",
  "object": "Ulster Unionist MP for South Antrim",
  "valid_from": "1955-05",
  "valid_to": "1956-04",
  "time_granularity": "month",
  "evidence": {
    "document_id": "example-document",
    "paragraph_id": 7,
    "start_char": 64,
    "end_char": 99,
    "text": "Ulster Unionist MP for South Antrim"
  },
  "extraction_confidence": 0.95,
  "source": "dataset_annotation"
}
```

This schema is a design proposal. It must not be confused with the original TimeQA JSON schema.

Every answerable fact should ideally be connected to:

- Subject/entity.
- Relation.
- Object/value.
- Valid-time interval or explicit unknown/open boundary.
- Evidence text.
- Document and paragraph/span provenance.
- Extraction method and confidence.
- Temporal granularity and uncertainty.

Do not invent a validity interval when the document does not support one. Unknown temporal boundaries should remain unknown.

### 6.5 Module 4 — Temporal Reasoning Engine

Use deterministic interval operations to decide whether a fact's validity interval satisfies the query's temporal constraint.

Relevant temporal relations include Allen's interval algebra:

- Before / after.
- Meets / met-by.
- Overlaps / overlapped-by.
- During / contains.
- Starts / started-by.
- Finishes / finished-by.
- Equals.

The engine should support query operators such as:

- At/in a point or period.
- Between two bounds.
- Before a bound.
- After a bound.
- During/overlapping an interval.
- Approximate or coarse-grained intervals, when supported.

Important design rules:

1. Define interval endpoint conventions explicitly.
2. Preserve temporal granularity.
3. Do not treat unknown boundaries as known.
4. Distinguish a fact that is false from a fact for which the document provides no evidence.
5. Support multiple valid objects where relation semantics permit them.
6. Do not extrapolate a fact beyond its evidence-supported interval.

**[OPEN]** Decide whether internal intervals are closed, half-open, or represented with explicit boundary inclusivity. The decision must be consistent with TimeQA annotation semantics and documented in tests.

### 6.6 Module 5 — Consistency Verification

Check whether the proposed answer, supporting evidence, and temporal constraint agree.

Minimum verification dimensions:

1. **Temporal validity:** Does the evidence interval satisfy the requested temporal constraint?
2. **Evidence support:** Does the cited text actually support the candidate answer and relation?
3. **Cross-question consistency:** Do related questions about the same entity/relation and compatible times produce coherent answers?
4. **Conflict detection:** Are incompatible facts supported for overlapping intervals?
5. **Relation cardinality/semantics:** Can multiple values validly coexist for this relation?

Do not equate answer variation with contradiction.

Example of a valid change:

- Position A: 2010–2013.
- Position B: 2013–2017.

These facts are not inconsistent merely because the object changes over time.

Potential conflict:

- Person A and Person B are both said to hold an exclusive single-holder role during the same period, with no evidence explaining the overlap.

This should be flagged for review or abstention, not arbitrarily resolved.

A relation's `mode` or metadata may help, but it must be inspected and understood before it is used as a cardinality rule.

### 6.7 Module 6 — Answerability Detection

Determine whether the available document evidence is sufficient to answer the question.

Potential signals:

- A candidate answer was extracted.
- The candidate is linked to the requested entity and relation.
- The temporal interval matches the query.
- Evidence text supports the candidate.
- The evidence has sufficient temporal precision.
- No unresolved contradiction invalidates the answer.
- The requested interval is covered sufficiently for the intended answer type.

A supervised answerability classifier can be trained using dataset answerability labels after their exact encoding is audited.

Do not use model confidence alone as the answerability decision.

### 6.8 Module 7 — Evidence-Based Decision Gate / Abstention

Combine answerability, temporal matching, evidence support, consistency, and calibrated confidence.

Illustrative policy:

| Condition | Decision |
|---|---|
| Strong evidence, valid temporal match, no unresolved conflict | ANSWER |
| Evidence supports only a clearly identifiable subset of the requested period | QUALIFIED_ANSWER, if policy allows |
| No evidence for requested time | ABSTAIN |
| Candidate answer is outside its validity interval | ABSTAIN |
| Evidence is too imprecise for the requested granularity | ABSTAIN or qualified response |
| Unresolved conflict among incompatible facts | ABSTAIN |
| Question parsing is materially ambiguous | ABSTAIN or request clarification, depending on interface policy |

The decision gate should return structured reasons, not only a boolean.

Illustrative output:

```json
{
  "decision": "ABSTAIN",
  "reason_code": "INSUFFICIENT_TEMPORAL_EVIDENCE",
  "requested_interval": {
    "start": "2022",
    "end": "2022",
    "granularity": "year"
  },
  "available_evidence_interval": {
    "start": "2018",
    "end": "2020",
    "granularity": "year"
  },
  "explanation": "The document supports the position only from 2018 to 2020 and provides no evidence for 2022."
}
```

This is illustrative, not a final API contract.

---

## 7. Temporal Data Model and Important Semantics

### 7.1 Valid time vs transaction/publication time

The MVP focuses on **valid time**: when a fact is true according to the document/annotation.

Do not confuse this with:

- Publication time: when the document was published.
- Observation time: when the system acquired the information.
- System/transaction time: when the database stored the fact.

The dataset may not provide publication/observation timestamps. Therefore, the MVP cannot guarantee the latest real-world state.

### 7.2 Temporal precision

Preserve whether a date is represented at:

- Year precision.
- Month precision.
- Day precision, if encountered.
- Approximate decade/part-of-decade precision.

Do not fill missing month/day components with exact values. If internal calculations require canonical bounds, store the original expression and a precision marker alongside the normalized form.

### 7.3 Open and unknown intervals

Represent these cases separately:

- Known open interval (e.g. “since 2010” with no known end).
- Unknown start.
- Unknown end.
- Missing temporal evidence.
- Approximate interval.

These states are not interchangeable.

### 7.4 Interval boundary policy

**[OPEN]** Formalize how expressions such as “between 2010 and 2015”, “from 2010 to 2015”, “before 2010”, and “after 2010” treat endpoints. Do not assume all natural-language forms have identical inclusivity.

### 7.5 Multiple answers

Use set-aware answer evaluation and relation-aware consistency logic. Multiple simultaneous answers may be correct for non-exclusive relations. The system must not impose a single-value assumption globally.

---

## 8. Suggested Technology and Model Strategy

These are recommendations, not locked technology choices.

| Component | Candidate approach |
|---|---|
| Data processing | Python, JSON/gzip tooling, pandas where useful |
| Question parsing | Rules + pretrained transformer; optional LLM fallback |
| Entity extraction | spaCy or transformer-based NER |
| Relation extraction | Classifier/rules using TimeQA relation templates |
| Temporal extraction | Custom rules, HeidelTime/TIMEX3-capable tools |
| Evidence extraction | Extractive QA model |
| Long context | Paragraph chunking/retrieval; BigBird as a repository baseline |
| Temporal reasoning | Custom Python interval engine |
| Consistency verification | Deterministic rules + relation-aware checks |
| Answerability | Supervised classifier |
| Confidence calibration | Validation-set calibration, threshold selection |
| Response generation | Evidence-grounded templates initially; optional LLM for phrasing |
| Interface | Decide after core pipeline is evaluated |

### 8.1 Model candidates

- **BigBird:** relevant repository baseline for long-document QA; inspect implementation and environment before adopting.
- **RoBERTa/DeBERTa:** possible candidates for classification or extractive QA with chunking.
- **HeidelTime:** reference/candidate temporal expression extraction and normalization.
- **LLM:** optional support for difficult language parsing or explanation generation. It must not bypass deterministic temporal/evidence verification.

Do not train all components from scratch unless there is a clear experimental reason.

### 8.2 Recommended implementation principle

First build a deterministic, inspectable pipeline and baseline. Then add learned modules where they measurably improve performance. Keep intermediate representations and decision reasons visible for debugging and evaluation.

---

## 9. Evaluation Plan

### 9.1 Data usage

Proposed use:

| Split | Intended use |
|---|---|
| Main Train Easy/Hard | Training |
| Main Dev Easy/Hard | Model selection and threshold tuning |
| Main Test Easy/Hard | Final held-out evaluation |
| Human Train | Optional robustness/augmentation experiments |
| Human Test | Paraphrase robustness evaluation, subject to overlap audit |
| Additional consistency test | Grouped entity-relation and temporal counterfactual tests |

Do not use test data for training or threshold tuning.

Retain the official split for comparability, but consider an additional leakage-aware split/evaluation if repeated entity/relation groups cross splits.

### 9.2 Baselines and proposed system

At minimum, compare:

1. **Standard QA baseline:** answer extraction/generation without temporal verification.
2. **Temporal QA baseline:** QA plus temporal extraction and interval matching.
3. **Full TCA-QA:** temporal QA plus consistency verification, answerability detection, and evidence-based abstention.

### 9.3 Ablation study

Disable one component at a time:

- Without temporal reasoning.
- Without consistency verification.
- Without answerability classifier.
- Without evidence-based abstention.
- Full system.

This tests whether each component contributes measurable value.

### 9.4 Metrics

| Capability | Candidate metrics |
|---|---|
| Answer quality | Exact Match (EM), token-level F1 |
| Temporal extraction | Precision, Recall, F1; interval exact/overlap measures as appropriate |
| Temporal reasoning | Temporal validity accuracy; operator-specific accuracy |
| Consistency verification | Precision/Recall/F1 for conflict and consistency labels; false-conflict rate |
| Answerability | Precision, Recall, F1, AUROC |
| Abstention | Abstention precision/recall, coverage, selective risk, AURC |
| Evidence | Evidence span precision/recall/F1 or evidence retrieval recall |
| Robustness | Performance on human paraphrases and temporal counterfactual tests |

Define each metric operationally before reporting results. For example, “temporal validity accuracy” must specify the gold interval source and how partial overlap is scored.

### 9.5 Coverage-risk trade-off

The system must not achieve low error merely by abstaining on nearly every question.

Evaluate the relationship between:

- **Coverage:** proportion of questions answered.
- **Selective risk:** error rate among answered questions.

Report a risk-coverage curve and an appropriate summary such as AURC where feasible.

### 9.6 Additional targeted test sets

Build controlled tests for:

1. Temporal counterfactuals: keep entity/relation fixed and vary the queried year/period.
2. Temporal boundaries: test immediately before, at, and after interval endpoints.
3. Missing evidence: query periods outside all documented intervals.
4. Conflicting evidence: inject or identify incompatible overlapping facts.
5. Multiple valid answers: test relations that allow simultaneous values.
6. Granularity mismatch: ask for month-level detail when only year-level evidence exists.
7. Paraphrase robustness: vary temporal wording without changing meaning.

Keep synthetic tests clearly labelled as synthetic; do not mix them silently with original benchmark results.

---

## 10. Product Behavior and Response Design

A useful TCA-QA response should expose enough information to make its decision auditable.

Suggested response fields:

- Decision: ANSWER / QUALIFIED_ANSWER / ABSTAIN.
- Answer, if available.
- Requested temporal constraint.
- Evidence-supported interval.
- Supporting evidence quotation/span.
- Source paragraph/document identifier.
- Consistency status.
- Answerability status.
- Abstention reason code and human-readable explanation, when relevant.

Example answer:

> **Answer:** Position B  
> **Requested time:** 2015  
> **Evidence interval:** 2013–2017  
> **Evidence:** “...served as Position B from 2013 to 2017...”  
> **Temporal check:** Valid  
> **Decision:** ANSWER

Example abstention:

> **Decision:** ABSTAIN  
> **Reason:** The document only supports the role during 2018–2020. It provides no evidence for 2022, so the system cannot establish who held the role in that year.

The system should never fabricate an evidence quotation or cite a paragraph that does not support the answer.

---

## 11. Development Roadmap

Develop incrementally. Do not build the full application before the data model and evaluation pipeline are stable.

### Phase 1 — Dataset Engineering and Audit

- Inspect archive and repository.
- Document schemas and split relationships.
- Validate answer spans.
- Audit answerability labels and multiple answers.
- Normalize temporal annotations without losing precision.
- Detect duplicates, leakage risks, and malformed/unusual intervals.
- Build reproducible loaders and dataset audit report.

**Exit criterion:** dataset schema and data-quality limitations are documented and reproducible.

### Phase 2 — Standard QA Baseline

- Implement a baseline QA pipeline.
- Establish EM/F1.
- Evaluate answerable and unanswerable cases.
- Inspect long-context handling.

**Exit criterion:** reproducible baseline results.

### Phase 3 — Temporal Understanding

- Parse question temporal constraints.
- Extract temporal expressions from evidence.
- Normalize intervals and preserve granularity.
- Create temporal fact records.

**Exit criterion:** temporal extraction can be evaluated independently.

### Phase 4 — Temporal Reasoning

- Implement interval comparison.
- Define endpoint semantics.
- Handle `in`, `between`, `before`, `after`, and other supported forms.
- Handle unknown/open/approximate intervals.
- Support multiple valid answers.

**Exit criterion:** deterministic unit tests and benchmark evaluation for temporal matching.

### Phase 5 — Consistency Verification

- Validate candidate answers against evidence intervals.
- Compare related facts and questions.
- Add relation-aware conflict checks.
- Distinguish legitimate changes from contradictions.

**Exit criterion:** consistency/conflict labels and evaluation tests.

### Phase 6 — Answerability and Abstention

- Train/evaluate answerability detection.
- Calibrate confidence on development data.
- Define decision thresholds and reason codes.
- Generate evidence-grounded abstention explanations.

**Exit criterion:** coverage-risk results and auditable decision outputs.

### Phase 7 — Integration and Product Evaluation

- Integrate modules into one pipeline.
- Run full benchmark and ablation experiments.
- Evaluate human paraphrases and targeted test sets.
- Build a user interface only after the core system is reliable.

**Exit criterion:** end-to-end reproducible system and final evaluation report.

---

## 12. Research References and Reading Direction

The following works were discussed as relevant. Verify exact bibliographic metadata, versions, and publication status before including them in a formal bibliography.

1. Chen, W., Wang, X., & Wang, W. Y. (2021). **A Dataset for Answering Time-Sensitive Questions.** NeurIPS.  
   Primary source for TimeQA dataset and baseline context.

2. Zhang, M., & Choi, E. (2021). **SituatedQA: Incorporating Extra-Linguistic Contexts into QA.** EMNLP.  
   Relevant to context-dependent answers, including temporal and geographic context.

3. **TimeBench: A Comprehensive Evaluation of Temporal Reasoning Abilities in Large Language Models.** ACL 2024.  
   Relevant to temporal reasoning categories and evaluation design.

4. **TIME: A Multi-level Benchmark for Temporal Reasoning of LLMs in Real-World Scenarios.** NeurIPS 2025.  
   Relevant to broader temporal reasoning evaluation.

5. **A Question Answering Dataset for Temporal-Sensitive Retrieval-Augmented Generation (ChronoQA).** Scientific Data 2025.  
   Relevant as a possible future multi-document/temporal-RAG direction, not an MVP requirement.

6. Rajpurkar, P., Jia, R., & Liang, P. (2018). **Know What You Don't Know: Unanswerable Questions for SQuAD.** ACL.  
   Foundational reference for unanswerable QA.

7. **When Silence Is Golden: Can LLMs Learn to Abstain in Temporal QA and Beyond?** (2026 preprint discussed in project conversation).  
   Relevant to abstention. Verify author list, arXiv version, and publication status before citing.

8. Strötgen, J., & Gertz, M. (2010). **HeidelTime: High Quality Rule-Based Extraction and Normalization of Temporal Expressions.**  
   Relevant to temporal expression extraction and normalization.

9. Allen, J. F. (1983). **Maintaining Knowledge about Temporal Intervals.** Communications of the ACM.  
   Foundational interval algebra reference.

10. Piryani et al. (2026). **It's High Time: A Survey of Temporal Question Answering.** ACL 2026, as discussed.  
    Verify final publication metadata before formal citation.

Do not claim that this project is the first temporal QA or abstention system. Position its contribution as an implementation and evaluation of an integrated hybrid pipeline for temporal validity, consistency verification, answerability, and evidence-based abstention on the selected dataset.

---

## 13. Current Open Questions

The following items require explicit decisions or experiments.

1. **Interval endpoint convention:** Are normalized intervals closed, half-open, or explicitly boundary-aware?
2. **Partial coverage policy:** When a query asks for 2010–2020 but evidence supports only 2010–2015, should the system return a qualified partial answer or abstain?
3. **Temporal granularity mismatch:** What should happen when the question requests a month but evidence only specifies a year?
4. **Implicit temporal language:** Which forms beyond the explicit TimeQA patterns are required in the MVP?
5. **Relation cardinality:** How will relation metadata be translated into rules for single-valued vs multi-valued facts?
6. **Cross-question consistency:** What grouping and gold-label procedure will define a consistency test?
7. **Answerability labels:** Are original empty-target conventions sufficient, or is a separate temporal sufficiency label required?
8. **Evidence scoring:** How should textual support, temporal match, and extraction confidence be combined?
9. **Confidence calibration:** Which calibration method and threshold-selection objective will be used?
10. **Model selection:** Which baseline QA model is feasible with available compute and repository dependencies?
11. **Interface:** Which framework, if any, should be used after the core pipeline is validated?
12. **Leakage-aware evaluation:** Should the project include an additional entity/relation-disjoint split alongside the official split?

Agents must not silently decide these on behalf of the project owner. They may propose options with evidence and trade-offs.

---

## 14. Instructions for Future AI Agents

When continuing this project, follow these rules:

1. Read this knowledge file before proposing implementation changes.
2. Preserve the agreed scope: **single-document QA, hybrid neuro-symbolic, English**.
3. Do not expand to multi-document RAG, multilingual support, or live web retrieval unless explicitly requested.
4. Do not begin coding or modify the project repository until the project owner approves implementation.
5. When working with the dataset, inspect the actual archive and source code. Do not rely only on this summary for exact schema details or counts.
6. Treat all numerical dataset claims from earlier conversation as **unverified until independently recomputed**.
7. Distinguish clearly between:
   - original dataset fields and labels,
   - proposed internal data structures,
   - model predictions,
   - deterministic reasoning outputs,
   - assumptions and unresolved design decisions.
8. Never confuse answer-span offsets (`from`, `end`) with temporal interval boundaries.
9. Preserve temporal granularity and uncertainty. Do not invent missing dates or extend a fact beyond its supported interval.
10. Do not treat different answers as contradictory without checking temporal intervals and relation semantics.
11. Do not use QA confidence alone to decide answerability.
12. Every non-abstained answer must be supported by evidence and pass the temporal checks.
13. Abstention should be explainable and should identify the missing/invalid/conflicting evidence where possible.
14. Keep train/dev/test separation strict. Do not tune on test.
15. Report coverage together with risk/error; a system that abstains on everything is not a successful QA system.
16. When making a new recommendation, label it as a recommendation until the project owner agrees.
17. Update this knowledge file when the project owner makes a material decision. Preserve a concise decision history rather than silently overwriting the rationale.

---

## 15. One-Paragraph Agent Brief

TCA-QA (Temporal Consistency-Aware Question Answering) is an English, single-document temporal QA project using a **Hybrid Neuro-Symbolic** approach and TimeQA as its primary dataset direction. The system must parse temporal constraints from questions, extract facts and evidence with validity intervals from the supplied document, reason over intervals deterministically, verify answer/evidence/temporal consistency, detect whether the evidence is sufficient, and abstain with an explanation when it is not. The project's differentiating emphasis is not merely generating an answer, but ensuring that the answer is supported for the requested time. The MVP is document-grounded and does not claim to guarantee the latest real-world information. Future agents must preserve the agreed scope, verify all dataset details against the actual archive, distinguish facts from proposals, and not begin implementation without the project owner's approval.

---

**End of knowledge file.**
