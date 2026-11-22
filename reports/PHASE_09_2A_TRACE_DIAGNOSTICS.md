# Phase 09.2a — Diagnostik stage trace

Denominator berikut berasal dari 6.108 baris Dev lengkap. Setiap baris berkontribusi satu disposition per stage. Input/output adalah jumlah unit yang didefinisikan pada kontrak. [Kontrak trace](../docs/contracts/PHASE_09_2A_TRACE_CONTRACT.md) · [Metrik yang dihasilkan runner](../data/processed/phase09-2a/metrics.json)

| Stage | Entered | Eligible | Passed | Failed | Skipped | N/A | Unit masuk → keluar |
|---|---:|---:|---:|---:|---:|---:|---|
| Request validation | 6.108 | 6.108 | 6.108 | 0 | 0 | 0 | 6.108 → 6.108 |
| Query-time parse | 6.108 | 6.108 | 5.961 | 147 | 0 | 0 | 6.108 → 5.961 |
| Query-time resolution | 6.108 | 6.108 | 5.752 | 356 | 0 | 0 | 6.108 → 5.752 |
| Question scope | 5.752 | 5.752 | 2.878 | 2.874 | 356 | 0 | 5.752 → 2.878 |
| Document segmentation | 2.878 | 2.878 | 2.878 | 0 | 3.230 | 0 | 2.878 → 219.506 |
| Assertion extraction | 2.878 | 2.878 | 6 | 2.872 | 3.230 | 0 | 219.506 → 6 |
| Candidate scoring | 0 | 0 | 0 | 0 | 3.230 | 2.878 | 0 → 0 |
| Candidate generation | 2.878 | 2.878 | 6 | 2.872 | 3.230 | 0 | 6 → 6 |
| Evidence grounding | 6 | 6 | 6 | 0 | 6.102 | 0 | 6 → 6 |
| Temporal attachment | 6 | 6 | 6 | 0 | 6.102 | 0 | 6 → 6 |
| Temporal matching | 6 | 6 | 2 | 4 | 6.102 | 0 | 6 → 2 |
| Consistency | 2.878 | 6 | 3 | 2.875 | 3.230 | 0 | 6 → 0 finding |
| Answerability | 2.878 | 2 | 2 | 2.876 | 3.230 | 0 | 2 → 2 |
| Final decision | 6.108 | 6.108 | 6.108 | 0 | 0 | 0 | 6.108 → 2 jawaban |

- **Query time** — Dari 356 window yang unresolved, 147 pertanyaan mengandung beberapa cue, 198 mengandung approximate decade part, dan 11 mengandung ambiguous short year.
- **Scope dan assertion** — Resolver literal menolak 2.874/5.752 request dengan window usable. Extractor menghasilkan enam klaim dari 2.878 request yang lolos scope. Enam klaim itu berdiri pada enam request berbeda. Fragmen unresolved berjumlah nol di replay Dev ini. Seluruh klaim masuk grounding, temporal attachment, dan matching.
- **Setelah attachment** — Enam cue bukti ternormalisasi. Pada matching, dua klaim meliputi query, dua disjoint, satu partial, dan satu mempunyai bukti yang terlalu kasar. Verifier mengeluarkan tiga `CONSISTENT`, 2.875 `UNKNOWN`, dan tidak mengeluarkan pair finding. Sebanyak 3.230 tidak mencapai handler konsistensi.
- **Reason publik** — `QUERY_TIME_UNRESOLVED` 356, `QUESTION_SCOPE_UNRESOLVED` 2.874, `NO_SCOPED_ASSERTIONS` 2.872, `DISJOINT_INTERVALS` 2, `INCOMPLETE_TEMPORAL_COVERAGE` 1, `EVIDENCE_PRECISION_TOO_COARSE` 1, dan `VERIFIED_EVIDENCE` 2 muncul sebagai alasan primer. Trace akhir juga mempertahankan `NO_CANDIDATES` 2.872 dan `PARTIAL_QUERY_COVERAGE` 1 sebagai alasan tambahan.
- **Subgroup dan taxonomy** — File metrik memecah denominator dan seluruh reasons menurut variant, difficulty, relation evaluator, operator runtime, partisi, dan stage gagal pertama. Stage gagal pertama memisahkan 147 query parse, 209 query resolution, 2.874 scope, 2.872 assertion, dan 4 temporal matching. Taxonomy semantik anotator masih kosong. [Metrik per subgroup](../data/processed/phase09-2a/metrics.json) · [Panduan anotasi](../docs/annotation/PHASE_09_2A_DEV_ANNOTATION_GUIDE.md)

## Batas observasi

Entity resolution, relation resolution, dan candidate retrieval independen berstatus inventaris `NOT_IMPLEMENTED`. Joint scope serta scanner literal tercatat pada stage aktual. Exact predicate span dan jumlah pair yang dievaluasi internal tidak tersedia. Dari 329? partisi runtime tidak dapat digunakan untuk menilai kualitas attachment secara manual. [Scope](../src/tcaqa/pipeline.py#L125) · [Segmentation dan extractor](../src/tcaqa/verification/evidence.py#L238) · [Consistency verifier](../src/tcaqa/verification/consistency.py#L100)

Latency satu replay rules dengan trace aktif mencapai Dev p50 0,8183 ms dan p95 2,4065 ms. Train sample mencapai p50 1,2725 ms dan p95 4,4108 ms. Jam monotonic mengukur panggilan core dan callback memori sebelum evaluator, serialization, dan penulisan file. Ini pengukuran CPU lokal, tanpa penerapan model. [Latency primer](../data/processed/phase09-2a/latency.json) · [Timing runner](../src/tcaqa/diagnostics.py#L49)
