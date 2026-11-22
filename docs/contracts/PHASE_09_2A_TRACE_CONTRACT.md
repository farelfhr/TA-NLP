# Kontrak stage trace TCA-QA v1.0

[JSON Schema](../../schemas/stage_trace.schema.json) mendefinisikan envelope terpisah dari kontrak jawaban QA. Panggil `answer_question(request, trace_sink=callback)` atau tambahkan `ask --trace-output PATH` untuk menyimpan satu rekaman. CLI membuat file baru secara eksklusif. Kegagalan menulis muncul sebagai peringatan CLI dan keputusan QA tetap dikembalikan.

## Envelope dan provenance

- `schema_version`, `trace_id`, `request_id`, `document`, `pipeline`, `stages`, `candidates`, dan `final` merupakan field utama. Dokumen dikenali dari ID dan SHA-256 teks UTF-8. Trace ID stabil untuk request, dokumen, mode dan threshold yang sama. ID konfigurasi mencakup mode dan threshold bila dipakai. Identitas ini bukan fingerprint bobot model atau histori percobaan.
- `candidates` menyimpan ID berbasis dokumen, tipe, origin, offset dan parent. Offset dihitung dari karakter Python pada teks sumber, zero-based dan end-exclusive. Kandidat yang dapat ditempatkan pada satu segmen memiliki `segment_id` dan `segment_span`. Rentang model dapat melintasi beberapa segmen.
- Jawaban akhir mencatat decision, temporal, evidence, consistency, dan seluruh reason code publik yang berbentuk kode. Error sebelum jawaban menghasilkan `final: null` dan alasan stage yang disanitasi. Sidecar memuat ID yang diberikan pemanggil. Pakai ID buram untuk dokumen sensitif.
- Trace berisi metadata dan offset. Pertanyaan, isi dokumen, teks kandidat, explanation bebas, data split, dan gold labels berada di luar trace. Reason eksternal yang berbentuk prosa diringkas menjadi `UNSAFE_REASON_CODE`. Penyimpanan dilakukan secara lokal atas permintaan pemanggil.
- Adapter `model_variants` menambahkan blok `benchmark` untuk skor precomputed, provenance span eksternal bila valid, decision penuh, reasons, dan margin gate. Referensi kandidat eksternal hanya muncul di core jika callback scorer benar-benar dipanggil.

## Disposition dan denominator

Setiap request memiliki satu ringkasan per stage dalam urutan tetap. `entered` menyatakan operasi yang diamati terjadi. `eligible` menyatakan data memenuhi prasyarat yang dinyatakan untuk stage itu. Pemeriksaan konsistensi dan kebijakan bisa dipanggil walaupun belum mempunyai kandidat eligible. `PASSED` menyatakan kontrak stage menghasilkan keluaran valid. `FAILED` berarti stage dijalankan tanpa keluaran yang memenuhi gate. `SKIPPED` berarti gate/config mencegah operasi, dan `NOT_APPLICABLE` berarti operasi tidak relevan pada konfigurasi tersebut. Semua status selain `PASSED` memuat alasan. Finalisasi `ANSWER` maupun `ABSTAIN` merupakan `PASSED` setelah keputusan lengkap.

| Stage | Unit input → output | Observasi |
|---|---|---|
| `request_validation` | request → request valid | Validasi `_object_fields`, bahasa, dokumen, dan konfigurasi pada core |
| `query_time_parse` | pertanyaan → cue tunggal | Offset cue terpilih serta rentang agregat cue ambigu. Jumlah cue rangkap persis tidak tersedia |
| `query_time_resolution` | hasil parser → window usable | Hasil `validity_windows` yang dipakai core |
| `question_scope` | query usable → scope | Joint subject–relation dari `_question_scope`. Hanya ID relation hasil runtime yang dikeluarkan |
| `document_segmentation` | dokumen → unit scanner | Iterasi `_sentences` aktual, termasuk unit yang tidak cocok. Jumlah paragraf eksplisit dicatat terpisah |
| `assertion_extraction` | unit scanner → klaim afirmatif | Hipotesis dan unresolved fragments milik `extract_literal_claims`. Fragmen punya hitungan terpisah |
| `candidate_scoring` | request ke scorer → top span | `SpanScorer.score` menerima question/document. Referensi klaim mencatat prasyarat, bukan input model |
| `candidate_generation` | sumber rule/model → kandidat | Urutan aktual yang dikirim ke verifier sebelum deduplikasi internal |
| `evidence_grounding` | klaim diperiksa → klaim supported | Evidence findings dan span jawaban yang ditautkan verifier |
| `temporal_attachment` | klaim grounded → linked time ternormalisasi | Cue dan status waktu dari `build_evidence_record`. Status ini mengukur implementasi yang ada |
| `temporal_matching` | perbandingan aktual → `MATCH` | Distribusi `MATCH`, `NO_MATCH`, `PARTIAL`, `UNKNOWN` per klaim |
| `consistency` | klaim grounded → pair findings dilaporkan | Hasil verifier dan provenance pair yang dilaporkan. `pairs_evaluated` bernilai null |
| `answerability` | jawaban verifier → jawaban sesudah policy | Eligibility, reasons kandidat, keputusan sebelum/sesudah policy, pemanggilan calibration, dan veto |
| `final_decision` | keputusan lengkap → jawaban rilis | Status dan alasan setelah unresolved assertion serta exact model span linkage |

`entity_resolution`, `relation_resolution`, dan `candidate_retrieval` berstatus inventaris `NOT_IMPLEMENTED` sebagai kemampuan independen. Scope saat ini bersifat joint. Scanner literal berjalan di dalam extractor. Predicate span, observasi total pair yang diperiksa, dan durasi per stage belum tersedia. Runner mengukur waktu per request dengan trace aktif dan menyimpan latency terpisah dari payload deterministik.

[Core pipeline](../../src/tcaqa/pipeline.py) · [Recorder](../../src/tcaqa/trace.py) · [Benchmark adapter](../../src/tcaqa/benchmark.py) · [Runner](../../src/tcaqa/diagnostics.py)
