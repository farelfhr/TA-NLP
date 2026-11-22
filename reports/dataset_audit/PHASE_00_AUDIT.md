# Phase 00 audit

## Scope and workspace

Audit date **2026-11-23**. The workspace at `D:\Dev\TA-NLP` is a planning kit. Its root contains the project briefs, logs and decision records. `phases/` has the implementation gates, `schemas/` has five canonical JSON Schemas, `docs/` and `prompts/` have supporting material, and `.codex/` holds agent configuration. The audit found no Git work tree, application package, test suite, packaging manifest, CI configuration or local raw dataset. Git 2.53.0.windows.3 is available. `git status --short --branch`, `git rev-parse --show-toplevel` and workspace `git diff --check` could not operate on a work tree.

The supplied archive was read directly at `D:\D;Download\Time-Sensitive-QA-main.zip` without extracting it. The size is 128,900,682 bytes and SHA-256 is `DC2D0F40E889218135E860D00D2EFAD3A84C13FADB5BECCA74E4ECCC09CAA3B5`. The ZIP comment is `38b05989070c1168b2bef3d5a2656afeeba763dc`. All 40 ZIP entries passed CRC validation. The inventory includes 34 files and six directory entries. The archive README, LICENSE and paper identify the release as TimeQA from Wenhu Chen, Xinyi Wang and William Yang Wang, with a BSD 3-Clause release notice. Preserve those notices and the original source attribution. [TimeQA paper and datasheet](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/file/1f0e3dad99908345f7439f8ffabdffc4-Paper-round2.pdf)

The audit performed static source review, schema checks and data scans. It used no experimental predictions, test-based tuning, installations or model weights. The workspace write scope is this report and the requested status update. Phase 01 requires owner approval.

## Raw schema and gold evidence

- All 10 QA files are JSON Lines. The four Train files have inner gzip payloads. The six dev/test files are plain text inside the ZIP. The five annotation files are JSON arrays. `relations.json` and `Process.ipynb` are JSON objects. The JSON dataset bytes are ASCII-compatible UTF-8 with escaped characters. Parse with UTF-8 and use decoded Python string indices for offsets.
- Each of the 45,492 QA rows has a string `idx`, `question` and `context`, a string array `targets`, and `paragraphs` entries with string `title` and `text`. IDs parse as page, relation and ordinal. Four Train files carry parallel integer `from` and `end` arrays. QA dev/test files omit both fields. The only observed empty answer encoding is `[""]`, with `[0]`/`[0]` in Train. There were zero null elements, empty target lists or mixed empty/nonempty targets. Repeated strings can occupy multiple slots.
- The 5,638 annotation records have `index`, `type`, `link`, `questions` and `paras`. An optional boolean `succ` appears on 860/196/179 official train/dev/test records. Each official segment has `[[raw_start, raw_end], answer_annotations]`. Human segments replace the bound pair with the rewritten question string. Each answer annotation has `para`, `from`, `end` and `answer`. `paras` is the ordered original string list, including headings and title.
- `Process.ipynb` cells 5 and 8, indexed from zero, compute QA offsets by adding previous paragraph lengths plus one joining space and use `passage[from_:end_]`. The audit checked every span in both layers. All 29,602 nonempty QA span slots and all 21,455 nonempty annotation span slots matched a **zero-based, end-exclusive** slice. The 4,303 QA and 2,855 annotation empty sentinels were `0:0`. No alignment, paragraph-reference, whitespace or Unicode mismatches were observed.
- Every row with an annotation ordinal in its own split matched the ordered targets and exact `" ".join(paras)` context. All stored QA span pairs for these rows also matched the paragraph-to-context translation. The remaining 520 Hard rows are generated empty negatives, with 373/66/81 in train/dev/test. Preserve their synthetic provenance and avoid treating them as naturally observed abstention cases.
- The notebook builds the baseline `paragraphs` field with heading heuristics, chunking and a cap of 100 passages. Joining the chunks fails to reconstruct the canonical context in every QA row, even after individually stripping chunk edges. All stripped chunk texts occur somewhere in the context, but some nonempty gold slots are absent as exact substrings of any delivered chunk. Anchor evidence to the full `context` and derive windows with explicit offsets.
- The five workspace JSON Schemas passed Draft 2020-12 meta-schema checking. They specify an internal boundary. The two schemas with relative references to `temporal_interval.schema.json` will need a local registry when validating instances. Instance validation and adaptation belong to the approved implementation phases.

A minimal source example uses `/wiki/Knox_Cunningham#P39#0`. Train Easy has `targets=["Ulster Unionist MP for South Antrim"]`, `from=[2162]` and `end=[2197]`. Its source annotation is group `/wiki/Knox_Cunningham#P39`, ordinal 0, endpoint strings `["May 1955","Apr 1956"]`, and `{"para":7,"from":64,"end":99,"answer":"Ulster Unionist MP for South Antrim"}`. The answer slice and the valid-time annotation are separate source fields. For held-out examples, the annotation link can supply gold offsets in the evaluator. Limit model inputs to the question and supplied document.

### QA counts and lengths

IDs are unique within every file. The row count therefore equals the ID count in each row of the table. Multi-answer counts use distinct nonempty answer strings. Missing chunk slots count nonempty target occurrences without an exact match in any chunk.

| Split and variant | Rows / unique IDs | Pages / contexts¹ | Page–relation groups | Distinct question strings | Empty targets | Multi-answer | Missing chunk slots |
|---|---:|---:|---:|---:|---:|---:|---:|
| train easy | 14308 | 3500 | 3561 | 14293 | 1776 | 1021 | 187 |
| train hard | 14681 | 3500 | 3561 | 14657 | 2149 | 1021 | 187 |
| dev easy | 3021 | 748 | 750 | 3016 | 347 | 224 | 38 |
| dev hard | 3087 | 748 | 750 | 3076 | 413 | 224 | 38 |
| test easy | 2997 | 749 | 750 | 2995 | 384 | 191 | 24 |
| test hard | 3078 | 749 | 750 | 3074 | 465 | 191 | 24 |
| human_train easy | 1171 | 318 | 320 | 1170 | 189 | 83 | 14 |
| human_train hard | 1171 | 318 | 320 | 1170 | 189 | 83 | 14 |
| human_test easy | 989 | 257 | 257 | 987 | 159 | 49 | 5 |
| human_test hard | 989 | 257 | 257 | 988 | 159 | 49 | 5 |

¹ Page and context-hash cardinalities coincided in each file. A page is derived from the ID and a context is hashed from its exact decoded text.

The length table uses minimum, p50, p95 and maximum, with rank `floor((n−1)×p)` on sorted values. Words here are whitespace-delimited. Targets use `list length × number of rows`.

