# TCA-QA Data Contracts

**Status:** Proposed canonical internal contracts. These are not claims about the raw TimeQA schema. Raw dataset adapters must be based on Phase 00 audit.

## 1. Contract principles

- Keep raw source records immutable.
- Convert source records into canonical internal objects.
- Preserve source IDs, split, source path, and offsets.
- Distinguish `unknown`, `open`, `approximate`, and `unresolved`.
- Normalize all internal character spans to zero-based, end-exclusive offsets; convert source offsets only after source convention is verified.
- Validate JSON objects against the schemas in `schemas/`.

## 2. Canonical QA example

A normalized benchmark example should contain:
- `example_id`
- `split`
- `source_variant`
- `question`
- `document`
- `gold_answers`
- `is_unanswerable`
- `answer_spans`
- `source_metadata`

`gold_answers` is an array. For unanswerable examples, normalize to an empty array and set `is_unanswerable=true`; preserve the exact original raw target in `source_metadata` for traceability.

## 3. Question request

A runtime request contains one question and one document:
- `question`
- `document.document_id`
- `document.text`
- optional title and paragraph structure
- optional request ID

The query interval is an output of the question parser, not a required user input field.

## 4. Temporal interval

A temporal interval contains:
- original expression
- operator
- normalized start/end
- granularity
- inclusivity flags
- approximate flag
- normalization status
- confidence

Examples:
- `in 2010`: point-like constraint at year granularity.
- `from 2010 to 2015`: bounded range; exact boundary semantics must be specified.
- `before 2010`: upper-bounded/open-start constraint.
- `after 2010`: lower-bounded/open-end constraint.
- `early 1980s`: approximate decade subrange; exact mapping policy must be documented.
- `unknown`: no safe normalized interval can be established.

## 5. Temporal Evidence Record

A record represents one candidate fact:
- subject
- relation
- object
- valid_time
- one or more evidence spans
- source/provenance
- extraction confidence
- optional relation metadata after its semantics are audited

Evidence must be traceable to the supplied document. Do not cite a model-generated paraphrase as source evidence.

## 6. Verification result

A result should contain:
- decision
- candidate answers
- query interval
- evidence coverage
- temporal status
- evidence support status
- consistency/conflict status
- answerability status
- reason code
- human-readable explanation

## 7. Status vocabulary (initial proposal)

### Temporal match
- `MATCH`
- `PARTIAL`
- `NO_MATCH`
- `UNKNOWN`

### Evidence support
- `SUPPORTED`
- `UNSUPPORTED`
- `AMBIGUOUS`
- `UNKNOWN`

### Consistency
- `CONSISTENT`
- `CONFLICT`
- `UNKNOWN`

### Answerability
- `ANSWERABLE`
- `UNANSWERABLE`
- `UNCERTAIN`

### Decision
- `ANSWER`
- `QUALIFIED_ANSWER`
- `ABSTAIN`

## 8. Error handling

- Invalid source record: structured validation error with file/record ID.
- Unparseable temporal expression: retain raw text, mark unresolved.
- Missing evidence: do not fabricate a span.
- Unknown interval endpoint: preserve unknown.
- Conflict: return conflict evidence and abstain unless a documented rule resolves it.
- Model unavailable: report actionable runtime error; do not silently substitute an unrelated model.

## 9. Schema versioning

Add a `schema_version` to persisted canonical artifacts once the first normalizer is implemented. Schema changes must be documented in `DECISIONS.md` and include migration or compatibility notes where necessary.
