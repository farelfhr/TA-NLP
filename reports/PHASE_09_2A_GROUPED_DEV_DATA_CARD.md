# Phase 09.2a — Data card Dev berkelompok

Sumbernya adalah export TimeQA kanonis `timeqa-v1`, dengan 45.492 baris pada sepuluh file dari official Train, Dev, Test, Human Train, dan Human Test. Manifest menyimpan ID, split/variant, hash konteks, component, dan hubungan overlap. Hash file input dicatat dalam selection manifest. Program mendekode field identity yang diizinkan dari file holdout dan menggunakan file tersebut untuk checksum. Inference dibatasi ke Train/Dev. [Identity projection](../src/tcaqa/diagnostic_groups.py#L35) · [Source selection](../src/tcaqa/diagnostics.py#L387) · [Selection dan hash input](../data/processed/phase09-2a/selection.json)

## Kebijakan kelompok

Connected components menggabungkan baris yang berbagi page/document ID, exact SHA-256 konteks, group ID page–relation, atau raw QA ID. Raw QA ID menjadi pair identity lintas variant saat tersedia. File dan variant asal dipertahankan. Komponen yang menyentuh holdout dikeluarkan dari partisi Train/Dev yang dapat dipakai. Komponen Dev yang juga menyentuh Train dikeluarkan dari partisi Dev. Dev yang tersisa dirangking deterministik dengan salt `phase09.2a-17` dan dibagi 60/20/20 berdasarkan kelompok. [Grouping](../src/tcaqa/diagnostic_groups.py#L74) · [Manifest penuh](../data/processed/phase09-2a/group_manifest.jsonl)

| Partisi | Baris | Kelompok |
|---|---:|---:|
| Train development | 31.072 | 3.467 |
| Dev diagnostic | 3.525 | 429 |
| Dev reporting | 1.155 | 143 |
| Dev calibration | 1.188 | 143 |
| Dev dikeluarkan karena overlap Train | 186 | 25 |
| Train/Dev dikeluarkan karena overlap holdout | 313 | 40 |
| Test/Human Test, identity only | 8.053 | 749 |

Terdapat 54 baris Dev di delapan kelompok yang berbagi page dan exact context dengan holdout. Ada 10 baris Dev dengan group ID dan pair ID yang juga muncul pada holdout. Dari Train, 239 baris official dan 20 baris Human Train berbagi page dan exact context dengan holdout. Sepuluh baris official Train juga berbagi group/pair ID dengan holdout. Kelompok lintas family bisa muncul pada lebih dari satu hitungan baris sumber. `overlap_exclusions.jsonl` mencatat 499 baris exclusion dengan alasan partisi, nilai identifier, dan family untuk direct hits. [Ringkasan overlap](../data/processed/phase09-2a/group_summary.json) · [Daftar exclusion](../data/processed/phase09-2a/overlap_exclusions.jsonl)

## Seleksi dan keterbatasan

- Replay Dev penuh memuat semua 6.108 baris untuk baseline deskriptif. Ketiga partisi bersih Dev mencakup 5.868 baris di 715 kelompok disjoint menurut identifier yang diaudit. `dev_calibration` merupakan alokasi grup. Threshold tetap berasal dari replay Phase 07. Partisi 09.2a dan partisi historis Phase 03 memiliki tujuan berbeda.
- Sampel Train memuat satu baris per kelompok dari 64 kelompok bersih. Komposisinya 34 Easy, 26 Hard, tiga Human Easy, dan satu Human Hard.
- Pilot anotasi berisi satu baris per kelompok di 32 kelompok Dev diagnostic, terdiri dari 21 Easy dan 11 Hard. Pemilihan menggunakan hash stabil atas ID, tanpa stratifikasi relasi atau prediksi. Sampel cocok untuk pilot. Estimasi prevalensi memerlukan desain sampling terpisah.
- Deduplikasi didasarkan pada identitas dan hash exact. Parafrasa, dokumen serupa dengan ID berbeda, serta sumber yang tidak masuk export belum diperiksa. Setiap anotasi pilot masih `UNSTARTED`. [Manifest seleksi](../data/processed/phase09-2a/selection.json) · [Template pilot](../data/processed/phase09-2a/annotation_pilot.jsonl) · [Panduan anotasi](../docs/annotation/PHASE_09_2A_DEV_ANNOTATION_GUIDE.md)