| Split and variant | Question characters | Context characters | Context words | Paragraph chunks | Target slots |
|---|---|---|---|---|---|
| train easy | 35/62/84/133 | 899/6671/26700/128647 | 165/1220/4880/22037 | 3/19/71/100 | 1×13279, 2×875, 3×149, 4×4, 5×1 |
| train hard | 32/63/87/127 | 899/6671/26631/128647 | 165/1222/4861/22037 | 3/19/71/100 | 1×13652, 2×875, 3×149, 4×4, 5×1 |
| dev easy | 38/61/84/116 | 832/6489/27062/87854 | 169/1183/4926/15984 | 4/19/74/100 | 1×2796, 2×197, 3×28 |
| dev hard | 34/63/88/120 | 832/6478/27001/87854 | 169/1178/4841/15984 | 4/19/73/100 | 1×2862, 2×197, 3×28 |
| test easy | 38/61/81/125 | 803/6967/29382/78916 | 163/1290/5460/13859 | 3/20/79/100 | 1×2805, 2×158, 3×33, 4×1 |
| test hard | 35/63/86/129 | 803/6944/29382/78916 | 163/1287/5460/13859 | 3/20/79/100 | 1×2886, 2×158, 3×33, 4×1 |
| human_train easy | 34/77/126/180 | 1025/6963/28963/92584 | 191/1273/5670/15994 | 4/20/78/100 | 1×1088, 2×68, 3×15 |
| human_train hard | 33/78/131/192 | 1025/6963/28963/92584 | 191/1273/5670/15994 | 4/20/78/100 | 1×1088, 2×68, 3×15 |
| human_test easy | 35/77/113/167 | 803/8909/37052/62289 | 163/1611/6626/10855 | 3/25/91/100 | 1×940, 2×41, 3×8 |
| human_test hard | 32/76/113/179 | 803/8909/37052/62289 | 163/1611/6626/10855 | 3/25/91/100 | 1×940, 2×41, 3×8 |

### Annotation counts

| Split | Records / unique groups | Unique pages / contexts | Segments | Empty segments | Distinct multi-answer segments | Nonempty answer slots |
|---|---:|---:|---:|---:|---:|---:|
| Train | 3,561 | 3,500 | 14,308 | 1,776 | 1,021 | 13,721 |
| Dev | 750 | 748 | 3,021 | 347 | 224 | 2,927 |
| Test | 750 | 749 | 2,997 | 384 | 191 | 2,840 |
| Human Train | 320 | 318 | 1,171 | 189 | 83 | 1,080 |
| Human Test | 257 | 257 | 989 | 159 | 49 | 887 |

## Split integrity

Easy and Hard share every Easy ID within the corresponding split. Same-split Easy/Hard overlaps in distinct exact question strings are 424/87/75/122/104 for train/dev/test/human train/human test. The official combinations below take the union across Easy and Hard before measuring unique keys. Exact document identity uses SHA-256 of the unmodified context. Near means one insertion, deletion or substitution after NFKC, casefolding and Unicode word tokenization, for nonidentical questions of at least five tokens. This detects close wording and shared templates without establishing paraphrase equivalence.

| Main split pair | IDs | Pages / identical contexts | Page–relation groups | Exact questions | Near normalized pairs | Near pairs sharing a group | Identical document-span facts | Same interval-answer facts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Train / dev | 0 | 26 | 0 | 0 | 70 | 0 | 0 | 0 |
| Train / test | 5 | 33 | 1 | 1 | 116 | 1 | 1 | 3 |
| Dev / test | 5 | 8 | 1 | 1 | 16 | 0 | 3 | 9 |

Document-span facts use page–relation group, exact context, paragraph index, offsets and raw answer. Interval-answer facts use page–relation group, raw endpoint strings and normalized answer. The normalized exact-question overlap is the same as the exact-question column here.

- **Train / test** shares `/wiki/William_Carvalho#P54` with five repeated IDs and identical context. The annotated `#1` interval and label change from an empty target in train to a named club in test. At `#4` both the interval and club differ. Split plus group plus ordinal identifies the source annotation safely.
- **Dev / test** shares `/wiki/Attaphol_Buspakom#P54` with five repeated IDs, identical context, and the same five interval pairs. The dev `#2` answer array contains two teams, and the test `#2` array retains only the national team. Several segments reuse the same document spans.
- **Human Train** shares all 1,171 IDs and all 320 groups with main Train. **Human Test** shares all 989 IDs and all 257 groups with main Test. Human Test also shares 17 contexts and zero groups with main Train, plus six contexts, one group and five IDs with main Dev. Human Train and Human Test share two contexts, zero groups and zero IDs. Treat human variants as paired paraphrase evaluations and account for dependence in aggregations.

**Suggested evaluation protocol.** Preserve all official splits and report official results with these caveats. Add a frozen page/context-disjoint sensitivity view by excluding evaluation rows whose page or exact context occurs in earlier splits used for fitting or calibration. Keep Easy/Hard and human siblings together by page when defining any new grouped partition. Predeclare and report filters, held-out counts and metrics separately. Keep Test and Human Test out of fitting, threshold calibration and defect-driven policy changes.

## Temporal annotations and generated questions

| Official annotation diagnostic | Train | Dev | Test |
|---|---:|---:|---:|
| Year endpoint strings | 19,891 | 4,269 | 4,360 |
| Month endpoint strings | 8,725 | 1,773 | 1,634 |
| January endpoint strings | 778 | 157 | 138 |
| Endpoint occurrences with year below 1000 | 46 | 10 | 0 |
| Equal `(year, month or 0)` keys | 859 | 169 | 174 |
| Reversed `(year, month or 0)` keys | 22 | 4 | 1 |
| Reversed even across possible year/month bounds | 14 | 1 | 0 |
| Boundary contact, same nonempty answer set | 141 | 37 | 16 |
| Boundary contact, different nonempty answer sets | 5,725 | 1,239 | 1,178 |
| Strict overlap, different nonempty answer sets | 0 | 1 | 1 |

All official endpoints parse as a positive integer year or month name plus positive integer year. No day, decade, explicit open, blank or approximate annotation endpoint was found. The short-year bucket includes historically plausible values as well as suspicious strings such as `Sep 19`. Certain reversal uses the earliest possible start month and latest possible end month. Overlap diagnostics use the lexical tuple keys, exclude reversed and empty-answer segments, and detect strict overlap in Amsterdam `P6` and William Carvalho `P54`. They provide review candidates. They do not settle endpoint inclusivity, actual conflict or relation exclusivity.

`Process.ipynb` cells 1 and 5 show that parsing collapses explicit January into a year-level value. The generator uses `in` for endpoints at most two computed months apart, including reversed inputs. Easy otherwise uses `from … to …`. Hard can sample an interior or boundary date, a subrange, an early/late decade, or a `before` / `after` question for first/last ordinals. For one-segment groups the first-ordinal branch wins. The generated phrasing inherits the selected segment's answers. A `before` or `after` label establishes how the generator chose a query for an annotation, and offers no evidence that a fact applied throughout an entire half-line. The paper allowed some month-level labels to be inferred from coarser text, so support at the required precision must be verified from the document. [TimeQA paper, ``2.1–2.2](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/file/1f0e3dad99908345f7439f8ffabdffc4-Paper-round2.pdf)

