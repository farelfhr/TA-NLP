# Panduan anotasi pilot Dev TCA-QA v1.0

Gunakan [template kosong](phase09_2a_annotation_template.json) dan `annotation_pilot.jsonl` dari runner. Pilot memakai 32 ID dari kelompok Dev diagnostic yang lolos audit overlap. Selesaikan penilaian pada pasangan pertanyaan/dokumen kanonis sebelum melihat prediksi model, metadata gold, atau anotasi penilai lain.

## Field dan label

| Bagian | Field dan pilihan |
|---|---|
| Entity | `RESOLVED`, `ALIAS_RESOLVED`, `AMBIGUOUS`, `MISSING`, `UNKNOWN`. Isi span pertanyaan dan alias, local ID dan kandidat ambiguitas bila didukung dokumen. |
| Relation | Intent, relation, arah, peran argumen, serta `IN_CATALOG`, `OUT_OF_CATALOG`, `AMBIGUOUS`, `UNKNOWN`. Simpan ID TimeQA dari gold di catatan evaluator terpisah sesudah anotasi. |
| Query time | Cue dan interval, presisi, ambiguitas, operator `POINT`, `RANGE`, `BEFORE`, `AFTER`, `SINCE`, `UNTIL`, `DURING`, `OVERLAP`, `NONE`, `AMBIGUOUS`. Quantifier `AT_POINT`, `ANYTIME`, `THROUGHOUT`, `BEFORE_EVENT`, `AFTER_EVENT`, `DURING_INTERVAL`, `UNKNOWN`. |
| Evidence unit | `unit_id`, ID paragraf/segmen/kalimat bila tersedia, `span`, `explicit`, `support`. Pilihan `DIRECT_SUPPORT`, `PARTIAL_SUPPORT`, `CONTRADICTION`, `RELATED_NOT_SUPPORTING`, `NO_EVIDENCE`, `AMBIGUOUS`. |
| Assertion | `assertion_id`, `unit_ids`, `subject_span`, `predicate_span`, `object_span`, qualifier, dan status tautan argumen. Polarity `POSITIVE`, `NEGATIVE`, `UNKNOWN`. Modality `ASSERTED`, `POSSIBLE`, `HYPOTHETICAL`, `CONDITIONAL`, `UNKNOWN`. Attribution `AUTHOR_ASSERTION`, `QUOTED`, `REPORTED`, `HEARSAY`, `UNKNOWN`. Status akhir `SUPPORTED`, `REFUTED`, `UNRESOLVED`. |
| Temporal attachment | `temporal_span`, `assertion_id`, interval, granularity, event vs reporting time. Label `ATTACHED_TO_TARGET_ASSERTION`, `ATTACHED_TO_OTHER_EVENT`, `DOCUMENTATION_TIME`, `INCIDENTAL_DATE`, `AMBIGUOUS_ATTACHMENT`, `NO_TEMPORAL_EVIDENCE`. Batas waktu `EXPLICIT_OPEN`, `UNKNOWN_BOUND`, `CLOSED`, `NOT_APPLICABLE`. |
| Overall answerability | `FULLY_SUPPORTED`, `PARTIALLY_SUPPORTED`, `CONFLICTING_EVIDENCE`, `TEMPORALLY_UNRESOLVED`, `SCOPE_AMBIGUOUS`, `EVIDENCE_MISSING`, `UNSUPPORTED_RELATION`, `UNKNOWN`. |

Span menggunakan `{"start": n, "end": m}`, zero-based dan end-exclusive. Gunakan teks pertanyaan untuk cue dan entity dalam pertanyaan. Gunakan teks dokumen untuk span evidence, assertion, alias, dan temporal attachment. Pertahankan batas yang tidak diketahui dan tandai hubungan temporal yang ambigu. Perubahan nilai pada periode berbeda dapat mendukung beberapa fakta tanpa kontradiksi. Untuk `EVIDENCE_MISSING`, nilai bukti pada dokumen yang ditugaskan.

### Negative taxonomy

- Scope dan intent — `WRONG_ENTITY`, `ENTITY_ALIAS_UNRESOLVED`, `AMBIGUOUS_ENTITY`, `RELATION_OUT_OF_CATALOG`, `RELATION_DIRECTION_ERROR`, `QUESTION_PARAPHRASE`.
- Temporal — `FRONTED_TEMPORAL_CUE`, `MULTIPLE_TEMPORAL_CUES`, `UNRELATED_DATE`, `REPORTING_TIME_VS_EVENT_TIME`, `TEMPORAL_ATTACHMENT_UNCLEAR`, `APPROXIMATE_TIME`, `COARSE_GRANULARITY`, `OPEN_INTERVAL_UNRESOLVED`.
- Evidence dan assertion — `EVIDENCE_ACROSS_SENTENCES`, `PREDICATE_NOT_ADJACENT`, `NEGATED_ASSERTION`, `HEDGED_OR_CONDITIONAL_ASSERTION`, `ATTRIBUTED_OR_QUOTED_ASSERTION`, `MULTIPLE_VALUES`, `LEGITIMATE_TEMPORAL_SUCCESSION`, `POTENTIAL_CONTRADICTION`, `NO_RELEVANT_EVIDENCE`, `OFFSET_OR_SEGMENTATION_ERROR`, `OTHER`.

### Pilot dan adjudikasi

1. Buat salinan terpisah untuk dua anotator. Cocokkan dokumen dengan ID dan SHA-256 pada template, dan berikan akses ke pertanyaan serta dokumen tanpa trace atau labels.
2. Isi setiap bagian. Pakai `UNKNOWN` saat bukti tidak cukup, dan beberapa kategori negatif bila diperlukan. Periksa offset, dukungan antarargumen, dan keterikatan setiap cue pada event atau klaim.
3. Bekukan kedua hasil. Bandingkan agreement pada field kategoris dan span. Catat keputusan adjudikasi, annotator serta alasan pada rekaman terpisah. Jika hanya satu anotator, lakukan peninjauan kedua untuk kasus kritis dan laporkan keterbatasan pengukuran agreement.
4. Gabungkan hasil dengan prediksi dan gold hanya di evaluator offline menggunakan ID. Pertahankan empat sumber terpisah, yaitu prediksi runtime, gold TimeQA, anotasi manual/adjudikasi, dan diagnosis oracle bila nanti ada.

Contoh sintetis `Mira served as archivist in 2012.` mendukung role `archivist` di 2012. Pertanyaan dengan `In 2012` di depan tetap memiliki intent role yang sama. Pada `In 2012, Mira wrote about having been an archivist.`, tahun menerangkan peristiwa menulis. `Mira did not serve as curator in 2012.` memerlukan polarity negatif. Peran curator yang didukung pada 2000 dapat konsisten dengan archivist di 2012.

Template pilot saat ini seluruhnya berstatus `UNSTARTED`.
