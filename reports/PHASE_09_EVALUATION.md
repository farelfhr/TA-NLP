# Phase 09 — TimeQA evaluation and ablations

## Frozen protocol

The rules pipeline runs on every official Test Easy, Test Hard, Human Test Easy, and Human Test Hard row. The neural comparison runs on 32 rows per file. Within each file, the evaluator selects the lowest SHA-256 ranks of `17:raw_id`, breaking ties by canonical ID. The selection uses IDs before inference and ignores labels. All neural variants share the same pinned CPU MiniLM candidate and score on each row. The pooled neural summary weights the four variants equally. Compare neural methods on that shared sample. [Frozen configuration](PHASE_09_FROZEN.json)

The null-margin threshold is `-7.928755164146423` from the existing document-disjoint Dev calibration. Three calibration rows were unanswerable. The evaluator checks the frozen source hashes, normalized manifest, Dev files, calibration hash, model artifacts, and scoring environment before opening held-out rows. Test gold answers, annotations, relation IDs, and offsets enter only metrics and reports. The model and pipeline receive the original question, document ID, and exact document text.

Official splits and Easy/Hard variants retain their row counts. Easy and Hard share source IDs. Human Test shares factual instances with main Test and is a paired robustness check. The evaluator also reports same-ID pairs with identical gold answer sets and a sensitivity view that removes the two known Train/Test and Dev/Test page–relation intersections. These exclusions address known group overlap. Pages and exact contexts can still repeat across splits. [Phase 00 split audit](dataset_audit/PHASE_00_AUDIT.md#split-integrity)

## Comparisons and metrics

| Variant | Release rule |
|---|---|
| Standard QA | Frozen MiniLM margin and the model's top source span. |
| Temporal QA | Standard QA plus an interval match with the unambiguous time cue in the candidate's containing sentence. |
| Full TCA-QA | Phase 08 neural pipeline with its exact occurrence, temporal, and consistency gates plus the Dev confidence veto. |
| Without temporal extraction | Withholds the query interval and retains strict temporal sufficiency. |
| Without temporal reasoning | Keeps lexical scope, source linkage, and consistency findings, and removes the temporal release requirement. |
| Without consistency | Keeps exact source evidence and temporal matching, and removes consistency and unresolved-assertion vetoes. |
| Without answerability | Disables the Dev margin veto in the full pipeline. |
| Without evidence-based abstention | Emits the score-approved top span. It is identical to standard QA for this single-span comparison. |

The sentence-time baseline tests a time cue within the same sentence. The full system additionally checks literal fact linkage. Interval calculations are retained for consistency findings in the temporal reasoning ablation. The rules track evaluates the full rules pipeline and the same temporal reasoning and consistency ablations on every row.

- **Answer quality** EM and token F1 take the best normalized match between returned values and gold answers. Both-empty receives full credit. Set EM requires equality of the normalized returned and gold value sets.
- **Abstention** Coverage divides answered rows by all rows. Selective risk divides answered rows without any normalized exact match by answered rows. Answerability treats a returned answer as a positive decision and the canonical nonempty gold set as the positive label. Abstention precision and recall use the negative class. AUROC uses the raw margin on scored rows or the binary release decision as labeled.
- **Evidence** Micro precision, recall, and F1 compare exact start/end answer-span pairs. Citation spans from the verifier and the source spans from the baselines use the same offsets. The gold span reference is benchmark annotation and differs from the full assertion span.
- **Temporal extraction** Generated Easy and Hard questions use the audited template slot as a reference. An exact match requires the same operator, offsets, and raw cue. Human operator groups use the parser output because edited human temporal cues lack independent span labels.
- **Risk–coverage** The sweep groups tied margins and uses quality before confidence vetoes among candidates each strategy can release. Coverage uses all sampled rows. AURC averages the right-step risk over reachable coverage. AURC across differently gated methods has different attainable coverage. Undefined metrics are null.
- **Consistency and temporal matching** Hand-labeled fixtures provide independent expected statuses for these tasks. The original TimeQA benchmark provides answer and answer-span labels. Parsed temporal and consistency outcomes on TimeQA are diagnostics.

## Reproduce

Use the local environments, pinned weights, normalized dataset, and Phase 07 Dev artifact from the [setup guide](../README.md). Run from the repository root in PowerShell.

```powershell
$TcaqaPy = '.\.venv\Scripts\python.exe'
$TcaqaModelPy = '.\.venv\baseline\Scripts\python.exe'
$TcaqaData = 'data/processed/timeqa-v1'
$TcaqaDev = 'data/processed/answerability-phase07.json'
$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
& $TcaqaPy -m tcaqa.benchmark freeze --data $TcaqaData --calibration $TcaqaDev --model $TcaqaModel --model-rows-per-file 32 --output data/processed/phase09-frozen-replay.json
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $TcaqaModelPy -m tcaqa.benchmark run --data $TcaqaData --archive $TcaqaArchive --calibration $TcaqaDev --model $TcaqaModel --frozen reports/PHASE_09_FROZEN.json --output data/processed/benchmark-phase09-replay
```

Each command needs a new output path. The runner writes `metrics.json`, `predictions.jsonl`, and a separate `synthetic.json`. The frozen format supports an exhaustive neural run by setting `--model-rows-per-file 0` when creating a new experiment configuration.

## Results on TimeQA

**The strict pipeline had zero benchmark coverage.** It abstained on all 8,053 rows in the rules run and all 128 rows in the neural comparison. Its nonzero EM and token F1 come entirely from gold-empty questions. Selective risk is undefined at zero coverage.

### Matched neural comparison

| Variant | Answered / 128 | EM | Token F1 | Coverage | Selective risk | Answerability F1 |
|---|---:|---:|---:|---:|---:|---:|
| Standard QA | 125 | 23.44% | 27.05% | 97.66% | 77.60% | 92.77% |
| Temporal QA | 4 | 15.63% | 15.63% | 3.13% | 25.00% | 5.26% |
| Full TCA-QA | 0 | 14.06% | 14.06% | 0.00% | Undefined | 0.00% |
| Without temporal extraction | 0 | 14.06% | 14.06% | 0.00% | Undefined | 0.00% |
| Without temporal reasoning | 0 | 14.06% | 14.06% | 0.00% | Undefined | 0.00% |
| Without consistency | 0 | 14.06% | 14.06% | 0.00% | Undefined | 0.00% |
| Without answerability | 0 | 14.06% | 14.06% | 0.00% | Undefined | 0.00% |
| Without evidence-based abstention | 125 | 23.44% | 27.05% | 97.66% | 77.60% | 92.77% |

| Variant | Set EM | Abstention precision | Abstention recall | Exact span F1 | Decision AUROC | AURC | Attainable coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard QA | 21.88% | 66.67% | 11.11% | 12.24% | 55.10% | 0.6807 | 128/128 |
| Temporal QA | 15.63% | 13.71% | 94.44% | 0.00% | 48.59% | 0.5208 | 4/128 |
| Full TCA-QA | 14.06% | 14.06% | 100.00% | 0.00% | 50.00% | Undefined | 0/128 |

Raw margin AUROC was 80.45%. At the frozen operating point, standard QA recovered 15 of 120 exact gold spans and gave 28 exact answer texts among 125 returns. The sentence-time filter returned three exact answer texts among four returns and recovered zero of the annotated exact spans. The lower selective risk for temporal QA describes four returns and comes with a loss of 121 returned answers. The two AURCs summarize different reachable coverage ranges.

| Sample stratum | Rows | Standard EM | Standard answers | Temporal EM | Temporal answers | Full answers |
|---|---:|---:|---:|---:|---:|---:|
| Test Easy | 32 | 21.88% | 31 | 18.75% | 1 | 0 |
| Test Hard | 32 | 15.63% | 30 | 18.75% | 1 | 0 |
| Human Test Easy | 32 | 40.63% | 32 | 12.50% | 2 | 0 |
| Human Test Hard | 32 | 15.63% | 32 | 12.50% | 0 | 0 |

Main Easy/Hard samples share 31 source IDs and the human samples share all 32. Each main sample shares eight IDs with its human counterpart. Differences between the aggregate main and human sample scores use partly different factual instances.

### Full-file rules and overlap checks

| Split | Rows | Gold empty | Rules answers | EM / token F1 |
|---|---:|---:|---:|---:|
| Test Easy | 2,997 | 384 | 0 | 12.81% |
| Test Hard | 3,078 | 465 | 0 | 15.11% |
| Human Test Easy | 989 | 159 | 0 | 16.08% |
| Human Test Hard | 989 | 159 | 0 | 16.08% |
| All held-out rows | 8,053 | 1,167 | 0 | 14.49% |

The rules ablations also returned zero answers. Excluding the two audited overlapping groups leaves 8,021 rows and zero answers. For each difficulty, all 989 human rows share a main Test ID and the same gold answer set. The rules pipeline abstained on both versions of every pair. The paired result establishes the coverage floor in both wordings.

### Temporal cues, relation subgroups, and failure analysis

Exact temporal-cue extraction scored **100% precision, 98.22% recall, and 99.10% F1** across 6,075 generated Test questions. The parser matched 2,943 of 2,997 Easy cues and 3,024 of 3,078 Hard cues.

| Operator | Official exact cues / references | Official cue F1 | Rules rows incl. Human Test | Rules answers |
|---|---:|---:|---:|---:|
| Point | 1,607 / 1,632 | 99.23% | 2,184 | 0 |
| Range | 3,854 / 3,928 | 99.05% | 5,155 | 0 |
| Before | 247 / 252 | 99.00% | 315 | 0 |
| After | 259 / 263 | 99.23% | 341 | 0 |
| Unknown | — | — | 58 | 0 |

| Relation recognized by the implementation | Rows | Unresolved query time | Unresolved question scope | No scoped assertion | Unresolved scoped assertion | Answers |
|---|---:|---:|---:|---:|---:|---:|
| P39, position held | 1,149 | 22 | 279 | 832 | 16 | 0 |
| P54, team membership | 1,838 | 80 | 214 | 1,544 | 0 | 0 |
| P108, employer | 685 | 29 | 182 | 474 | 0 | 0 |
| P166, award received | 42 | 0 | 16 | 26 | 0 | 0 |
| Other relations | 4,339 | 281 | 4,058 | 0 | 0 | 0 |

The all-row primary reasons were unresolved question scope (4,749), absence of a recognized scoped assertion (2,876), unresolved query time (412), and a recognized but unresolved assertion (16). The strictly matched neural sample had 89 unresolved scopes, 36 absent scoped assertions, and three unresolved query times. Every rules row had unknown runtime temporal match because none reached a usable assertion. This explains why removing temporal, consistency, or confidence vetoes released no additional answers. The benchmark cannot estimate the benefit of those downstream gates at the observed extraction coverage.

The pipeline's literal question and source patterns restrict both scope resolution and assertion extraction. Question time extraction alone cannot supply article evidence. Broader scope and fact extraction needs development on Train/Dev before a new held-out evaluation. The benchmark coverage result remains open at product handoff.

## Synthetic controls

The 15 hand-labeled cases passed the decision, temporal-match, and consistency checks. All four boundary labels matched. The fixture suite detected its one reviewed conflict and raised zero false conflicts among the other 14 cases. Cases include changed query times, paraphrased temporal wording, incomplete validity, overlapping exclusive values, simultaneous awards, and coarse boundaries. This small, curated suite exercises the downstream logic given explicit facts. [Synthetic cases and results](../data/processed/benchmark-phase09/synthetic.json)

## Artifacts

The run used Windows 11, Python 3.12.1, and an Intel Core i5-10310U. The frozen configuration records the exact model files, CPU settings, tokenizer and dependency versions, source hashes, dataset manifest, and Dev threshold. The aggregate artifact includes every relation and operator subgroup and all risk–coverage points. [Aggregate metrics](../data/processed/benchmark-phase09/metrics.json) · [Per-row predictions](../data/processed/benchmark-phase09/predictions.jsonl)

| Artifact | SHA-256 |
|---|---|
| Frozen configuration | `0ef6f5d3a172980faf083f831b0ae89287fd4e1c787a01e49831d9c1c900f9e0` |
| Aggregate metrics | `4b335bd336d65cb00ef8d63f3ced3dd064346f96880917d425d0ddd342eeb890` |
| Per-row predictions | `0e2f823ae95bea38f86848f3afa46fdb6bf012ac6e7aab7dc0367eda5655b3e3` |
| Synthetic results | `be13bac071cedf41bd395ad5d409b9486f861dbe6642ad68d9fbdb5097e3b48e` |
