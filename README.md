# TCA-QA

Active development is moving to a **Temporal Knowledge Graph Builder** for English TimeQA articles. The first implementation takes one article and emits a JSON graph with dated facts and exact source quotes. The original **Temporal Consistency-Aware Question Answering (TCA-QA)** research prototype and its benchmark remain available. [QA handoff](docs/HANDOFF.md) · [QA evaluation](reports/PHASE_09_EVALUATION.md#results-on-timeqa)

## Original QA research scope

- Scope: single-document question answering.
- Approach: hybrid neuro-symbolic.
- Initial language: English.
- Dataset direction: TimeQA.
- Core differentiator: verify temporal validity and evidence before answering; abstain when support is insufficient.

## Windows setup

Use 64-bit CPython 3.12 and run these commands from the repository root in PowerShell 7. The model-free environment runs the demo, tests, normalizer, and deterministic checks. Use the separate [CPU MiniLM environment](#standard-extractive-qa-baseline) for neural inference and the TimeQA benchmark.

```powershell
py -3.12 -m venv .venv
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -X utf8 -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --progress-bar off --constraint requirements-dev.lock --editable ".[dev]"
```

## Quick demo

### Explore the graph in a browser

From the repository root, start the local demo with the Python environment above.

```powershell
& .\.venv\Scripts\python.exe -m tcaqa.graph_web
```

Open [the local demo](http://127.0.0.1:8765/). The opening view builds Richard Court's graph when `data/raw/timeqa-annotated-dev.json` is present. The bundled synthetic article is also selectable, and **Teks sendiri** accepts one English article and its subject name. Use `--timeqa-annotations` to pass a different local path to the Dev file, or `--port` to choose another local port.

Choose **Katalog TimeQA** under **Sumber** to search by article title or `/wiki/…` ID. The catalogue reads the official JSON files named `timeqa-annotated-train.json`, `timeqa-annotated-dev.json`, and `timeqa-annotated-test.json` under `data/raw/` when available. With all three files, it exposes 4,931 distinct articles. Select an article, then press **Bangun graf** to run extraction on its text.

Click a relation to see its interval or event time and exact source quotes. Enter `1997` or `2018` in **Filter tahun** to see the change in Richard Court's position. The filter uses the calendar years covered by the source time labels. The fact history keeps all extracted facts visible. Press `Ctrl+C` in the server terminal to stop the demo.

### Build a temporal graph

Use the Python environment from the setup above. The first command runs the bundled synthetic example. The second reads Richard Court's article from the [TimeQA Dev annotations at the audited revision](https://raw.githubusercontent.com/wenhuchen/Time-Sensitive-QA/38b05989070c1168b2bef3d5a2656afeeba763dc/dataset/annotated_dev.json). Save the download as `data/raw/timeqa-annotated-dev.json` or pass its local path.

```powershell
$GraphCli = '.\.venv\Scripts\tcaqa-build-graph.exe'
& $GraphCli --document examples/temporal-qa.txt --subject Mira
& $GraphCli --timeqa-annotations data/raw/timeqa-annotated-dev.json --document-id /wiki/Richard_Court
```

The TimeQA adapter uses the page ID and article paragraphs, with the title as the subject. Richard Court's graph contains two dated positions, Premier of Western Australia (1993–2001) and Australian Ambassador to Japan (2017–2020). Each edge includes a normalized `valid_time` and `evidence_spans` with Unicode character offsets. ID values are local to the graph. `temporal_kind` distinguishes a validity period, a dated observation, and an event. Repeated evidence can support one edge. Separate periods remain separate edges.

The baseline covers a few English sentence patterns for five relations. It skips statements with ambiguous time or subject linkage and returns `NO_SUPPORTED_TEMPORAL_FACTS` for empty graphs. A diagnostic pass produced nonempty graphs for 2 of 748 Dev articles. [Build log](BUILD_LOG.md#temporal-knowledge-graph-builder-pilot--2026-11-25)

### Evaluate the graph baseline on Dev

The evaluator builds each article's graph from its title and text, then compares the output against the official Dev annotations. Choose a fresh output file for each run.

```powershell
& .\.venv\Scripts\python.exe -m tcaqa.graph_evaluation `
  --dev-annotations data/raw/timeqa-annotated-dev.json `
  --output data/processed/graph-eval-dev/baseline.json
```

The JSON contains document coverage, triple precision/recall/F1, exact temporal fact scores, per-relation counts, and the evidence and reference intervals for each emitted edge. Scoring uses annotated article–relation pairs. Triple matching ignores case and whitespace differences. Temporal exact matching requires both normalized endpoints, retaining their source precision. Calendar overlap is diagnostic. Evidence offset checks establish that a quote matches its source slice. TimeQA selects particular facts per article, so unmatched predictions require source review before judging semantic accuracy. [Results and protocol](BUILD_LOG.md#graph-evaluator-and-dev-baseline--2026-11-26)

### Prepare Train examples for graph extraction

```powershell
& .\.venv\Scripts\python.exe -m tcaqa.graph_training `
  --train-annotations data/raw/timeqa-annotated-train.json `
  --dev-annotations data/raw/timeqa-annotated-dev.json `
  --test-annotations data/raw/timeqa-annotated-test.json `
  --output data/processed/graph-training-v1
```

Dev and Test provide only page IDs and exact text hashes for excluding overlap from Train. `examples.jsonl` contains Train object spans, relation labels, and time diagnostics. `manual_review.jsonl` contains a reproducible sample of date ambiguities. For a manual review, record the source quote, the precise begin and end labels it supports, and whether the time is explicit, inferred from surrounding text, or unknown. A matching date expression in the sentence is a candidate for review and can still refer to another event. [Preparation results](BUILD_LOG.md#timeqa-catalogue-and-local-train-preparation--2026-11-26)

### Run the hybrid graph

The [application pipeline](docs/PIPELINE_APLIKASI.md) describes both extraction modes. The hybrid pilot uses the [pinned MiniLM CPU environment](#standard-extractive-qa-baseline) and optionally a local NER checkpoint. The verified NER checkpoint is [DistilBERT-NER at revision `dfa2838`](https://huggingface.co/dslim/distilbert-NER/tree/dfa2838a127384aabb82ed7719e16dab84c42a2a). Both loaders use local safetensors and a fast tokenizer. Pass the paths where those files are installed.

```powershell
$HybridOptions = @(
  '--minilm-model-dir', 'models/minilm-uncased-squad2',
  '--ner-model-dir', 'models/distilbert-ner'
)
$CpuPython = '.\.venv\baseline\Scripts\python.exe'
& $CpuPython -m tcaqa.graph_web --port 8767 @HybridOptions
```

The same flags apply to `tcaqa.graph_cli` and `tcaqa.graph_evaluation`. Passing the MiniLM directory alone enables the comparison without NER. The default context budget is eight per relation per article and the default null margin is zero. The evaluator records these settings, model hashes, and counts of selected and scored contexts. [Dev comparison](BUILD_LOG.md#hybrid-graph-extraction-on-dev--2026-11-26)

### Ask a temporal question

```powershell
$TcaqaCli = '.\.venv\Scripts\tcaqa.exe'
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2012?' --format text
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2020?'
& $TcaqaCli ask --document examples/temporal-qa.txt --question 'Which awards did Mira receive in 2012?' --format text
```

The first command returns `archivist` with a citation, the second abstains because the documented roles fall outside 2020, and the third returns `Laurel` and `Medal`. JSON is the default output format. The demo uses the bundled text file.

## Foundation CLI

```powershell
& .\.venv\Scripts\tcaqa.exe --help
& .\.venv\Scripts\tcaqa.exe
```

The command emits a JSON startup log to stderr at the default `INFO` level. Pass `--config PATH` to read a UTF-8 TOML file. For example, save the following as `settings.toml` and run `.\.venv\Scripts\tcaqa.exe --config settings.toml`.

```toml
log_level = "WARNING"
```

Supported levels are `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL`. Invalid settings exit with code 2 and a message.

## Validation

```powershell
$TcaqaPython = '.\.venv\Scripts\python.exe'
& $TcaqaPython -m pip check
& $TcaqaPython -c "import tcaqa; print(tcaqa.__file__)"
& .\.venv\Scripts\tcaqa.exe --help
& $TcaqaPython -m pytest -q
& $TcaqaPython -m ruff check src tests
& $TcaqaPython -m ruff format --check src tests
git diff --check
```

The smoke tests use temporary configuration files and the local schema definitions. The test environment needs no model weights or TimeQA archive.

## Document map

| File/folder | Purpose |
|---|---|
| `AGENTS.md` | Persistent, concise instructions Codex should follow in this repository |
| `TCA_QA_KNOWLEDGE.md` | Knowledge-transfer source of truth from project discussions |
| `PRD.md` | Product requirements, users, scope, behavior, success criteria |
| `ARCHITECTURE.md` | Proposed modules, boundaries, data flow, architecture constraints |
| `IMPLEMENTATION_ROADMAP.md` | Milestones, dependencies, acceptance criteria, gates |
| `DATASET_AUDIT_PLAN.md` | Reproducible audit requirements for the TimeQA archive |
| `DATA_CONTRACTS.md` | Canonical internal data models and field semantics |
| `schemas/` | Provisional JSON Schemas for canonical internal objects |
| `EVALUATION_PLAN.md` | Metrics, splits, baselines, ablations, targeted tests |
| `DEFINITION_OF_DONE.md` | Project-level and phase-level completion requirements |
| `CODEX_WORKFLOW.md` | Efficient SDD/TDD/agent workflow |
| `DECISIONS.md` | Accepted decisions and unresolved decisions |
| `STATUS.md` | Current phase, progress, blockers, next task |
| `BUILD_LOG.md` | Append-only record of phase execution and verification |
| `phases/` | Detailed brief and acceptance criteria for each milestone |
| `prompts/` | Copy-ready prompts for starting, resuming, executing, reviewing, and closing work |
| `.codex/agents/` | Narrowly scoped custom Codex subagents |
| `.codex/config.toml` | Conservative subagent concurrency configuration |

## Normalize TimeQA

Set the path to your audited TimeQA ZIP and run from the repository root. Choose a new output directory for each run. [Archive identity and attribution](docs/HANDOFF.md#data-and-model-provenance)

```powershell
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
& .\.venv\Scripts\tcaqa.exe normalize-timeqa --archive $TcaqaArchive --output data/processed/timeqa-v1
```

| Artifact | Contents |
|---|---|
| `train.easy.jsonl`, `dev.hard.jsonl` and other split–variant files | Ten separate canonical QA files. Human variants keep their own files, and their canonical split is `train` or `test`. |
| `validation_report.json` | Archive and schema hashes, preprocessing version, per-file counts, and split intersections by raw ID, page, page–relation group, exact context, and exact question. |
| `validation_errors.jsonl` | One structured issue per invalid record or unreadable source member. An empty file indicates no issues. |

The normalizer reads gzip JSONL, plain JSONL, and annotation JSON arrays within the ZIP. The report also accounts for the relation metadata used to identify generated Hard negatives. All accepted rows pass the local Draft 2020-12 canonical schema. The default schema is `schemas/canonical_qa_example.schema.json`. Pass `--schema PATH` to point to a local copy when invoking the command from another directory.

Each canonical ID includes its split and variant. `source_metadata` preserves the raw ID, archive member, zero-based row index, answer targets, supplied offsets, and matched annotation locator. Answer spans use zero-based, end-exclusive Unicode character offsets into `document.text`. Where QA offsets are absent, the loader joins the annotation from the same source split and checks the exact context and answer targets. Raw temporal strings remain unresolved, and padding negatives carry an explicit marker.

`document.paragraphs` contains original paragraph IDs and offsets into the full document. `gold_answers` keeps distinct answers in source order, and `answer_spans` retains each annotated answer occurrence. Use `question` and `document` as model inputs. Reserve `gold_answers`, `answer_spans`, and label metadata for approved supervised fitting or evaluation within the corresponding split.

The command preserves the official split assignments and reports their observed overlaps. A run with validation issues writes the valid records and reports, then returns exit code 1. File-level issues use a null row index when the source cannot be read as records. Opening failures or an ambiguous archive layout return an error before publishing a run. Outputs under `data/processed/` are ignored by Git.

TimeQA was released with *A Dataset for Answering Time-Sensitive Questions* by Wenhu Chen, Xinyi Wang, and William Yang Wang (NeurIPS 2021). Retain the archive's BSD 3-Clause license and source attribution with derivative copies. See the [Phase 00 audit](reports/dataset_audit/PHASE_00_AUDIT.md) for the source and release details.

## Standard extractive QA baseline

The model is `deepset/minilm-uncased-squad2` at revision `934656cdda79824eabf503ed56e15c01ddbdbe3f`, licensed CC BY 4.0. The optional Windows x64 CPU environment lives under `.venv/baseline`. The regular development environment still runs all unit tests. [Pinned model and license](https://huggingface.co/deepset/minilm-uncased-squad2/tree/934656cdda79824eabf503ed56e15c01ddbdbe3f)

```powershell
py -3.12 -m venv .venv/baseline
$TcaqaBaselinePython = '.\.venv\baseline\Scripts\python.exe'
& $TcaqaBaselinePython -X utf8 -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --progress-bar off --constraint requirements-dev.lock --requirement requirements-baseline.lock --editable ".[dev]"

$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
$TcaqaRevision = '934656cdda79824eabf503ed56e15c01ddbdbe3f'
$TcaqaModelSource = "https://huggingface.co/deepset/minilm-uncased-squad2/resolve/$TcaqaRevision"
New-Item -ItemType Directory -Force -Path $TcaqaModel | Out-Null
foreach ($TcaqaFile in 'config.json','model.safetensors','special_tokens_map.json','tokenizer_config.json','vocab.txt') {
    $TcaqaDestination = Join-Path $TcaqaModel $TcaqaFile
    if (-not (Test-Path -LiteralPath $TcaqaDestination)) {
        Invoke-WebRequest -Uri "$TcaqaModelSource/$TcaqaFile" -OutFile $TcaqaDestination
    }
}
& $TcaqaBaselinePython -c "from pathlib import Path; from tcaqa.baseline.model import verify_model_files; verify_model_files(Path('models/minilm-uncased-squad2-934656c'))"
```

Pass a UTF-8 text file and a question to `baseline-answer`. It prints JSON with the extracted answer and zero-based, end-exclusive character offsets, or an empty answer with a reason. The default null margin threshold for this command is zero. Pass `--threshold` with the value from the frozen configuration to use the Dev-calibrated threshold.

```powershell
& .\.venv\baseline\Scripts\tcaqa.exe baseline-answer --model-dir $TcaqaModel --document examples/temporal-qa.txt --question 'What role did Mira hold in 2012?'
& .\.venv\baseline\Scripts\tcaqa.exe baseline-eval --data-dir data/processed/timeqa-v1 --model-dir $TcaqaModel --output data/processed/baseline-phase03 --per-variant 32
```

The evaluator reads the two official Dev variants. Seed 17 partitions pages by document ID before selecting 32 rows from each variant in each partition. A single null threshold is fitted on 64 calibration rows and applied to the separate 64-row reporting sample. Choose a new output directory for each replay. `frozen_config.json` records the threshold, sample IDs, runtime, model files, source hashes, and window settings. `metrics.json` and `predictions.jsonl` contain aggregate scores and per-row evidence.

The fast tokenizer uses 384-token sequences with a 128-token context overlap and runs CPU batches of four windows. Inference scores windows independently and returns one span of at most 30 tokens from the original document. The null margin is the best joint span logit minus the minimum CLS null logit across windows. The model abstains when the margin is at or below the threshold, when a question leaves insufficient context budget, or when there is no eligible span. Longer documents cost more inference time, and scoring windows independently limits reasoning across distant text.

EM and token F1 use TimeQA normalization and the best match among gold answers. Coverage divides answered rows by all rows. Selective risk divides non-exact answers by answered rows. Top span recall measures exact gold offsets for the best candidate before thresholding, among rows with gold spans. Answerability treats a returned span as a positive prediction. The report includes confusion counts, precision, recall, F1, balanced accuracy, and abstention precision and recall. Undefined ratios appear as `null`. These are Dev estimates for the text-only reference baseline. [Frozen Test results](reports/PHASE_09_EVALUATION.md#results-on-timeqa)

## Temporal extraction

Use the model-free development environment. The question command selects a single temporal constraint. The evidence command returns time mentions in a UTF-8 file with zero-based, end-exclusive offsets into its original text.

```powershell
& .\.venv\Scripts\tcaqa.exe temporal-parse --question 'Which office did she hold between Jan 2010 and 2011?'
& .\.venv\Scripts\tcaqa.exe temporal-parse --evidence evidence.txt
& .\.venv\Scripts\tcaqa.exe temporal-eval-dev --archive 'D:/D;Download/Time-Sensitive-QA-main.zip' --data-dir data/processed/timeqa-v1 --output data/processed/temporal-phase04
```

The parser supports the audited TimeQA point, range, before, and after forms. It also recognizes common English date and range variants, explicit `since` and `until`, and lexical approximation markers. Dates retain year, month, or day precision. Mixed ranges preserve each endpoint's granularity in the result wrapper. An exact decade uses its named year bounds. Approximate decade parts such as `early 1980s` keep the original wording and have no guessed subrange.

Open sides are indicated by explicit directional wording. Unknown bounds and unresolved reference times such as `present` keep that distinction from open sides. Reversed ranges, ambiguous numeric or abbreviated dates, unsupported eras, negated expressions, and questions with multiple date-like mentions stay unresolved. Inclusivity flags appear for explicit wording such as `before`, `on or before`, and `through`. Other endpoint policy decisions are part of Phase 05. The parser reports status and reason codes. Evidence mentions carry lexical provenance for later fact association and interval verification.

In Python, use `parse_question_time` and `extract_temporal_expressions` from `tcaqa.temporal.parser`. Use `normalize_fact_interval` from `tcaqa.temporal.normalization` to normalize separately supplied source annotation endpoints. Serialize `TemporalMention.interval.to_dict()` against the existing temporal interval schema. The enclosing mention carries source offsets and endpoint details.

The Dev report compares the selected question operator and exact character span to the slot aligned independently from the TimeQA generator templates. A recognized operator and span can count as an extraction match even when the date stays unresolved. The report separates normalization status and source fact annotation diagnostics from operator precision, recall, and F1. It also lists mismatches and hashes the source files. Choose a new output directory for each replay. These scores measure official Dev template extraction. Evidence extraction has a separate reviewed smoke sample, and Test remains reserved for later evaluation.

## Deterministic temporal reasoning

Use the model-free environment to compare a question with already established evidence validity labels.

```powershell
& .\.venv\Scripts\tcaqa.exe temporal-match --question 'Who held office before June 2010?' --evidence-start 'May 2009' --evidence-end 'May 2010'
& .\.venv\Scripts\tcaqa.exe temporal-match --question 'Who served from Dec 2010 to Feb 2011?' --evidence-start 2010 --evidence-end 2013
```

The examples return `MATCH` and `PARTIAL`, respectively. The result includes a reason code, an explanation, and the original query and evidence labels. The second example establishes January and February 2011 as shared comparison months. December 2010 falls within a coarser evidence boundary.

| Query operator | Full match condition |
|---|---|
| `point`, `range`, `during`, `since`, `until` | Evidence covers the requested calendar window at the query precision |
| `before`, `after` | The evidence window lies entirely on the requested side of the cutoff |
| `overlap` | Shared time is established. An overlap can also be established when the query contains the whole possible evidence window |

The engine compares half-open windows of Gregorian day ordinals. A bound includes its stated calendar bucket unless explicitly excluded or given a directional default. `before` and `until` exclude their cutoff by default, `after` excludes its cutoff, and `since` includes its lower label. Explicit inclusivity flags take precedence. For a finer query, an included coarser evidence boundary bucket contributes uncertainty while strictly interior buckets remain supported.

`PARTIAL` carries a guaranteed shared portion of the requested window or the evidence on the requested side of a directional cutoff. `NO_MATCH` means the possible evidence window and the query are disjoint. Approximate, unresolved, invalid, missing, or insufficiently precise inputs can return `UNKNOWN`. Open sides come from explicit flags or directional operators. An evidence open flag should be supplied only when its unbounded validity is established.

In Python, use `tcaqa.temporal.intervals.match_intervals(query, evidence)` with canonical interval objects or dictionaries, or with the typed or serialized Phase 04 mention wrapper. Keep the wrapper when per-endpoint granularity matters. A calendar-year label that could encode a decade boundary stays uncertain when the original precision has been lost. The `guaranteed_overlap` day ordinals are comparison fences, with null for an unbounded side. `allen_relation(left, right)` classifies resolved `DayWindow` pairs. The match result reports the relation in evidence-to-query order when the evidence projection is precise enough at the query resolution. Phase 06 handles evidence association and conflict verification. [Allen’s interval relations](https://urresearch.rochester.edu/institutionalPublicationPublicView.action?institutionalItemVersionId=10115)

## Evidence and consistency verification

Use the model-free environment to verify candidate values in a single supplied document. Give the verifier the resolved subject and relation, candidate answer texts, and claim spans. This ASCII example builds a complete request.

```powershell
$TcaqaStatement = 'Mira served as archivist from 2010 to 2013.'
$TcaqaVerification = @{
    request = @{
        question = 'What role did Mira hold in 2012?'
        document = @{ document_id = 'example'; text = $TcaqaStatement }
    }
    subject = 'Mira'
    relation = 'P39'
    candidates = @('archivist')
    claims = @(@{
        evidence_id = 'fact-1'
        subject = 'Mira'
        relation = 'P39'
        object = 'archivist'
        span = @{
            document_id = 'example'
            paragraph_id = $null
            start_char = 0
            end_char = $TcaqaStatement.Length
            text = $TcaqaStatement
        }
    })
}
New-Item -ItemType Directory -Force -Path data/processed | Out-Null
$TcaqaVerification | ConvertTo-Json -Depth 8 | Set-Content data/processed/verification-example.json -Encoding utf8NoBOM
& .\.venv\Scripts\tcaqa.exe verify-evidence --input data/processed/verification-example.json
```

The verifier checks the document ID, exact source slice, optional paragraph attribution, and complete assertion boundaries. Its literal assertion rules cover `P39` position held, `P54` team membership, `P108` employer, and `P166` award received. It records separate assertion and answer spans, and finds the attached time expression inside the same assertion. Their offsets are zero-based, end-exclusive Unicode character offsets in the supplied document. Open-ended clauses, unattached dates, and unresolved time expressions stay uncertain.

Optional `cardinality` is `exclusive`, `multi_valued`, or `unknown`. Provide exclusivity only for a reviewed subject–relation scope. A conflict requires distinct reviewed `object_id` values, source-supported facts, and guaranteed shared days in the requested time. Common object IDs can represent aliases. The source `relation_mode` is retained as provenance. Coarse boundary contact and missing policy or identity can leave the comparison uncertain. [TimeQA relation audit](reports/dataset_audit/PHASE_00_AUDIT.md#relation-metadata)

The canonical `result` cites evidence IDs for returned values. `evidence_records`, `evidence_findings`, `candidate_findings`, and `consistency_findings` resolve those IDs and explain rejected or uncertain claims. The verifier consumes supplied hypotheses through a limited literal grammar.

## Answerability and abstention

`decide-answerability` verifies the same single-document request and applies the Phase 07 decision policy. A returned answer needs verified source evidence, full temporal support at the requested precision, and consistent supplied facts. An abstention carries reason codes and a readable explanation. Partial support is described with the established comparison window when available. `UNANSWERABLE` applies when the supplied scoped evidence establishes disjointness for every supplied candidate. Other abstentions are `UNCERTAIN`.

```powershell
& .\.venv\Scripts\tcaqa.exe decide-answerability --input data/processed/verification-example.json
& .\.venv\Scripts\tcaqa.exe answerability-eval-dev --data-dir data/processed/timeqa-v1 --baseline-dir data/processed/baseline-phase03 --output data/processed/answerability-phase07.json
```

For scored decisions, pass `--calibration data/processed/answerability-phase07.json` and supply a top-level `null_margin` from the pinned model and scoring settings recorded in that report. Scored decisions use one top-span candidate. Missing margins and margins at or below the Dev threshold veto an otherwise verified answer. The `confidence_assessment` reports the empirical Dev answerability rate for the margin's bin. This rate estimates benchmark answerability within that bin. Unscored decisions support multiple verified values.

The replay checks saved predictions against the official Dev files, document grouping, canonical labels, and exact top-span offsets. It selects the threshold using calibration documents and reports abstention precision and recall, answerability F1, coverage, selective risk, and a risk–coverage curve on separate reporting documents. The Dev report measures the saved confidence signal. The combined verifier and decision gate are evaluated on labeled synthetic cases. [Phase 07 results](BUILD_LOG.md#phase-07--2026-11-23)

## Ask a question about one local document

Use `ask` with one UTF-8 text file and one English question, as shown in the [quick demo](#quick-demo). The JSON `result` follows the verification-result schema. The response also includes the original question and time parse, resolved scope, evidence records with exact source offsets, and verification findings. Each candidate's evidence IDs resolve to its source records. Text output prints the decision, temporal status, explanation, and citations for returned answers.

Question templates cover four relations. Use a literal temporal phrase at the end of the question.

| Example question | Examples of supported document wording |
|---|---|
| What role did Mira hold in 2012? | Mira served as archivist from 2010 to 2013. |
| Which team did Mira play for in 2012? | Mira played for River City in 2012. |
| Who did Mira work for in 2012? | Mira worked for The Harbor Lab in 2012. |
| Which awards did Mira receive in 2012? | Mira won the award Laurel in 2012. |

Use Python's `tcaqa.pipeline.answer_question(request)` with the fields in [the runtime request schema](schemas/question_request.schema.json). Optional paragraphs must contain their exact source text. Supply offsets when a paragraph's text repeats. The API resolves uniquely occurring paragraph text to offsets when they are omitted.

Use the existing Phase 03 CPU environment and pinned weights for neural span extraction. The calibrated path requires the Phase 07 Dev report from the preceding section.

```powershell
& .\.venv\baseline\Scripts\tcaqa.exe ask --document examples/temporal-qa.txt --question 'What role did Mira hold in 2012?' --model-dir models/minilm-uncased-squad2-934656c --calibration data/processed/answerability-phase07.json
```

MiniLM proposes one top span. Its exact occurrence needs verified support for the requested time, and a configured calibration can veto it. Include the award question in the default rules mode to exercise multiple answers. Both modes use local document text and the same temporal and consistency checks. The pipeline handles literal assertions and conservatively abstains on unsupported wording and incomplete validity. It has limited coverage of paraphrases, pronouns, and statements that depend on neighboring sentences.

## TimeQA benchmark

The rules track covers all 8,053 held-out rows. The matched MiniLM comparison uses 128 fixed rows across four variants. Start with the [reproduction workflow](docs/HANDOFF.md#reproduce-the-frozen-benchmark) to rebuild normalization, Dev calibration, and the benchmark from the original ZIP. The [evaluation report](reports/PHASE_09_EVALUATION.md) documents split metrics, ablations, and the separate synthetic controls.

## External workflow references

- OpenAI, [Iterating Development Workflows with Codex](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex)
- OpenAI, [Run long horizon tasks with Codex](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)
- OpenAI, [AGENTS.md instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- OpenAI, [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- GitHub, [Spec Kit](https://github.github.com/spec-kit/)
- Google, [Rules of Machine Learning](https://developers.google.com/machine-learning/guides/rules-of-ml)
- Hugging Face, [Evaluation considerations](https://huggingface.co/docs/evaluate/considerations)
- pytest, [Good integration practices](https://pytest.org/en/stable/explanation/goodpractices.html)
