# Phase 09.2a — Baseline diagnostik Train dan Dev

Runner memproses seluruh 6.108 baris official Dev dan mengambil 64 baris dari kelompok Train development yang berbeda. Dev penuh dipakai untuk membandingkan dengan Phase 09.1. Angka ini mencakup semua partisi serta baris Dev overlap yang dicatat terpisah. Aturan QA menerima ID request, pertanyaan, ID dokumen, dan teks dokumen. Evaluator memuat gold sesudah inference. [Runner dan pemisahan label](../src/tcaqa/diagnostics.py#L38) · [Protokol grouping](PHASE_09_2A_GROUPED_DEV_DATA_CARD.md)

| Cohort | Baris | Dokumen/konteks unik | Query usable | Scope resolved | Klaim | ANSWER | ABSTAIN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dev lengkap, deskriptif | 6.108 | 748 | 5.752 | 2.878 | 6 | 2 | 6.106 |
| Train development, sampel | 64 | 64 | 62 | 29 | 0 | 0 | 64 |

Pada Dev, 2 dari 6.108 request dijawab (coverage **0,03274%**). Keduanya cocok secara normalized EM. Selective risk teramati 0/2, dengan denominator yang terlalu kecil untuk menilai reliabilitas. EM dan token F1 seluruh Dev sama-sama 762/6.108 (12,4754%). Pembilang meliputi 760 pasangan jawaban kosong, sesuai definisi metrik Phase 09. Train sample menghasilkan coverage 0/64 dan selective risk tidak terdefinisi. Semua enam perbandingan temporal Dev berasal dari P39 dan operator `range`, dengan 2 `MATCH`, 2 `NO_MATCH`, 1 `PARTIAL`, dan 1 `UNKNOWN`. Angka release dan funnel sesuai laporan Phase 09.1. [Metrik lokal](../data/processed/phase09-2a/metrics.json) · [Definisi kualitas](../src/tcaqa/benchmark_metrics.py#L29) · [Audit Phase 09.1](PHASE_09_FAILURE_ANALYSIS.md)

| Stratum Dev | Baris | Scope resolved | Klaim | Jawaban |
|---|---:|---:|---:|---:|
| Easy | 3.021 | 1.464 | 3 | 1 |
| Hard | 3.087 | 1.414 | 3 | 1 |
| P39 | 1.244 | 966 | 6 | 2 |
| P54 | 1.696 | 1.447 | 0 | 0 |
| P108 | 522 | 453 | 0 | 0 |
| P166 | 14 | 12 | 0 | 0 |
| Relasi lain | 2.632 | 0 | 0 | 0 |

Kedua jawaban ada di 1.155 baris Dev reporting (coverage 0,17316%, risiko 0/2). Dev diagnostic (3.525) dan Dev calibration (1.188) menghasilkan nol jawaban. Pembagian ini dibuat untuk pilot fase ini. Partisi calibration/reporting historis Phase 03 tetap digunakan dengan makna aslinya pada replay skor. [Ringkasan partisi](../data/processed/phase09-2a/group_summary.json) · [Metrik per subgroup](../data/processed/phase09-2a/metrics.json)

## Replay skor Dev yang tersedia

Adapter benchmark me-replay 128 skor MiniLM yang sudah tersimpan. Sebanyak 123/128 kandidat lolos threshold score-only, 62 pada subset calibration dan 61 pada reporting. Core tidak memanggil cached scorer pada 128/128 request karena tidak ada klaim scoped yang tersedia. Pada direct core dengan calibration aktif, operasi policy memanggil `assess` pada 68 request yang mencapai policy, semuanya tanpa margin tersedia dan tanpa eligibility untuk rilis. Core dan proyeksi benchmark `full` abstain pada semua 128 dan reason codes cocok. Threshold historis **−7,928755164146423** dipakai sesuai artefak Phase 07. [Skor historis](../data/processed/baseline-phase03/predictions.jsonl) · [Calibration Dev](../data/processed/answerability-phase07.json) · [Skor replay dan parity](../src/tcaqa/diagnostics.py#L247)

## Reproduksi lokal

Jalankan dari root repository dengan environment yang sudah ada. Gunakan direktori keluaran baru untuk setiap replay.

```powershell
$PhasePython = '.\.venv\Scripts\python.exe'
$PhaseInputs = @(
  '--data', 'data/processed/timeqa-v1',
  '--dev-scores', 'data/processed/baseline-phase03/predictions.jsonl',
  '--calibration', 'data/processed/answerability-phase07.json',
  '--template', 'docs/annotation/phase09_2a_annotation_template.json'
)
& $PhasePython -B -m tcaqa.diagnostics @PhaseInputs --output data/processed/phase09-2a
& $PhasePython -B -m tcaqa.diagnostics @PhaseInputs --output data/processed/phase09-2a-replay
& $PhasePython -B data/processed/phase09-2a-preflight/verify_source_parity.py
```

`metrics.json` menyimpan denominator, distribusi, semua reason codes dan subgroup. `trace.jsonl` memuat 6.172 trace rules dan `cached_dev_trace.jsonl` memuat pasangan trace core/benchmark untuk 128 baris historis. `selection.json` menyimpan ID dan hash input. Dua replay menghasilkan delapan payload identik byte-for-byte. Latency disimpan terpisah karena dipengaruhi beban mesin. [Bukti replay dan checksum](../data/processed/phase09-2a-preflight/verification.json)