| Split | Easy from / in | Hard in / between / before / after | Hard early/late decade subset | Hard padded negatives |
|---|---|---|---:|---:|
| Train | 13,228 / 1,080 | 6,701 / 5,617 / 1,210 / 1,153 | 926 | 373 |
| Dev | 2,805 / 216 | 1,406 / 1,204 / 229 / 248 | 201 | 66 |
| Test | 2,776 / 221 | 1,411 / 1,152 / 252 / 263 | 167 | 81 |

The query scan matches the typed templates in `relations.json`, with an observed alternate `P463` wording in 191/43/45 Hard rows. All annotated rows matched the expected operator family for their annotation ordinal, and every Easy specifier matched the notebook rendering. Hard sampled dates and full natural-language entailment remain unverified as gold temporal labels.

### Relation metadata

`relations.json` has 102 Wikidata-style properties with `meaning`, `template` and `mode`. There are 76 `accumulate` properties with 128 subject/time templates using `$1` and `$4`, eight `pointwise` with 14 using `$1` and `$2`, and 18 `n/a` with empty template lists. Across main train/dev/test, 70/52/50 distinct property IDs are represented and their union is 71. The replay prints the 31 unrepresented IDs.

The generator uses `accumulate` to select Hard groups eligible for empty padding up to three rows. The source does not declare a logic engine rule for exclusivity. Pointwise records have 10/8/3 segments with multiple distinct answers, including two award answers for a single `P166` time segment. Carry the property and mode as provenance and require explicit relation semantics before assigning conflicts.

### Human wording and label consistency

All Human Train and Human Test annotation entries join to their corresponding official annotation by group and ordinal with identical source paragraphs and ordered answer dictionaries. The notebook's specific `from … to …` range recognizer found 1,050/1,171 (89.7%) and 888/989 (89.8%) in Human Train/Test. Hard changed every recognized question. Easy changed 84/54, largely format or precision effects. The extracted endpoints matched the official annotation exactly in 978/835 recognized rows, with another 44/35 matching after the notebook's January conversion. The residual 28/18 need review. The raw questions can include shortened or edited dates, relative events and temporal ordinals.

| First detectable temporal wording¹ | Human Train raw / Easy / Hard | Human Test raw / Easy / Hard |
|---|---:|---:|
| From–to style range | 1,046 / 1,044 / 0 | 888 / 884 / 0 |
| Between–and range | 1 / 1 / 467 | 0 / 0 / 353 |
| Before or similar | 4 / 4 / 85 | 0 / 0 / 67 |
| After or similar | 4 / 4 / 99 | 0 / 0 / 82 |
| Other range | 10 / 10 / 9 | 6 / 6 / 6 |
| Decade | 0 / 0 / 87 | 1 / 1 / 79 |
| Date or year | 103 / 105 / 421 | 88 / 92 / 396 |
| Short-year context | 2 / 2 / 1 | 0 / 0 / 0 |
| No absolute cue under these patterns | 1 / 1 / 2 | 6 / 6 / 6 |

¹ These are lexical buckets from the included patterns, with range precedence over single dates. They measure observable words, support neither parser accuracy nor an unanswerability label, and differ from the notebook's recognizer. Whole normalized gold answer phrases occur in 33 Train and 14 Test human questions in each of the raw, Easy and Hard views. Some mentions are subject-name overlaps. Treat counts as a shortcut signal requiring manual adjudication.

## Baseline source and environment

