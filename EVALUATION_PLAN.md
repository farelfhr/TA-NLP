# TCA-QA Evaluation Plan

## 1. Evaluation goals

Evaluate both answer correctness and the system's ability to avoid unsupported answers. A model that abstains on every query is not successful; coverage and selective risk must be reported together.

## 2. Dataset split policy

- Train: model fitting only.
- Dev: model selection, calibration, and threshold selection.
- Test: final frozen evaluation only.
- Human Train: optional robustness/augmentation experiment after overlap audit.
- Human Test: paraphrase robustness evaluation with overlap caveats.
- Synthetic targeted cases: separate from original benchmark metrics.

Never tune thresholds on test.

## 3. Baselines

1. **Standard QA:** extractive QA without temporal verification.
2. **Temporal QA:** QA plus temporal parsing and interval matching.
3. **Full TCA-QA:** temporal QA plus evidence verification, consistency, answerability, and abstention.

Baseline model choice is deferred until Phase 00 checks hardware, context length, package compatibility, and licensing.

## 4. Core metrics

| Area | Metrics |
|---|---|
| Answer quality | Exact Match, token F1 |
| Temporal extraction | Precision, Recall, F1; operator-level breakdown |
| Interval reasoning | Temporal match accuracy; endpoint/boundary accuracy |
| Evidence | Evidence span precision/recall/F1; evidence recall |
| Consistency | Precision, Recall, F1; false-conflict rate |
| Answerability | Precision, Recall, F1, AUROC |
| Abstention | Abstention precision/recall; coverage; selective risk; AURC |
| Robustness | Performance by paraphrase/operator/granularity |

Metric definitions and aggregation must be written in code/docs before final reporting.

## 5. Definitions

### Coverage
`answered_examples / all_examples`

### Selective risk
`incorrect_answered_examples / answered_examples`

Report edge cases where no examples were answered; do not divide by zero.

### Abstention recall
`correctly_abstained_unanswerable_examples / all_gold_unanswerable_examples`

Also report abstention precision to show how often abstentions were appropriate.

### Temporal validity
Among answered examples, the fraction for which the selected evidence interval satisfies the query's temporal constraint under the documented endpoint/granularity policy.

Do not use a single metric name without specifying the denominator and gold interval source.

## 6. Ablation matrix

- Full system.
- Without temporal extraction.
- Without temporal reasoning.
- Without consistency verification.
- Without answerability classifier.
- Without evidence-based abstention.

Use identical data splits and as comparable configurations as possible.

## 7. Targeted test suites

1. Temporal counterfactual: same entity/relation, change only queried time.
2. Boundary tests: before, at, and after interval endpoints.
3. Missing evidence: ask outside every supported interval.
4. Legitimate succession: different answers across disjoint intervals.
5. Conflicting overlap: incompatible values during overlapping intervals.
6. Multi-answer: several valid values at the same time for non-exclusive relations.
7. Granularity mismatch: query asks month but evidence only supports year.
8. Approximate time: early/late decade expressions.
9. Paraphrase: equivalent temporal wording.
10. Unknown/open endpoints.

Keep synthetic fixtures labelled and report their results separately from benchmark results.

## 8. Reproducibility

For each experiment, record:
- dataset version and file hashes
- split and filtering rules
- preprocessing/schema version
- model identifier and revision
- tokenizer/version
- random seed
- hardware/runtime
- hyperparameters
- threshold/calibration method
- code commit/version
- exact command
- output metrics and logs

## 9. Evaluation gates

- Phase 03: establish baseline EM/F1 and answerability behavior.
- Phase 04: temporal parser coverage and extraction quality.
- Phase 05: 100% pass on deterministic interval unit fixtures.
- Phase 06: conflict/multi-answer/legitimate-change fixtures.
- Phase 07: coverage-risk and abstention metrics.
- Phase 09: full benchmark, ablations, robustness, and limitations report.
