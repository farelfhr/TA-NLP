# TimeQA Dataset Audit Plan

## 1. Audit objective

Establish a reproducible, source-grounded understanding of the exact supplied TimeQA archive before implementation. Do not rely on counts or schemas copied from conversational summaries.

## 2. Source observations already confirmed from the archive README

The supplied ZIP was inspected at archive level. Its README states:
- The repository accompanies the NeurIPS 2021 Time-Sensitive QA dataset paper.
- `dataset/annotated*` contains crowd-worker annotated passages/time-evolving facts.
- Train/dev/test files are synthesized using templates and include Easy and Hard versions.
- BigBird code is an extractive QA baseline.
- FiD code is a generative QA baseline.
- README lists legacy requirements including Hydra 1.0.6, OmegaConf 2.1.0, BigBird Transformers 4.8.2 with PyTorch 1.8.1+cu102, and FiD Transformers 3.0.2 with PyTorch 1.6.0.

The archive contains 40 entries and the README, `Process.ipynb`, `relations.json`, BigBird and FiD code/configs, annotation files, and synthesized QA files. Exact record-level structure must still be audited.

## 3. Required inventory

For each file record:
- path
- compressed and uncompressed size
- format
- serialization mode (JSON object, JSON array, JSONL, gzip JSONL, etc.)
- record count
- encoding
- loader method
- any parse warnings

Do not infer serialization from extension alone.

## 4. Required record-level analysis

### 4.1 QA files
Inspect:
- field names and data types
- `idx` uniqueness
- question and context lengths
- target answer list lengths
- empty-string/null/missing target conventions
- answer span arrays and alignment
- paragraph/context consistency
- malformed records
- source/split metadata

### 4.2 Annotated files
Inspect:
- entity/page identifiers
- relation identifiers
- temporal segment nesting
- raw time expressions
- paragraph references
- answer text and character offsets
- facts with missing/reversed/approximate/open intervals
- multiple answers and overlapping facts

### 4.3 Relations metadata
Inspect:
- all relation IDs
- human-readable names/templates
- `mode` values and exact semantics
- whether modes imply pointwise or accumulating behavior
- relations not represented in the selected split
- cardinality assumptions and exceptions

Never turn relation metadata into a hard exclusivity rule until semantics are confirmed from source code/paper.

## 5. Split integrity and leakage

Compute:
- record count per split/variant
- unique question IDs
- unique entity IDs and entity+relation groups
- duplicate IDs across splits
- exact duplicate questions
- near-duplicate questions
- identical contexts across splits
- overlap between human paraphrases and main data
- fact/annotation overlap across splits

Produce:
- official split report (for comparability)
- leakage risk report
- optional group-disjoint evaluation proposal

Do not silently alter official splits.

## 6. Answer-span validation

Confirm the exact meaning of `from` and `end` by inspecting source preprocessing/evaluation code.

For every span:
- identify the text against which offsets are defined
- determine whether end is inclusive or exclusive
- extract the span and compare with annotated answer
- account for multiple targets
- report whitespace/Unicode/normalization mismatches

Canonical internal offsets should use one documented convention (recommended: zero-based, end-exclusive), with an explicit adapter from the source convention.

## 7. Temporal annotation audit

For each temporal segment:
- retain raw start/end expression
- parse normalized endpoints
- record granularity (year/month/day/decade/unknown)
- record approximation
- detect reversed/invalid/ambiguous values
- distinguish missing from open-ended
- inspect boundary semantics in `Process.ipynb`
- compare generated question operator to the underlying annotation interval

Do not repair questionable annotation values by guessing.

## 8. Human paraphrase audit

Measure:
- proportion with detectable explicit temporal expression
- parser coverage by expression type
- paraphrase overlap with original fact groups
- missing/ambiguous time expressions
- annotation consistency
- any answer leakage embedded in question text

Use Human Test for robustness only with explicit overlap caveats.

## 9. Reproducibility artifacts

Phase 00 should create (or update):
- `reports/dataset_audit/inventory.csv`
- `reports/dataset_audit/split_statistics.json`
- `reports/dataset_audit/schema_samples.md`
- `reports/dataset_audit/span_validation.json`
- `reports/dataset_audit/temporal_validation.json`
- `reports/dataset_audit/leakage_report.md`
- `reports/dataset_audit/relations_report.md`
- `reports/dataset_audit/audit_summary.md`

The exact artifact format can change if justified, but all reported figures must be reproducible from scripts/commands.

## 10. Audit acceptance criteria

- All files are inventoried.
- Each file's serialization is confirmed.
- Representative records are included with sensitive/irrelevant content minimized.
- Counts are recomputable.
- Span convention is confirmed.
- Unanswerable and multi-answer labels are confirmed.
- Temporal interval normalization assumptions are documented.
- Leakage risks are reported.
- Relation metadata semantics are explained or explicitly marked unresolved.
- No raw data is changed.