- **BigBird** is extractive. `BigBird/main.py` lines 89–145 translate `from` plus target length into token positions and read both gzip and plain JSONL. Lines 432–496 add a null classifier, use CUDA and evaluate the configured `dev_file`. The config uses sequence limit 4,096, stride 2,048 and query limit 36. Checkpoint evaluation code can replace a prior candidate with a subsequent null window. Read it as a historical design, including its aggregation behavior.
- **FiD** is generative. `FiD/main.py` lines 60–99 read the same formats, sample a target and consume same-document title/text chunks in order. Lines 169–199 configure CUDA and a T5 or external checkpoint. Lines 276–323 generate answers from the configured `dev_file` without source offsets. The config takes up to 100 chunks at 200 tokens per chunk. Both baseline trees ship only Easy/Hard dataset configs. The README's `human_hard` invocation would need a config or explicit override.
- **Legacy compatibility.** BigBird's README pins Transformers 4.8.2 and PyTorch 1.8.1+cu102. FiD uses Transformers 3.0.2 and PyTorch 1.6.0. The historical Windows wheels top out at CPython 3.9 and 3.8 respectively. Both README environments also list Hydra 1.0.6 and OmegaConf 2.1.0, while the former requires OmegaConf ≥2.0.5 and <2.1. Keep both as source references. A separate historical reproduction would need a corrected isolated dependency manifest, matching CUDA hardware and explicit approval. [PyTorch historic wheels](https://download.pytorch.org/whl/torch_stable.html), [Hydra 1.0.6 requirements](https://raw.githubusercontent.com/facebookresearch/hydra/v1.0.6/requirements/requirements.txt)
- **Metric semantics.** `utils.py` normalizes answers and takes the maximum EM and token F1 across target strings independently, then averages over prediction keys. It emits a missing-prediction warning. For comparability, retain a benchmark-style metric with complete ID coverage and report answer-set completeness, span support, coverage and selective risk separately. Paper metrics are historical and this audit ran no baselines. [TimeQA paper, `4](https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/file/1f0e3dad99908345f7439f8ffabdffc4-Paper-round2.pdf)

| Resource | Observed |
|---|---|
| OS | Windows 11 Pro x64, build 26300 |
| CPU | Intel Core i5-10310U, four physical cores / eight logical processors |
| RAM | 15.72 GiB OS-visible, about 2.09 GiB free in the initial snapshot |
| GPU and CUDA | Intel UHD Graphics, driver 31.0.101.2137. No NVIDIA device, `nvidia-smi`, `nvcc` or `CUDA*` environment entry was observed |
| Storage | About 2.43 GiB free on C: and 12.72 GiB on D: at inspection |
| Python | Default x64 3.14.4, also x64 3.12.1 and 3.11.7 via `py`. pip 26.0.1 and uv 0.13.8 available |
| Installed packages | Python 3.12 has jsonschema 4.26.0, with no torch/Transformers/pytest/Ruff. Python 3.14 has pytest 9.1.1 and Ruff 0.16.8, and Python 3.11 has pytest 8.2.0. Torch and Transformers were absent on all three |
| Other tooling | Git available. WSL launcher reports WSL is uninstalled. Conda was absent from command resolution |

Free resources fluctuate. One initial full-scan attempt hit a transient `MemoryError`. The streaming retry finished. Windows-native execution, incremental input processing and controlled concurrency are appropriate for this host.

## Proposed implementation stack

1. **Phase 01 after approval.** Use Python 3.12 x64, a project-local `venv`, pip and `pyproject.toml`. Record a supported 3.12 patch version and resolve pinned dependencies in the approved setup. Use `argparse`, typed dataclasses, `json`/`gzip`/`zipfile` and `datetime`/`re`. Use `jsonschema` with the local Draft 2020-12 contracts and pytest/Ruff as development tools. Establish model-free smoke tests and a Git checkout, and keep raw files, derived data, caches and checkpoints out of Git. Store bulky approved assets on D: if the available space still favors it.
2. **Phase 02 after its gate.** Stream QA records and parse annotation arrays per file. Preserve raw target strings and precision, split-scoped identifiers and provenance. Validate offsets and keep the archive immutable. Keep malformed date rows visible with unresolved status and retain generated-negative provenance. Build deterministic fixtures for offset joins, unclear boundaries and legitimate successor facts.
3. **Phase 03 candidate.** Use an optional Windows CPU PyTorch/Transformers environment with direct `AutoTokenizer` and `AutoModelForQuestionAnswering`. Start with frozen `deepset/minilm-uncased-squad2` at `934656cdda79824eabf503ed56e15c01ddbdbe3f`. The model has about 33.4 million parameters, a 512-position limit and a roughly 133 MB safetensors file under CC BY 4.0. Confirm fast-tokenizer offsets with a smoke test, set an explicit sequence limit, window the same document with overlap, map predictions back to original offsets and deduplicate spans. Start with small batches on CPU. Measure span recall and latency on Dev and calibrate null/abstention scores there. License, model metadata and CPU support are documented. Exact package pins, performance and runtime fit remain to be verified in the approved implementation phase. [Pinned model files](https://huggingface.co/deepset/minilm-uncased-squad2/tree/934656cdda79824eabf503ed56e15c01ddbdbe3f), [PyTorch Windows setup](https://pytorch.org/get-started/locally/), [Transformers QA preprocessing](https://huggingface.co/docs/transformers/en/tasks/question_answering#preprocess)

The phase decisions still open are the stack approval and the future formal policy for endpoint inclusivity, partial support, approximate or ambiguous ranges, and relation-specific conflict. Keep these in the owner review for their respective phases.

## Operational risks from this audit

| Finding | Effect | Proposed handling |
|---|---|---|
| Shared exact documents and repeated IDs across official splits | Benchmark scores can include previously seen documents or facts. ID-only joins can silently select a different gold label | Preserve original splits and source metadata. Report the frozen disjoint sensitivity view as an additional result |
| Official and human variants share gold facts | Human scores are correlated with the original benchmark | Evaluate as pairs. Report cross-split overlap and preserve page groups |
| Complete text and baseline chunks diverge | Chunk-only inference can miss gold spans, and chunk concatenation breaks offsets | Window the full document and keep character provenance |
| Generator can collapse precision and introduce synthetic negatives | Labels may overstate document-supported precision or mix distinct abstention scenarios | Preserve raw precision and negative provenance. Audit ambiguous grounded evidence separately |
| Most interval contacts have different answers, and pointwise permits multi-answer | A global exclusivity rule would mark legitimate succession or simultaneous values as conflicts | Require temporal and relation-specific evidence for conflicts. Add explicit fixtures |
| Historical baselines expect CUDA and incompatible runtimes | Direct reuse could fail before evaluation | Keep the sources for comparison and use the proposed CPU-first development baseline |

## Validation and reproduction

The archive CRC scan, raw JSON parsing, exhaustive annotation and QA span checks, split comparisons, temporal-template checks and schema meta-validation ran read-only. The scripts below use the local Python 3.12 launcher and the archive's absolute path. The five embedded Python blocks passed compilation and `py -3.14 -B -m ruff check --no-cache --select E9,F63,F7,F82 --stdin-filename audit_block.py -`. Workspace Git validation was unavailable because there is no checkout. Before and after SHA-256 snapshots found only the report addition and the status edit, and the raw archive hash matched. There is no application test suite or repository lint/type configuration to run for Phase 00.

<details>
<summary>Complete ZIP member inventory</summary>

The ZIP sizes distinguish compressed bytes and member bytes. Decoded bytes are counted after inner gzip decompression where applicable. JSON object counts are top-level key counts. Prefix all member paths with `Time-Sensitive-QA-main/`.

| Member | ZIP compressed bytes | ZIP member bytes | Decoded bytes | Encoding | Format | Count |
|---|---:|---:|---:|---|---|---:|
| `/` | 0 | 0 | 0 | - | directory | - |
| `.gitignore` | 967 | 1799 | 1799 | ASCII | text | - |
| `BigBird/` | 0 | 0 | 0 | - | directory | - |
| `BigBird/__init__.py` | 0 | 0 | 0 | ASCII | Python | - |
| `BigBird/config.yaml` | 198 | 283 | 283 | ASCII | YAML source | - |
| `BigBird/dataset/` | 0 | 0 | 0 | - | directory | - |
| `BigBird/dataset/easy.yaml` | 87 | 137 | 137 | ASCII | YAML source | - |
| `BigBird/dataset/hard.yaml` | 87 | 137 | 137 | ASCII | YAML source | - |
| `BigBird/main.py` | 6383 | 25426 | 25426 | ASCII | Python | - |
| `FiD/` | 0 | 0 | 0 | - | directory | - |
| `FiD/config.yaml` | 235 | 374 | 374 | ASCII | YAML source | - |
| `FiD/dataset/` | 0 | 0 | 0 | - | directory | - |
| `FiD/dataset/easy.yaml` | 87 | 137 | 137 | ASCII | YAML source | - |
| `FiD/dataset/hard.yaml` | 87 | 137 | 137 | ASCII | YAML source | - |
| `FiD/main.py` | 3247 | 11432 | 11432 | ASCII | Python | - |
| `FiD/model.py` | 3435 | 12997 | 12997 | ASCII | Python | - |
| `LICENSE` | 796 | 1518 | 1518 | ASCII | text | - |
| `Process.ipynb` | 119768 | 588870 | 588870 | UTF-8 | JSON object | 4 |
| `README.md` | 1295 | 3589 | 3589 | ASCII | Markdown | - |
| `dataset/` | 0 | 0 | 0 | - | directory | - |
| `dataset/annotated_dev.json` | 2934323 | 8889195 | 8889195 | ASCII | JSON array | 750 |
| `dataset/annotated_test.json` | 2939514 | 8849256 | 8849256 | ASCII | JSON array | 750 |
| `dataset/annotated_train.json` | 13461221 | 40821820 | 40821820 | ASCII | JSON array | 3561 |
| `dataset/dev.easy.json` | 7305246 | 64416837 | 64416837 | ASCII | JSONL | 3021 |
| `dataset/dev.hard.json` | 7381058 | 65821332 | 65821332 | ASCII | JSONL | 3087 |
| `dataset/human_annotated_test.json` | 1192883 | 3542514 | 3542514 | ASCII | JSON array | 257 |
| `dataset/human_annotated_train.json` | 1361150 | 4064336 | 4064336 | ASCII | JSON array | 320 |
| `dataset/human_test.easy.json` | 3760826 | 26871461 | 26871461 | ASCII | JSONL | 989 |
| `dataset/human_test.hard.json` | 3761776 | 26871056 | 26871056 | ASCII | JSONL | 989 |
| `dataset/human_train.easy.json.gzip` | 3130048 | 3187333 | 26705194 | ASCII | gzip JSONL | 1171 |
| `dataset/human_train.hard.json.gzip` | 3139671 | 3188862 | 26705589 | ASCII | gzip JSONL | 1171 |
| `dataset/test.easy.json` | 7163281 | 64757400 | 64757400 | ASCII | JSONL | 2997 |
| `dataset/test.hard.json` | 7284810 | 66541626 | 66541626 | ASCII | JSONL | 3078 |
| `dataset/train.easy.json.gzip` | 30252584 | 30885439 | 299185660 | ASCII | gzip JSONL | 14308 |
| `dataset/train.hard.json.gzip` | 30457507 | 31138202 | 306491224 | ASCII | gzip JSONL | 14681 |
| `instruction.png` | 464708 | 523567 | 523567 | - | PNG | - |
| `intro.png` | 1048086 | 1236322 | 1236322 | - | PNG | - |
| `paraphrase.png` | 1714582 | 1823527 | 1823527 | - | PNG | - |
| `relations.json` | 2570 | 15881 | 15881 | ASCII | JSON object | 102 |
| `utils.py` | 1016 | 2792 | 2792 | ASCII | Python | - |

</details>

### Re-run commands

Run these PowerShell blocks from the workspace root. The Python blocks open the archive read-only and stream the QA rows. The source review block uses the installed `jsonschema` to meta-validate the five workspace schemas and prints archive source without importing it.

```powershell
# Run from D:\Dev\TA-NLP.
git status --short --branch
git rev-parse --show-toplevel
git diff --check
git --version
rg --files --hidden
Get-FileHash -Algorithm SHA256 -LiteralPath 'D:/D;Download/Time-Sensitive-QA-main.zip'
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,OSArchitecture,BuildNumber,TotalVisibleMemorySize,FreePhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
Get-PSDrive -Name C,D | Select-Object Name,Free
Get-Command python,py,pip,uv,conda,nvidia-smi,nvcc,wsl,git -ErrorAction SilentlyContinue
Get-ChildItem Env:CUDA* -ErrorAction SilentlyContinue
py -0p
python -B -VV
uv --version
wsl --list --verbose
$packageProbe = @'
import importlib.metadata as metadata
import sys
packages = 'pip torch transformers tokenizers jsonschema pytest ruff mypy'.split()
versions = {p.metadata['Name'].lower(): p.version for p in metadata.distributions()}
print(sys.version, {name: versions.get(name) for name in packages})
'@
$packageProbe | py -3.11 -B -X utf8 -
$packageProbe | py -3.12 -B -X utf8 -
$packageProbe | py -3.14 -B -X utf8 -
```

<details>
<summary>Archive inventory and integrity</summary>

```powershell
@'
import ast, gzip, json, re, zipfile
from pathlib import Path
p = Path('D:/D;Download/Time-Sensitive-QA-main.zip')
qa = re.compile(r'(?:human_)?(?:train|dev|test)\.(?:easy|hard)\.json(?:\.gzip)?')
with zipfile.ZipFile(p) as z:
    print('ZIP', z.comment, len(z.infolist()), 'first CRC failure', z.testzip())
    print('member\tZIP compressed\tZIP member size\tdecoded bytes\tencoding\tformat\tcount')
    for i in z.infolist():
        n = i.filename.split('/',1)[-1] or '/'
        if i.is_dir():
            print(n, 0, 0, 0, '-', 'directory', '-', sep='\t')
            continue
        leaf = n.rsplit('/',1)[-1]
        with z.open(i) as s:
            head = s.peek(8)[:8]
            if head == b'\x89PNG\r\n\x1a\n':
                result = i.file_size, '-', 'PNG', '-'
            elif qa.fullmatch(leaf):
                nested = head[:2] == b'\x1f\x8b'
                def lines(reader):
                    count = size = 0
                    ascii_only = True
                    for raw in reader:
                        line = raw.decode('utf-8')
                        assert type(json.loads(line)) is dict
                        ascii_only &= line.isascii()
                        count += 1
                        size += len(raw)
                    return size, 'ASCII' if ascii_only else 'UTF-8', ('gzip ' if nested else '')+'JSONL', count
                if nested:
                    with gzip.GzipFile(fileobj=s) as reader:
                        result = lines(reader)
                else:
                    result = lines(s)
            else:
                raw = s.read()
                data = raw.decode('utf-8')
                fmt, count = 'text', '-'
                if n.endswith(('.json','.ipynb')):
                    obj = json.loads(data)
                    fmt = 'JSON array' if type(obj) is list else 'JSON object'
                    count = len(obj)
                elif n.endswith('.py'):
                    ast.parse(data, filename=n)
                    fmt = 'Python'
                elif n.endswith('.yaml'):
                    fmt = 'YAML source'
                elif n.endswith('.md'):
                    fmt = 'Markdown'
                result = len(raw), 'ASCII' if data.isascii() else 'UTF-8', fmt, count
            print(n, i.compress_size, i.file_size, *result, sep='\t')
'@ | py -3.12 -u -B -X utf8 -
```

</details>

<details>
<summary>QA composition, span validation and split intersections</summary>

```powershell
@'
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import gzip, json, re, unicodedata, zipfile

archive = 'D:/D;Download/Time-Sensitive-QA-main.zip'
digest = lambda s: sha256(s.encode()).hexdigest()
tokens = lambda s: tuple(re.findall(r'\w+', unicodedata.normalize('NFKC', s).casefold()))
norm = lambda s: ' '.join(tokens(s))
lengths = lambda a: [sorted(a)[((len(a)-1)*p)//100] for p in (0, 50, 95, 100)]
splits = ('train', 'dev', 'test', 'human_train', 'human_test')
qa_sets, ann_sets, relations, join_sets = {}, {}, {}, {}
joins = defaultdict(dict)
q_rows = defaultdict(lambda: defaultdict(list))

def classify(text, target, start, end, stats):
    stats['slots'] += 1
    if target == '' and start == end == 0:
        stats['empty_sentinel'] += 1
        return
    if not (type(start) is type(end) is int and 0 <= start <= end <= len(text)):
        stats['out_of_bounds'] += 1
        return
    s = text[start:end]
    if s == target:
        stats['exclusive_exact'] += 1
    elif text[start:end+1] == target:
        stats['inclusive_exact'] += 1
    elif ' '.join(s.split()) == ' '.join(target.split()):
        stats['whitespace'] += 1
    elif unicodedata.normalize('NFC', s) == unicodedata.normalize('NFC', target):
        stats['unicode'] += 1
    else:
        stats['other_mismatch'] += 1

with zipfile.ZipFile(archive) as z:
    root = z.infolist()[0].filename
    def read_ann(split):
        name = ('human_annotated_' + split[6:] if split.startswith('human_') else 'annotated_' + split)
        return json.loads(z.read(root + 'dataset/' + name + '.json'))

    for split in splits:
        rows = read_ann(split)
        c, spans, forms = Counter(), Counter(), Counter()
        sets = {k:set() for k in ('page','group','context','document_fact','temporal_fact','page_answer')}
        for r in rows:
            g, p, paras = r['index'], r['link'], r['paras']
            forms[','.join(sorted(r))] += 1
            assert g == f"{p}#{r['type']}" and isinstance(paras, list) and all(isinstance(x,str) for x in paras)
            page_text = ' '.join(paras)
            d = digest(page_text)
            sets['page'].add(p)
            sets['group'].add(g)
            sets['context'].add(d)
            starts = [0]
            for text in paras[:-1]:
                starts.append(starts[-1]+len(text)+1)
            for i,(when,answers) in enumerate(r['questions']):
                c['segments'] += 1
                assert isinstance(when,str) if split.startswith('human_') else (len(when)==2 and all(type(x) is str for x in when))
                assert answers
                targets = tuple(a['answer'] for a in answers)
                starts_ends = []
                joins[split][f'{g}#{i}'] = (d,targets,starts_ends)
                for a in answers:
                    assert set(a) == {'para','from','end','answer'} and isinstance(a['answer'],str)
                    j, b, e, target = a['para'], a['from'], a['end'], a['answer']
                    if not 0 <= j < len(paras):
                        spans['bad_para'] += 1
                        continue
                    classify(paras[j],target,b,e,spans)
                    starts_ends.append((starts[j]+b,starts[j]+e))
                    if target:
                        sets['document_fact'].add((g,d,j,b,e,target))
                        sets['page_answer'].add((g,norm(target)))
                        if not isinstance(when,str):
                            sets['temporal_fact'].add((g,tuple(when),norm(target)))
                c['empty_segments'] += targets == ('',)
                c['multi_distinct_segments'] += len(set(targets)-{''}) > 1
        ann_sets[split] = sets
        relations[split] = sorted({r['type'] for r in rows})
        print('ANNOTATION',split,len(rows),len(sets['page']),len(sets['group']),len(sets['context']),dict(forms),dict(c),dict(spans))

    del rows
    for name in z.namelist():
        m = re.fullmatch(r'(train|dev|test|human_train|human_test)\.(easy|hard)\.json(?:\.gzip)?',name.rsplit('/',1)[-1])
        if m is None:
            continue
        split, variant = m.groups()
        c, spans, shapes, answer_lengths = Counter(), Counter(), Counter(), Counter()
        sets = {k:set() for k in ('id','page','group','context','question','normalized_question')}
        qch, cch, cw, pn = [], [], [], []
        with z.open(name) as f:
            reader = gzip.GzipFile(fileobj=f) if f.peek(2)[:2] == b'\x1f\x8b' else f
            for line in reader:
                r = json.loads(line)
                identifier, q, ctx, t, paragraphs = (r[x] for x in ('idx','question','context','targets','paragraphs'))
                c['records'] += 1
                assert all(isinstance(x,str) for x in (identifier,q,ctx))
                assert isinstance(t,list) and isinstance(paragraphs,list)
                assert all(set(a)=={'title','text'} and all(isinstance(v,str) for v in a.values()) for a in paragraphs)
                shapes[','.join(sorted(r))] += 1
                d = digest(ctx)
                page, rel, index = identifier.rsplit('#',2)
                assert page.startswith('/wiki/') and rel.startswith('P') and index.isdigit()
                g = f'{page}#{rel}'
                tok = tokens(q)
                c['duplicate_id_rows'] += identifier in sets['id']
                c['duplicate_question_rows'] += q in sets['question']
                for k,value in zip(sets,(identifier,page,g,d,q,tok)):
                    sets[k].add(value)
                q_rows[split][tok].append((g,identifier))
                qch.append(len(q)); cch.append(len(ctx)); cw.append(len(ctx.split())); pn.append(len(paragraphs))
                answer_lengths[len(t)] += 1
                c['empty_marker'] += t == ['']
                c['empty_list'] += t == []
                c['null_target_elements'] += sum(a is None for a in t)
                assert all(type(x) is str for x in t)
                c['mixed_empty'] += '' in t and t != ['']
                c['multi_slots'] += len(t) > 1
                c['multi_distinct'] += len(set(t)-{''}) > 1
                c['repeated_target'] += len(t)!=len(set(t))
                if t != ['']:
                    c['targets_all_context_exact'] += all(a in ctx for a in t)
                    c['target_slots_missing_in_chunks'] += sum(not any(a in part['text'] for part in paragraphs) for a in t)
                c['chunk_text_join_equal'] += ' '.join(a['text'] for a in paragraphs)==ctx
                c['chunk_text_strip_join_equal'] += ' '.join(a['text'].strip() for a in paragraphs)==ctx
                c['chunk_text_strip_not_substring'] += sum(a['text'].strip() not in ctx for a in paragraphs)
                ann = joins[split].get(identifier)
                if ann is None:
                    c['no_annotation_id'] += 1
                    c['no_annotation_id_is_empty'] += t == ['']
                else:
                    c['ann_context_diff'] += d!=ann[0]
                    c['ann_targets_diff'] += tuple(t)!=ann[1]
                if 'from' in r or 'end' in r:
                    b,e=r['from'],r['end']
                    assert isinstance(b,list) and isinstance(e,list)
                    c['span_length_difference'] += not len(b)==len(e)==len(t)
                    c['ann_offsets_diff'] += ann is not None and list(zip(b,e)) != ann[2]
                    for a,start,end in zip(t,b,e):
                        classify(ctx,a,start,end,spans)
        qa_sets[split, variant] = sets
        print('QA',split,variant,'counts',dict(c),'unique',{k:len(v) for k,v in sets.items()},'shape',dict(shapes))
        print('DETAIL',dict(spans),'length bins',dict(sorted(answer_lengths.items())),'min/p50/p95/max',*[lengths(v) for v in (qch,cch,cw,pn)])

    for split in splits:
        a,b = (qa_sets[split,v] for v in ('easy','hard'))
        print('WITHIN',split,{k:len(a[k]&b[k]) for k in a}, 'hard_only_id',len(b['id']-a['id']))
        join_sets[split]={k:a[k]|b[k] for k in a}

for a,b in combinations(splits,2):
    x,y = join_sets[a],join_sets[b]
    u,v = ann_sets[a],ann_sets[b]
    ids = {k:len(x[k]&y[k]) for k in x}
    annotation = {k:len(u[k]&v[k]) for k in u if k != 'temporal_fact' or not any(s.startswith('human_') for s in (a,b))}
    print('CROSS',a,b,ids,annotation)
    if a in ('train','dev','test') and b in ('train','dev','test'):
        print('SHARED_GROUPS',sorted(x['group']&y['group']))
        print('SHARED_QUESTION_GROUPS', sorted({g for q in x['normalized_question']&y['normalized_question'] for g,_ in q_rows[a][q]+q_rows[b][q]}))

# Distinct nonidentical normalized questions >= 5 tokens with at most one
# token insertion, deletion or substitution. "#": position-preserving placeholder.
def one_edit(a,b):
    a = {x for x in a if len(x)>=5}
    b = {x for x in b if len(x)>=5}
    signatures=defaultdict(set)
    for t in b:
        for i in range(len(t)):
            signatures[t[:i]+('#',)+t[i+1:]].add(t)
    pairs=set()
    for t in a:
        for i in range(len(t)):
            pairs.update((t,u) for u in signatures.get(t[:i]+('#',)+t[i+1:],()) if t!=u)
            if t[:i]+t[i+1:] in b:
                pairs.add((t,t[:i]+t[i+1:]))
    for u in b:
        for i in range(len(u)):
            if u[:i]+u[i+1:] in a:
                pairs.add((u[:i]+u[i+1:],u))
    return pairs

for a,b in combinations(splits[:3],2):
    pairs=one_edit(q_rows[a],q_rows[b])
    same_group=set()
    same_pairs=0
    for q1,q2 in pairs:
        groups={g for g,_ in q_rows[a][q1]} & {g for g,_ in q_rows[b][q2]}
        same_pairs += bool(groups)
        same_group.update(groups)
    print('NEAR',a,b,len(pairs),same_pairs,sorted(same_group))

print('RELATIONS',*[len(relations[x]) for x in splits],len(set().union(*(set(relations[x]) for x in splits[:3]))))
'@ | py -3.12 -u -B -X utf8 -
```

</details>

<details>
<summary>Temporal endpoints, relation metadata, query generation and paraphrase joins</summary>

```powershell
@'
import gzip, itertools, json, re, unicodedata, zipfile
from collections import Counter, defaultdict
from functools import lru_cache

z = zipfile.ZipFile('D:/D;Download/Time-Sensitive-QA-main.zip')
root = z.infolist()[0].filename
rel = json.loads(z.read(root + 'relations.json'))

def ann(name):
    return json.loads(z.read(root + 'dataset/' + name + '.json'))

def qa(name):
    with z.open(root + 'dataset/' + name) as raw:
        if raw.peek(2).startswith(b'\x1f\x8b'):
            with gzip.GzipFile(fileobj=raw) as f:
                yield from map(json.loads, f)
        else:
            yield from map(json.loads, raw)

months = 'January February March April May June July August September October November December'.lower().split()
month_index = {v:i for i,m in enumerate(months,1) for v in (m,m[:3])}

def date(s):
    xs = s.lower().split()
    if len(xs) == 1 and xs[0].isdecimal() and 1 <= int(xs[0]) <= 9999:
        return int(xs[0]), 0
    if len(xs) == 2 and xs[0] in month_index and xs[1].isdecimal() and 1 <= int(xs[1]) <= 9999:
        return int(xs[1]), month_index[xs[0]]

def nbdate(s):
    y,m = date(s)
    return y, 0 if m == 1 else m

def render(dt):
    y,m = dt
    return f'{months[m-1][:3].title()} {y}' if m else str(y)

def norm(s):
    return re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',s).casefold()).strip()

def answer_cue(q, a):
    return any(norm(v) and (' '+norm(v)+' ') in (' '+norm(q)+' ') for v in a)

def rows(a):
    return [(d['index'],i,t,answers,d['paras']) for d in a for i,(t,answers) in enumerate(d['questions'])]

def id_parts(r):
    idx,i = r['idx'].rsplit('#',1)
    return idx,int(i)

@lru_cache(maxsize=2048)
def templates(idx):
    page,property_id = idx.rsplit('#',1)
    subject = page.removeprefix('/wiki/').replace('_',' ')
    choices = list(rel[property_id]['template'])
    if property_id == 'P463':
        choices += ['What organization or association or team did $1 join $2?']
    return [(i >= len(rel[property_id]['template']),
             re.compile(re.escape(t.replace('$1',subject)).replace(re.escape('$2'),'(.*?)').replace(re.escape('$4'),'(.*?)')))
            for i,t in enumerate(choices)]

represented = set()
print('RELATION_MODES',Counter(x['mode'] for x in rel.values()))
print('TEMPLATE_SHAPES',Counter((x['mode'],tuple(sorted(re.findall(r'\$\d+',t)))) for x in rel.values() for t in x['template']))
for split in ('train','dev','test'):
    data = ann('annotated_'+split)
    ids = {d['type'] for d in data}
    represented.update(ids)
    counts, granularity, modes, overlap = Counter(), Counter(), Counter(), Counter()
    groups = defaultdict(list)
    for d in data:
        groups[d['index']].append((' '.join(d['paras']),d['questions']))
        spans = []
        for (start,end), answers in d['questions']:
            counts['segments'] += 1
            values = {a['answer'] for a in answers if a['answer']}
            modes[rel[d['type']]['mode'], 'multi' if len(values)>1 else 'single' if values else 'empty'] += 1
            a,b = date(start), date(end)
            for t,dt in ((start,a),(end,b)):
                granularity['unknown' if dt is None else 'month' if dt[1] else 'year'] += 1
                counts['January'] += dt is not None and dt[1] == 1
                counts['short_year'] += dt is not None and dt[0] < 1000
                counts['empty'] += not t.strip()
                counts['open_literal'] += bool(re.search(r'(?i)ongoing|present|now|current',t))
                counts['approx_literal'] += bool(re.search(r'(?i)approx|circa|~|early|late|mid',t))
            if a is None or b is None:
                counts['invalid_segments'] += 1
                continue
            counts['lexically_reversed'] += a>b
            counts['equal_keys'] += a==b
            counts['certain_reversal'] += a[0]*12+(a[1] or 1)>b[0]*12+(b[1] or 12)
            if a<=b and values:
                spans.append((a,b,values))
        for (a,b,va),(c,e,vc) in itertools.combinations(spans,2):
            start,end = max(a,c),min(b,e)
            if start<=end:
                overlap['touch' if start==end else 'strict',va==vc] += 1
                if start<end:
                    print('OVERLAP_GROUP', split, d['index'])
    print('TEMPORAL',split,len(data),len(ids),counts,granularity,modes,overlap)
    for variant in ('easy','hard'):
        operators, linkage = Counter(),Counter()
        name = f'{split}.{variant}.json'+('.gzip' if split=='train' else '')
        for r in qa(name):
            idx,i = id_parts(r)
            alternate, m = next(((alt,m) for alt,rx in templates(idx) if (m:=rx.fullmatch(r['question']))),(False,None))
            spec = m.group(1) if m else ''
            op = spec.split(' ',1)[0]
            operators[op] += 1
            operators['P463_alternate_subset'] += alternate
            operators['in_early_late_decade_subset'] += bool(re.fullmatch(r'in (early|late) [0-9]+0s',spec))
            candidates = [q for c,q in groups[idx] if c==r['context']]
            targets = r['targets']
            matches = [q for q in candidates if i<len(q) and [a['answer'] for a in q[i][1]]==targets]
            if matches:
                linkage['annotated'] += 1
                compatible, exact_easy = False, False
                for q in matches:
                    a,b = map(nbdate,q[i][0])
                    short = (b[0]-a[0])*12+b[1]-a[1] <= 2
                    expected = {'in'} if short else {'from'} if variant=='easy' else {'in','between'}|({'before'} if i==0 else {'after'} if i==len(q)-1 else set())
                    compatible |= op in expected
                    exact_easy |= spec == (f'in {render(a)}' if short else f'from {render(a)} to {render(b)}')
                linkage['operator_mismatch'] += not compatible
                if variant == 'easy':
                    linkage['easy_date_text_mismatch'] += not exact_easy
            elif targets==[''] and any(len(q)<=i<3 for q in candidates):
                linkage['appended_empty'] += 1
            else:
                linkage['mismatch'] += 1
        print('OPERATORS', name,operators,linkage)
    del data,groups
print('UNREPRESENTED',sorted(rel.keys()-represented))

for split in ('train','test'):
    human = {(idx,i):(q,answers,paras) for idx,i,q,answers,paras in rows(ann('human_annotated_'+split))}
    official = {(idx,i):(t,answers,paras) for idx,i,t,answers,paras in rows(ann('annotated_'+split)) if (idx,i) in human}
    counts = Counter()
    recognized = set()
    for key,(question,answers,paras) in human.items():
        counts['same_raw_doc_and_answer_dicts'] += key in official and (answers,paras)==official[key][1:]
        counts['lexical_answer_cue'] += answer_cue(question,[x['answer'] for x in answers])
        counts['absolute_date_cue'] += bool(re.search(r'\b[0-9]{3,4}s?\b|\b[0-9]{1,2}(?:st|nd|rd|th)\s+century\b',question,re.I))
        if 'from ' not in question.lower() or ' to ' not in question.lower():
            continue
        m = re.search(r'(from|From) (\S+|\S+ \d+) to (\S+ \d+|\d+)\b',question)
        if not m or not all(map(date,m.group(2,3))):
            counts['notebook_extraction_invalid'] += 1
            continue
        recognized.add(key)
        if key not in official:
            continue
        raw,_,_ = official[key]
        e = m.group(2,3)
        counts['exact_endpoints'] += tuple(map(date,e))==tuple(map(date,raw))
        counts['equal_including_Jan_collapse'] += tuple(map(nbdate,e))==tuple(map(nbdate,raw))
    print('HUMAN_ANNOT',split,len(human),len(recognized),counts)
    for variant in ('easy','hard'):
        name = f'human_{split}.{variant}.json'+('.gzip' if split=='train' else '')
        c = Counter()
        for r in qa(name):
            key = id_parts(r)
            if key not in human:
                c['missing_human_id'] += 1
                continue
            q,answers,paras = human[key]
            c['same_context_and_targets'] += ' '.join(paras)==r['context'] and [a['answer'] for a in answers]==r['targets']
            c['recognized_and_rewritten'] += key in recognized and r['question']!=q
            c['unrecognized_and_rewritten'] += key not in recognized and r['question']!=q
            c['lexical_answer_cue'] += answer_cue(r['question'],r['targets'])
        print('HUMAN_QA',name,c)
z.close()
'@ | py -3.12 -u -B -X utf8 -
```

</details>

<details>
<summary>Human wording patterns and repeated split annotations</summary>

```powershell
@'
from collections import Counter
from hashlib import sha256
import gzip, json, re, zipfile

z = zipfile.ZipFile('D:/D;Download/Time-Sensitive-QA-main.zip')
folder = z.infolist()[0].filename + 'dataset/'
year = r'[0-9]{3,4}'
mo = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
day = r'(?:[0-9]{1,2}(?:st|nd|rd|th)?)'
dt = rf'(?:{day}[\s/-]+{mo}[\s,-]+{year}|{mo}\.?(?:\s+{day},?)?\s+{year}|{year}[-/][0-9]{{1,2}}[-/][0-9]{{1,2}}|{year})'
patterns = [
    ('from_to',rf'\bfrom\s+{dt}\s+(?:to|through|until)\s+{dt}\b'),
    ('between_and',rf'\bbetween\s+{dt}\s+and\s+{dt}\b'),
    ('before',rf'\b(?:before|prior to|earlier than|by|until|up to)\s+{dt}\b'),
    ('after',rf'\b(?:after|following|later than|since)\s+{dt}\b'),
    ('other_range',rf'\b{dt}\s*(?:[-–—]|to|through|until|and)\s*{dt}\b'),
    ('decade',rf"\b(?:(?:early|late|mid)[ -])?{year}['’]?s\b"),
    ('century',r'\b[0-9]{1,2}(?:st|nd|rd|th)[- ]century\b'),
    ('date_or_year',rf'\b{dt}\b'),
    ('short_year_context',r'\b(?:in [0-9]{1,2}(?=\s*\?)|from [0-9]{1,2} to [0-9]{1,2}\b)'),
]
patterns = [(name,re.compile(rx,re.I)) for name,rx in patterns]

def cue(q):
    return next((name for name,rx in patterns if rx.search(q)),'none')

for split in ('train','test'):
    original = json.loads(z.read(folder + f'human_annotated_{split}.json'))
    print('HUMAN CUES',split,'raw',Counter(cue(q) for r in original for q,_ in r['questions']))
    for variant in ('easy','hard'):
        name = folder + f'human_{split}.{variant}.json' + ('.gzip' if split=='train' else '')
        with z.open(name) as raw:
            if raw.peek(2).startswith(b'\x1f\x8b'):
                with gzip.GzipFile(fileobj=raw) as stream:
                    result = Counter(cue(json.loads(line)['question']) for line in stream)
            else:
                result = Counter(cue(json.loads(line)['question']) for line in raw)
            print('HUMAN CUES',split,variant,result)

watch = {'/wiki/William_Carvalho#P54','/wiki/Attaphol_Buspakom#P54'}
for split in ('train','dev','test'):
    for r in json.loads(z.read(folder + f'annotated_{split}.json')):
        if r['index'] in watch:
            print('COLLISION',split,r['index'],sha256(' '.join(r['paras']).encode()).hexdigest())
            for i,(when,answers) in enumerate(r['questions']):
                print(i,when,[x['answer'] for x in answers])
z.close()
'@ | py -3.12 -u -B -X utf8 -
```

</details>

<details>
<summary>Source review and workspace schema definitions</summary>

```powershell
@'
import json, pathlib, zipfile
from jsonschema import validators

for p in sorted(pathlib.Path('schemas').glob('*.json')):
    schema = json.loads(p.read_text(encoding='utf-8'))
    validator = validators.validator_for(schema)
    validator.check_schema(schema)
    print('SCHEMA',p.name,validator.__name__)

with zipfile.ZipFile('D:/D;Download/Time-Sensitive-QA-main.zip') as z:
    for n in z.namelist():
        if n.endswith(('README.md','LICENSE','.py','.yaml')):
            print('\n' + n)
            for i,line in enumerate(z.read(n).decode('utf-8').splitlines(), 1):
                print(f'{i}: {line}')
        if n.endswith('Process.ipynb'):
            nb = json.loads(z.read(n))
            for i in (1,3,5,8,18):
                print('CELL',i)
                print(''.join(nb['cells'][i]['source']))
'@ | py -3.12 -u -B -X utf8 -
```

</details>
