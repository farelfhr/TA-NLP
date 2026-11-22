# TCA-QA handoff

TCA-QA 0.1.0 is an English single-document temporal QA research prototype. The CLI and Python API return a source-cited answer when the document supports the requested time, or a structured abstention. The bundled demo exercises both decisions. The held-out TimeQA run found **zero coverage for the strict pipeline**. The project-level benchmark usefulness gate remains open. [Quick demo](../README.md#quick-demo) · [Phase 09 results](../reports/PHASE_09_EVALUATION.md#results-on-timeqa)

## What is implemented

| Area | Delivered |
|---|---|
| Data | Read-only TimeQA ZIP ingestion, ten versioned canonical split/variant files, exact answer-span offsets, and validation reports. |
| Temporal understanding | English time normalization, calendar interval comparison, explicit granularity and unknown boundaries, and partial-overlap diagnostics. |
| Evidence and decisions | Literal fact extraction, source verification, interval and consistency checks, reason-coded abstention, and an optional Dev-calibrated confidence veto. |
| Interfaces | `tcaqa ask` for one UTF-8 document and one question, canonical JSON or text output, and `tcaqa.pipeline.answer_question`. |
| Evaluation | Frozen standard QA, temporal QA, full-system and ablation comparisons, paired human paraphrases, and separate hand-labeled robustness fixtures. |

## Set up, test, and demo

Use CPython 3.12 x64 and PowerShell 7 from the repository root. Follow the Windows setup for a fresh model-free virtual environment, run the validation commands, and try the three local demo queries. The benchmark also needs the separate pinned CPU environment and the five verified MiniLM files. [Windows setup](../README.md#windows-setup) · [Tests](../README.md#validation) · [Quick demo](../README.md#quick-demo) · [MiniLM setup](../README.md#standard-extractive-qa-baseline)

A successful answer cites the exact document slice and exposes a temporal match in JSON. The 2020 demo asks outside the documented periods and returns `ABSTAIN` with `DISJOINT_INTERVALS`. A valid abstention exits successfully. Input, configuration, and source errors are reported on stderr.

## Data and model provenance

- **TimeQA.** Wenhu Chen, Xinyi Wang, and William Yang Wang, *A Dataset for Answering Time-Sensitive Questions*, NeurIPS Datasets and Benchmarks 2021. The release aligns time-varying Wikidata facts with Wikipedia passages and includes generated Easy/Hard and human-paraphrased variants. The supplied `Time-Sensitive-QA-main.zip` is 128,900,682 bytes with SHA-256 `dc2d0f40e889218135e860d00d2efad3a84c13fadb5becca74e4eccc09caa3b5`. Its upstream data and code carry BSD 3-Clause terms. Retain the source attribution and the full notice, conditions, and disclaimer from the ZIP's `LICENSE` when redistributing applicable material. The archive and normalized data are local artifacts. [Paper](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/file/1f0e3dad99908345f7439f8ffabdffc4-Paper-round2.pdf) · [Upstream release](https://github.com/wenhuchen/Time-Sensitive-QA) · [Upstream license](https://github.com/wenhuchen/Time-Sensitive-QA/blob/main/LICENSE) · [Archive audit](../reports/dataset_audit/PHASE_00_AUDIT.md)
- **MiniLM.** The optional scorer uses deepset's `minilm-uncased-squad2` at revision `934656cdda79824eabf503ed56e15c01ddbdbe3f`, licensed CC BY 4.0. It loads pinned local safetensors and a fast tokenizer with PyTorch 2.8.0 CPU and Transformers 4.57.6. The model weight is about 133 MB. Each pass uses windows of 384 tokens with 128 tokens of context overlap and proposes one span. The frozen configuration records the exact checksum of each file, the tokenizer, and the runtime settings. [Pinned model and license](https://huggingface.co/deepset/minilm-uncased-squad2/tree/934656cdda79824eabf503ed56e15c01ddbdbe3f) · [Frozen configuration](../reports/PHASE_09_FROZEN.json)

## Reproduce the frozen benchmark

Complete both environment setups and place the audited ZIP at a known path. Run the following in PowerShell 7 from the repository root. Set `$TcaqaArchive` to your ZIP path and choose a fresh `$TcaqaRun` directory.

```powershell
$TcaqaArchive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
$TcaqaRun = 'data/processed/handoff-replay'
$TcaqaCli = '.\.venv\Scripts\tcaqa.exe'
$TcaqaPy = '.\.venv\Scripts\python.exe'
$TcaqaModelCli = '.\.venv\baseline\Scripts\tcaqa.exe'
$TcaqaModelPy = '.\.venv\baseline\Scripts\python.exe'
$TcaqaModel = 'models/minilm-uncased-squad2-934656c'
$TcaqaData = Join-Path $TcaqaRun 'timeqa-v1'
$TcaqaBaseline = Join-Path $TcaqaRun 'baseline-dev'
$TcaqaDev = Join-Path $TcaqaRun 'answerability-dev.json'
$TcaqaFrozen = Join-Path $TcaqaRun 'frozen.json'
$TcaqaResults = Join-Path $TcaqaRun 'results'

if (Test-Path -LiteralPath $TcaqaRun) { throw 'Choose a fresh replay directory.' }
if ((Get-FileHash -LiteralPath $TcaqaArchive).Hash -ine 'dc2d0f40e889218135e860d00d2efad3a84c13fadb5becca74e4eccc09caa3b5') {
    throw 'The archive differs from the audited TimeQA ZIP.'
}
New-Item -ItemType Directory -Path $TcaqaRun -Force | Out-Null

$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $TcaqaCli normalize-timeqa --archive $TcaqaArchive --output $TcaqaData
if ($LASTEXITCODE -ne 0) { throw 'Check the TimeQA validation report.' }
& $TcaqaModelCli baseline-eval --data-dir $TcaqaData --model-dir $TcaqaModel --output $TcaqaBaseline --per-variant 32
if ($LASTEXITCODE -ne 0) { throw 'Dev scoring failed.' }
& $TcaqaCli answerability-eval-dev --data-dir $TcaqaData --baseline-dir $TcaqaBaseline --output $TcaqaDev
if ($LASTEXITCODE -ne 0) { throw 'Dev calibration replay failed.' }
& $TcaqaPy -m tcaqa.benchmark freeze --data $TcaqaData --calibration $TcaqaDev --model $TcaqaModel --model-rows-per-file 32 --output $TcaqaFrozen
if ($LASTEXITCODE -ne 0) { throw 'Benchmark freeze failed.' }
Get-FileHash $TcaqaFrozen, 'reports/PHASE_09_FROZEN.json'
& $TcaqaModelPy -m tcaqa.benchmark run --data $TcaqaData --archive $TcaqaArchive --calibration $TcaqaDev --model $TcaqaModel --frozen $TcaqaFrozen --output $TcaqaResults
if ($LASTEXITCODE -ne 0) { throw 'Frozen benchmark failed.' }
Get-FileHash (Join-Path $TcaqaResults 'metrics.json'), (Join-Path $TcaqaResults 'predictions.jsonl'), (Join-Path $TcaqaResults 'synthetic.json')
```

Equal freeze hashes identify a replay of the archived configuration. The fingerprint covers source bytes, the Dev report, and runtime provenance. A different machine can produce a different fingerprint. Keep that run's freeze and metrics labeled as a local reproduction, and compare its Dev threshold, sampled IDs, and outputs against the archived results. Git preserves LF in the hashed sources and schemas. Model artifacts, virtual environments, and generated rows stay under ignored paths. [Historical fingerprints and metrics](../reports/PHASE_09_EVALUATION.md#artifacts)

The handoff verification used a fresh model-free environment and the existing pinned CPU environment. The normalized data, Dev results, frozen configuration, and all three Test outputs matched the original SHA-256 hashes. [Validation record](../BUILD_LOG.md#phase-10--2026-11-23)

## Known issues and next work

- **Benchmark coverage is the acceptance blocker.** Across 8,053 held-out rows, the strict rules pipeline found 4,749 unresolved question scopes and 2,876 cases without a recognized scoped assertion. The strict neural comparison also returned zero answers. The headline EM comes from correctly abstaining on gold-empty questions. Selective risk is undefined at zero coverage. [Failure analysis](../reports/PHASE_09_EVALUATION.md#temporal-cues-relation-subgroups-and-failure-analysis)
- **The successful demo uses a limited grammar.** Automatic extraction covers literal forms for positions, teams, employers, and awards. Paraphrases, pronouns, and cross-sentence facts often remain unresolved. Partial coverage produces abstention under the current decision policy. [Decision log](../DECISIONS.md)
- **The evaluation is CPU-bounded and has known dependencies between variants.** The neural comparison uses 32 examples per file. Human Test and main Test share factual instances. Dev calibration has three unanswerable examples. The separately labeled synthetic tests exercise specific boundaries and conflicts. [Frozen protocol](../reports/PHASE_09_EVALUATION.md#frozen-protocol)

The next engineering task is to improve question scope resolution and source fact extraction on Train and Dev, then freeze a new evaluation and measure coverage together with selective risk on an independently held-out set. [Project status](../STATUS.md)
