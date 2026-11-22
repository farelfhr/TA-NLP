# TCA-QA Architecture

**Architecture style:** Hybrid neuro-symbolic, modular pipeline  
**Scope:** One document/context per question  
**Language:** English

## 1. Design principles

- Neural models interpret language and locate candidate evidence.
- Deterministic code normalizes and compares time intervals.
- The final decision is made by a verification/decision policy, not by a generative model alone.
- Every transformation has an inspectable intermediate representation.
- The system must preserve provenance from a final answer back to source spans.

## 2. Logical architecture

```text
                 QUESTION + ONE DOCUMENT
                            |
                            v
                  Input validation
                            |
                            v
                 Question understanding
            entity / relation / answer intent
                            |
                            v
                 Query temporal parser
                            |
                            v
             Document segmentation (same doc)
                            |
                            v
              Candidate evidence extraction
                            |
                            v
                 Temporal fact builder
                            |
                            v
                 Temporal reasoning engine
                            |
                            v
          +-----------------+------------------+
          |                                    |
          v                                    v
  Consistency verifier                 Answerability estimator
          |                                    |
          +-----------------+------------------+
                            |
                            v
                    Decision policy
                  /        |        \
                 v         v         v
              ANSWER   QUALIFIED   ABSTAIN
                 \         |         /
                  +--------+--------+
                           |
                           v
               Evidence-grounded response
```

## 3. Module boundaries

### 3.1 Input and dataset adapter
Responsibilities:
- Read supported source records and user-supplied document input.
- Convert raw source data into canonical internal records.
- Validate required fields and offsets.
- Preserve raw identifiers and provenance.
- Never mutate raw TimeQA files.

### 3.2 Question understanding
Responsibilities:
- Identify entity/subject.
- Identify relation or answer intent.
- Extract question temporal expression.
- Produce a `QuestionRequest`-like internal object.
- Return parse uncertainty when ambiguous.

Candidate implementation:
- Start with explicit TimeQA templates and deterministic parsing.
- Add a pretrained classifier/NER or LLM fallback only when measured errors justify it.

### 3.3 Temporal parser and normalizer
Responsibilities:
- Recognize expressions such as `in 2010`, `from 2010 to 2015`, `between 2010 and 2015`, `before 2010`, `after 2010`, `since 2010`, `early 1980s`.
- Normalize supported expressions.
- Preserve original text, granularity, approximate status, open endpoints, and parse confidence.
- Never fabricate month/day components.

### 3.4 Document/evidence extraction
Responsibilities:
- Operate only within the supplied document.
- Split long context into paragraphs/chunks without losing offsets.
- Extract candidate answer spans.
- Attach document/paragraph/character provenance.
- Optionally use the TimeQA gold annotation during training/evaluation adapters, but do not leak gold spans into model inference.

### 3.5 Temporal fact builder
Responsibilities:
- Create canonical facts: subject, relation, object, valid interval, evidence, provenance, extraction confidence.
- Keep unknown or incomplete intervals explicit.
- Distinguish gold annotations from model-extracted facts.

### 3.6 Temporal reasoning engine
Responsibilities:
- Compare query temporal constraints with fact validity intervals.
- Implement documented endpoint semantics.
- Support before/after/point/range/during/overlap operations.
- Return deterministic statuses such as `MATCH`, `PARTIAL`, `NO_MATCH`, `UNKNOWN`.
- Be independent of model inference.

### 3.7 Consistency verifier
Responsibilities:
- Check candidate answer support.
- Check interval compatibility.
- Group related facts/questions by entity and relation where applicable.
- Detect incompatible overlaps only when relation semantics indicate exclusivity.
- Avoid false conflicts for multi-valued relations.

### 3.8 Answerability estimator
Responsibilities:
- Estimate whether evidence is sufficient for the requested temporal constraint.
- Use audited labels and evidence signals.
- Produce calibrated scores/status; never decide solely from raw QA confidence.

### 3.9 Decision policy
Responsibilities:
- Combine temporal status, evidence support, conflict status, answerability, and calibrated confidence.
- Emit `ANSWER`, `QUALIFIED_ANSWER`, or `ABSTAIN`.
- Emit reason codes and explanation data.
- Keep policy deterministic and configurable.

### 3.10 Response formatter
Responsibilities:
- Present answer, temporal scope, evidence, verification checks, or abstention reason.
- Do not create or paraphrase unsupported evidence.
- Keep structured machine-readable output available.

## 4. Canonical processing sequence

1. Validate request and document.
2. Parse entity/relation/answer intent.
3. Parse query time.
4. Segment the same document if needed.
5. Extract candidate answer/evidence spans.
6. Extract/associate evidence validity intervals.
7. Build temporal evidence records.
8. Compare intervals.
9. Verify evidence and relation-aware consistency.
10. Estimate answerability.
11. Apply decision policy.
12. Format answer or abstention with evidence.

## 5. Key domain concepts

- **Valid time:** when the fact is true according to the evidence.
- **Publication time:** when a source was published; not assumed available.
- **Evidence span:** source text with offsets and provenance.
- **Temporal granularity:** year/month/day/decade/unknown.
- **Open interval:** one endpoint is intentionally unbounded or unspecified.
- **Unknown interval:** the evidence does not establish an endpoint.
- **Conflict:** incompatible facts supported for overlapping time under relation semantics.
- **Abstention:** intentional refusal to answer due to insufficient/invalid/ambiguous/conflicting support.

## 6. Architecture decisions intentionally deferred

Do not lock these before Phase 00:
- Exact Python version and dependency versions.
- Exact QA backbone/model checkpoint.
- Whether to reuse/adapt BigBird baseline code.
- Temporal extraction library vs custom parser.
- CLI framework and optional UI framework.
- Model hosting/training strategy based on available hardware.

## 7. Suggested code organization (provisional)

```text
src/tcaqa/
  data/
    loaders.py
    normalize.py
    validation.py
  schemas/
    models.py
  question/
    parser.py
    entity_relation.py
  temporal/
    extraction.py
    normalization.py
    intervals.py
  evidence/
    chunking.py
    extraction.py
    facts.py
  reasoning/
    matching.py
    consistency.py
  answerability/
    classifier.py
    policy.py
  pipeline/
    service.py
  presentation/
    formatter.py
  cli.py

tests/
  unit/
  integration/
  fixtures/
configs/
data/
  raw/                 # ignored by git
  processed/           # generated; decide tracking policy
reports/
  dataset_audit/
  evaluation/
```

This is a proposed layout. The implementation agent may refine it after inspecting the repository, but must document material changes.
