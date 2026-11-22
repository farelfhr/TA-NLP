# TCA-QA Phase 09.1 — Failure Analysis and Remediation Report

## 1. Ringkasan eksekutif

**CONFIRMED, cakupan nol terjadi sebelum verifier menerima fakta.** Dari 8.053 baris Test/Human Test, 412 berhenti pada validasi waktu, 4.749 berhenti pada resolusi scope, dan 2.892 mencapai extractor. Extractor menghasilkan nol klaim afirmatif yang masuk ke tahap pencocokan waktu. Sebanyak 16 baris pada kelompok terakhir menyimpan fragmen yang belum terselesaikan. Seluruh 128 baris neural juga berhenti pada waktu, scope, atau ketiadaan klaim. Scorer benchmark telah dijalankan di luar pipeline, tetapi hasilnya hanya dapat masuk setelah ada klaim dari aturan literal. [Prediksi beku](../data/processed/benchmark-phase09/predictions.jsonl) · [Gate runtime](../src/tcaqa/pipeline.py#L273-L341)

**CONFIRMED, kemampuan yang terlihat sukses mengukur tahap berbeda.** F1 sebesar 99,10% mengukur operator, teks, dan offset *cue* waktu untuk slot template pertanyaan resmi. Lima belas fixture menguji verifier dan decision policy dengan subjek, relasi, dan klaim yang telah disiapkan. Keduanya memberi bukti tentang modul yang perlu dipertahankan. Keduanya belum mengukur apakah artikel bisa diubah menjadi fakta temporal dari pertanyaan alami. [Skor benchmark](PHASE_09_EVALUATION.md#temporal-cues-relation-subgroups-and-failure-analysis) · [Pembuat fixture](../src/tcaqa/benchmark_fixtures.py#L76-L123)

| Prioritas | Temuan | Tindakan yang diusulkan |
|---|---|---|
| 1 | Scope mengandalkan `fullmatch` dan empat relasi, dengan slot waktu wajib di akhir. | Ukur resolver independen dari parser waktu. Tambahkan alias, intent, arah relasi, dan status ambiguity dari Train/Dev. |
| 2 | Extractor dan verifier mengandalkan grammar literal yang sama. MiniLM tidak dapat menyediakan klaim pada jalur yang kosong. | Pisahkan retrieval, candidate generation, assertion extraction, dan grounding. Gunakan struktur fakta dengan provenance per argumen dan waktu. |
| 3 | Reason primer dan ablation menutup observasi terhadap gerbang hilir. | Simpan jejak tahap dan identitas kandidat. Uji gerbang dengan input yang sama, baik end-to-end maupun pada subset dengan fakta yang dapat dinilai. |

**Keputusan audit.** Pertahankan parser temporal, interval engine, proteksi offset, dan kebijakan abstention ketat sebagai baseline. Mulai fase berikutnya dari observability dan perluasan scope/assertion extraction pada Train dan Dev. Calibration, kebijakan parsial, dan interface percakapan memiliki gate masing-masing. Phase 09.1 selesai pada dokumen ini.

**Label kepastian.** `CONFIRMED` berarti didukung langsung oleh kode, artefak, atau probe yang direproduksi. `INFERRED` berarti kesimpulan yang mengikuti bukti dengan asumsi terbatas. `HYPOTHESIS` memerlukan pengujian lebih lanjut. `UNKNOWN` menandai informasi yang belum dapat diketahui.

## 2. Konteks proyek dan desain yang disepakati

Brief pemilik menetapkan target English, TimeQA, hybrid neuro-symbolic, dan **satu dokumen aktif per percakapan**. Kedua mode mengambil konteks dari TimeQA atau dokumen unggahan dan memakai engine yang sama. Riwayat membantu menyelesaikan referensi, termasuk subjek dan waktu dari pertanyaan lanjutan. Setiap jawaban tetap membutuhkan bukti dari dokumen aktif. Pergantian dokumen mengisolasi konteks, riwayat yang dipakai untuk resolusi, dan cache. Streamlit diusulkan sebagai interface, dengan satu master Jupyter Notebook untuk eksperimen dan analisis.

**CONFIRMED.** PRD dan decision log yang tersimpan menerima single-document, English-first, hybrid, grounded abstention, dan jalur CLI. D-007 membiarkan pilihan UI terbuka. D-016 mencatat interface offline yang menerima satu pertanyaan. Multi-turn, mode selector, dan Streamlit adalah target brief terbaru. Status implementasinya diuji terpisah di bawah. Fase 10 historis adalah handoff riset dengan product acceptance terbuka. Integrasi percakapan dalam roadmap audit adalah milestone lanjutan dan memerlukan persetujuan sendiri. [PRD bagian 4–9](../PRD.md#4-agreed-scope) · [D-007 dan D-016–D-018](../DECISIONS.md) · [Status](../STATUS.md)

## 3. Inventaris repositori dan implementasi

**CONFIRMED, Git.** Branch `main` belum memiliki commit. `git log -8 --oneline` mengembalikan pesan bahwa branch belum mempunyai commit. `git status --short --branch` menampilkan pohon proyek sebagai untracked. Diff biasa dan staged diff kosong dalam keadaan ini. Riwayat perubahan per fase tersedia dari `BUILD_LOG.md`, `DECISIONS.md`, dan fingerprint frozen yang diperiksa pada 28 file Python. Git belum menyediakan atribusi commit atau perbandingan historis baris. [Build log](../BUILD_LOG.md) · [Konfigurasi beku](PHASE_09_FROZEN.json)

Dokumen yang diperiksa mencakup `AGENTS.md`, `TCA_QA_KNOWLEDGE.md`, `PRD.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_ROADMAP.md`, `DATA_CONTRACTS.md`, `DEFINITION_OF_DONE.md`, `DECISIONS.md`, `STATUS.md`, `NEXT_ACTION.md`, `EVALUATION_PLAN.md`, dan brief Phases 00–10 dengan fokus pada Phase 07–09. Audit Phase 00, laporan handoff, manifest normalisasi, skor Phase 03, Phase 07, fingerprint Phase 09, prediksi, dan hasil synthetic tersedia. Tidak ditemukan brief terpisah Phase 09.1–09.5 di `phases/`. Brief pemilik menjadi acuan untuk audit ini. [Peta repo](../README.md#document-map) · [Handoff](../docs/HANDOFF.md)

| Fitur | Status aktual | Bukti utama |
|---|---|---|
| Python modular dan CLI | Ada. `tcaqa ask`, `normalize-timeqa`, `baseline-answer`, `verify-evidence`, `decide-answerability`, modul `tcaqa.benchmark` | [pyproject.toml](../pyproject.toml) · [cli.py:113–187, 327–381](../src/tcaqa/cli.py#L113-L187) |
| Dataset TimeQA dan validasi | Ada. ZIP → JSONL per split/varian, manifest dan error log | [data/timeqa.py:232–332](../src/tcaqa/data/timeqa.py#L232-L332) |
| Satu dokumen dan jawaban bersitasi | Ada untuk satu request. `request_id`, `document_id`, dan offset Unicode. Coverage benchmark nol. | [pipeline.py:221–341](../src/tcaqa/pipeline.py#L221-L341) |
| Model neural | Ada sebagai satu top span opsional dari MiniLM. Scope dan assertion tetap rule-based. | [baseline/model.py:51–174](../src/tcaqa/baseline/model.py#L51-L174) · [pipeline.py:291–305](../src/tcaqa/pipeline.py#L291-L305) |
| Dataset-Based QA interaktif | Sebagian. Konteks kanonik dapat diadaptasi ke API. Belum ada pemilih dokumen atau percakapan. | [benchmark.py:142–147](../src/tcaqa/benchmark.py#L142-L147) |
| Custom Document QA | Sebagian. CLI membaca path teks UTF-8. Runtime upload serta PDF/DOCX ingestion belum tersedia. | [cli.py:137–185](../src/tcaqa/cli.py#L137-L185) |
| Multi-turn, coreference dan document switching | Belum. Request tidak mempunyai session atau daftar turn. `metadata` tidak digunakan sebagai konteks inferensi. | [Schema request](../schemas/question_request.schema.json) · [pipeline.py:228–245](../src/tcaqa/pipeline.py#L228-L245) |
| Notebook master dan Streamlit | Belum. Tidak ada `.ipynb` lokal, entry point Streamlit, atau dependensi Streamlit. `Process.ipynb` dalam ZIP merupakan kode upstream. | [pyproject.toml](../pyproject.toml) · [Inventaris ZIP](dataset_audit/PHASE_00_AUDIT.md#validation-and-reproduction) |
| Evaluasi, calibration, dan ablation | Ada. Frozen Test, sample neural, serta 15 kontrol sintetik terpisah. Sejumlah pengukuran per tahap belum disimpan. | [Phase 09](PHASE_09_EVALUATION.md) · [Phase 07](../data/processed/answerability-phase07.json) |

## 4. Arsitektur dan alur eksekusi aktual

Offline normalization dan runtime QA merupakan dua jalur. `data/loaders.py` membaca JSONL, gzip JSONL, dan array anotasi. `normalize_qa` memvalidasi question serta context, membentuk identitas, dan menyimpan label serta provenance. Benchmark `_request` mengekspor hanya question, document ID, dan exact text. Relasi gold, label, serta span anotasi dibaca oleh bagian evaluasi untuk strata dan metrik. CLI `_run_ask` membaca satu file teks dan mengakses engine yang sama. [loaders.py:27–84](../src/tcaqa/data/loaders.py#L27-L84) · [normalize.py:243–354](../src/tcaqa/data/normalize.py#L243-L354) · [benchmark.py:142–147, 308–326](../src/tcaqa/benchmark.py#L142-L147)

```mermaid
flowchart TD
    A["TimeQA ZIP dan anotasi"] --> B["Normalizer dan schema validation"]
    B --> C["Contoh kanonik per split dan variant"]
    C --> D["_request: question, ID, text"]
    E["CLI: satu file UTF-8 + question"] --> F["answer_question"]
    D --> F
    F --> G["parse_question_time dan validity_windows"]
    G --> H["_question_scope: subject dan relation"]
    G --> X["Abstain dini bila query tidak valid"]
    H --> I["extract_literal_claims"]
    H --> Y["Abstain dini bila scope tidak cocok"]
    I --> J["Klaim kosong: verifier dan policy tanpa kandidat"]
    I --> K["Klaim ada: nilai aturan atau satu span MiniLM"]
    K --> L["build_evidence_record: offset, scope, value, time"]
    L --> M["match_intervals dan _consistency"]
    M --> N["Decision dan optional confidence veto"]
    N --> O["Override unresolved assertion atau exact model-span link"]
    J --> O
    O --> P["Jawaban bersitasi atau abstention"]
    C --> Q["Phase 09: MiniLM dihitung untuk sample di luar engine"]
    Q --> K
    Q --> R["Baseline standard dan temporal pada satu segmen"]
```

**CONFIRMED.** `answer_question` memvalidasi request/document. Ia mengekstrak waktu dan menguji apakah jendela bisa diproyeksikan sebelum memanggil resolver. `extract_literal_claims` mengembalikan klaim dan fragmen unresolved. Jika model tidak masuk, candidate berasal dari `claim.object`. Jika scorer aktif dan ada klaim, top span menjadi satu-satunya nilai kandidat untuk tahap jawaban. Semua klaim hasil aturan tetap masuk ke verifier, sehingga versi neural masih bisa melihat klaim yang bertentangan dengan kandidat model. [pipeline.py:221–323](../src/tcaqa/pipeline.py#L221-L323)

`verify_candidates` membangun evidence record, memeriksa scope dan memanggil `match_intervals` hanya pada klaim `SUPPORTED` yang sesuai. `_consistency` melihat semua assessment temporal yang relevan. Verifier mengeluarkan jawaban awal hanya bila tersedia `MATCH` dan `CONSISTENT`. `decide_answerability` menambahkan diagnosis atau veto confidence. Orkestrator lalu dapat mengubah keputusan berdasarkan fragmen unresolved atau exact occurrence dari model. Dua exit dini menghasilkan diagnostic defaults `UNKNOWN`. Coverage nol pada benchmark karena ketiadaan input untuk verifikasi tidak dapat dibaca sebagai bukti ketidakakuratan logika interval. [consistency.py:182–293](../src/tcaqa/verification/consistency.py#L182-L293) · [policy.py:190–234](../src/tcaqa/answerability/policy.py#L190-L234) · [pipeline.py:324–341](../src/tcaqa/pipeline.py#L324-L341)

## 5. Verifikasi evaluasi Phase 09

**CONFIRMED secara independen dari artefak.** Audit mengurai `predictions.jsonl`, memeriksa ID, menghitung ulang normalized EM, token F1, set EM, confusion matrix, coverage, selective risk, dan reason primer dengan Python standar untuk 11 konfigurasi rules/neural. SHA-256 konfigurasi beku adalah `0ef6f5d3a172980faf083f831b0ae89287fd4e1c787a01e49831d9c1c900f9e0`. Hash prediksi adalah `0e2f823ae95bea38f86848f3afa46fdb6bf012ac6e7aab7dc0367eda5655b3e3`. Kedua hash sama dengan metadata. Semua 28 hash sumber cocok. Tiga keluaran Phase 09 sama dengan Phase 10 replay. Audit ini tidak memanggil benchmark run dan tidak memuat bobot untuk menghitung metrik. [Konfigurasi](PHASE_09_FROZEN.json) · [Metrik](../data/processed/benchmark-phase09/metrics.json) · [Prediksi](../data/processed/benchmark-phase09/predictions.jsonl)

| Metode | N | Jawaban | Coverage | EM | Token F1 | Selective risk |
|---|---:|---:|---:|---:|---:|---:|
| Full rules | 8.053 | 0 | 0% | 14,49% | 14,49% | Tidak terdefinisi |
| Standard QA | 128 | 125 | 97,66% | 23,44% | 27,05% | 97/125 = 77,60% |
| Temporal QA | 128 | 4 | 3,13% | 15,63% | 15,63% | 1/4 = 25,00% |
| Full neural | 128 | 0 | 0% | 14,06% | 14,06% | Tidak terdefinisi |

Rules memakai 2.997 Easy, 3.078 Hard, dan masing-masing 989 Human Easy/Hard. Track neural memproses 32 baris per file. Rules punya 1.167 gold-empty dan 6.886 gold-nonempty. Neural punya 18 gold-empty dan 110 gold-nonempty. Pada full, seluruh EM berasal dari jawaban kosong yang cocok dengan gold-empty. Jadikan coverage, precision pada output yang dijawab, dan hitungan false abstention sebagai pembacaan utama bersama EM. [Agregat per varian](../data/processed/benchmark-phase09/metrics.json) · [Definisi metrik](../src/tcaqa/benchmark_metrics.py#L27-L35)

| Alasan primer rules | Jumlah | Persentase semua baris | Kaskade |
|---|---:|---:|---|
| `QUERY_TIME_UNRESOLVED` | 412 | 5,12% | Exit sebelum scope |
| `QUESTION_SCOPE_UNRESOLVED` | 4.749 | 58,97% | Exit sebelum extractor |
| `NO_SCOPED_ASSERTIONS` | 2.876 | 35,71% | Extractor kembali tanpa klaim atau fragmen unresolved |
| `UNRESOLVED_SCOPED_ASSERTION` | 16 | 0,20% | Fragmen disimpan dan keputusan diblokir |
| Total | 8.053 | 100% | 8.053 abstention |

**CONFIRMED dari tingkat agregat.** Counter cue resmi mencatat 5.967 prediksi, seluruhnya match, dari 6.075 referensi. Aritmetika memberi precision 100%, recall 98,22%, dan F1 99,10%. Per operator, match/referensi adalah point 1.607/1.632, range 3.854/3.928, before 247/252, after 259/263. Log per baris tidak menyimpan prediksi cue, reference span, atau gold answer offsets secara lengkap. Hitungan 5.967 dan statistik exact evidence span tidak dapat direkonstruksi sepenuhnya dari JSONL prediksi saja. Audit menghitung ulang rumus cue dari counter yang tersedia, lalu mengulang referensi cue pada **Dev** dengan `_evaluate`. Dev memberi 5.961/6.108, precision 100%, recall 97,59%, F1 98,78%. [Telemetry benchmark](../src/tcaqa/benchmark.py#L378-L469) · [Evaluator cue Dev](../src/tcaqa/temporal/evaluation.py#L34-L60)

**CONFIRMED, kontrol sintetik.** Dari `synthetic.json`, 15/15 baris cocok pada expected answer, temporal status, dan consistency status. Keempat boundary labels cocok. Satu reviewed conflict ditemukan, dengan nol false conflicts di 14 kasus lain. Tes lokal ulang berjalan dengan `python -B -m pytest -p no:cacheprovider -q` dan lulus 215/215. [Synthetic JSON](../data/processed/benchmark-phase09/synthetic.json) · [Fixtures](../src/tcaqa/benchmark_fixtures.py)

### Reproduksi metrik inti tanpa menjalankan model

Jalankan dari akar repo di PowerShell. Skrip hanya membaca dua artefak. Ia menghitung reason, coverage, EM, dan selective risk untuk semua konfigurasi. Audit juga menghitung token F1 dengan irisan multiset token norma, mengecek set jawaban dan confusion matrix, serta mencocokkannya dengan ringkasan historis.

```powershell
@'
from collections import Counter
from pathlib import Path
import json
import re
import string

p = Path("data/processed/benchmark-phase09")
rows = [json.loads(line) for line in (p / "predictions.jsonl").read_bytes().splitlines()]
m = json.loads((p / "metrics.json").read_bytes())
def tokens(s):
    return tuple(re.sub(r"\b(a|an|the)\b", "", s.lower().translate(
        str.maketrans("", "", string.punctuation))).split())
def correct(a, g):
    if not a or not g:
        return not (a or g)
    return bool(set(map(tokens, a)) & set(map(tokens, g)))
for track in ("rules", "neural"):
    cohort = [r for r in rows if track in r]
    for name, expected in m[track]["overall"].items():
        data = [(r[track][name], r["gold"]) for r in cohort]
        answered = sum(bool(p["answers"]) for p, _ in data)
        good = sum(correct(p["answers"], g) for p, g in data)
        wrong = sum(bool(p["answers"]) and not correct(p["answers"], g) for p,g in data)
        risk = wrong / answered if answered else None
        assert (len(data), answered, good/len(data), risk) == (
            expected["count"], expected["answered"], expected["em"], expected["selective_risk"])
        reasons = Counter(p["reasons"][0] for p,_ in data if not p["answers"] and p["reasons"])
        assert reasons == Counter(expected["primary_abstention_reasons"])
        print(track, name, len(data), answered, risk, dict(reasons))
'@ | & .\.venv\Scripts\python.exe -B -X utf8 -
```

## 6. Standard QA, Temporal QA, dan Full TCA-QA

**Standard QA.** `MiniLM.score` menawarkan satu span dengan start/end logits. Aturan `margin > threshold` melepaskan 125/128. Dari 125 jawaban, hanya 28 memperoleh normalized EM. Enam belas jawaban keluar ketika gold kosong dan 81 jawaban lain gagal EM pada gold nonempty. Ini menjelaskan mengapa answerability F1 92,77% berdampingan dengan selective risk 77,60%. Prediksi nonempty pada pertanyaan gold-nonempty mengukur keputusan menjawab walau nilainya salah. [Prediksi](../data/processed/benchmark-phase09/predictions.jsonl) · [model_variants](../src/tcaqa/benchmark.py#L221-L263)

**Temporal QA.** `_temporal_candidate` mencari satu segmen yang memuat seluruh offset top span. Ia menjalankan parser yang sama pada question dan segmen, lalu membutuhkan `MATCH`. Segmen tanpa cue, dengan beberapa cue, atau yang mengandung tanggal milik entitas/kejadian lain menimbulkan dua risiko yang berbeda. Salah satunya menolak bukti valid dan yang lain menerima tanggal yang tidak mengkualifikasi fakta. Pada Test, 124 tersimpan sebagai `NO_SENTENCE_TIME_MATCH`. Hanya empat masuk ke numerator coverage, dengan tiga exact text benar dan nol exact gold offset match. Risiko 1/4 memiliki interval Wilson 95% ilustratif 4,56–69,94%. Angka ini belum memperhitungkan dependensi antarvarian. Tiga nama metode dan denominator yang sama membantu perbandingan, tetapi hasil empat jawaban belum mengidentifikasi manfaat statistik dari filter. [benchmark.py:203–210](../src/tcaqa/benchmark.py#L203-L210) · [Phase 09](PHASE_09_EVALUATION.md#matched-neural-comparison)

**Probe Dev terpisah.** Pada 128 skor Phase 03 yang sudah disimpan, seluruh top span exact-source. Sebanyak 125 muat dalam satu segmen dan tiga melewati boundary segmen. Di antara 125, 81 segmen tidak mempunyai comparison window dan 12 question juga tidak bisa diproyeksikan, dengan kategori tersebut dapat overlap. Status pembanding berjumlah 92 `UNKNOWN`, 16 `NO_MATCH`, 12 `PARTIAL` dan lima `MATCH`. `EVIDENCE_UNRESOLVED` menjelaskan 73 segmen, diikuti `QUERY_UNRESOLVED` tujuh, `APPROXIMATE_QUERY` lima, dan `EVIDENCE_PRECISION_TOO_COARSE` tujuh. Standard melepaskan 123, temporal lima, full nol. Ini memberi mekanisme yang masuk akal untuk risiko cakupan Temporal QA pada Test. Perincian 124 penolakan Test tetap `UNKNOWN` karena artefaknya hanya menyimpan reason gabungan. [Skor Dev](../data/processed/baseline-phase03/predictions.jsonl) · [Pembanding](../src/tcaqa/temporal/intervals.py#L320-L399)

**Full.** Pada sample, tiga pertanyaan berhenti sebelum scope, 89 sebelum extractor, dan 36 memperoleh scope tetapi tak menghasilkan klaim. Oleh sebab itu, seluruh 128 skor dari evaluator ada, tetapi cache scorer tidak dipanggil oleh engine untuk kasus yang gagal di tiga tahap ini. Evaluator memanggil `answer_question` tanpa `calibration`, kemudian menerapkan veto margin terhadap hasilnya. CLI memasok calibration ke `decide_answerability` di dalam engine. Keputusan keduanya sama pada slice ini karena tak ada proposal valid yang bisa diveto. Reason, urutan, dan parity instrumentation harus diuji kembali saat cakupan nonzero. [benchmark.py:221–263, 443–462](../src/tcaqa/benchmark.py#L221-L263) · [pipeline.py:297–340](../src/tcaqa/pipeline.py#L297-L340)

| Ablation | Intervensi implementasi | Hasil dan interpretasi |
|---|---|---|
| Without temporal extraction | `absent` memberi prediksi kosong tetap dengan `QUERY_TIME_EXTRACTION_DISABLED`. | 0/128 by construction. Menggambarkan dependency hard gate, tidak mengestimasi kontribusi parser relatif terhadap oracle atau alternatif. |
| Without temporal reasoning | `_released_evidence(require_temporal=False)` melepas syarat `MATCH` sambil tetap membutuhkan `SUPPORTED`, kecocokan occurrence neural, dan tidak adanya veto consistency/unresolved. Penilaian temporal masih dipakai untuk consistency. | 0/128 dan 0/8.053. Pada rules, 16 hasil menjadi `CONSISTENCY_VETO` dari fragmen unresolved dan 8.037 `NO_ELIGIBLE_EVIDENCE`. Ablation melepas syarat rilis temporal, sementara gerbang consistency masih memakai waktu. |
| Without consistency | Merekonstruksi keluaran dari record `SUPPORTED` dan `MATCH` dengan exact anchor bila diberikan. Mengabaikan veto consistency dan unresolved. | 0/128 dan 0/8.053 karena record valid tidak tersedia. Desain juga menghapus veto unresolved, sehingga bukan isolasi satu faktor. |
| Without answerability | Menggunakan output verified sebelum external margin veto. | 0/128 dengan alasan identik. Yang dilepas adalah veto score. Policy abstention struktural tetap dipanggil. |
| Without evidence-based abstention | Mengembalikan span Standard, tetap melewati margin. | 125/128, sama dengan Standard. Beberapa gerbang dilewati sekaligus. Nilai matched test mendeskripsikan floor/ceiling praktis untuk proposal yang sama. |

**INFERRED.** Efek penurunan temporal dan consistency pada produk belum teridentifikasi ketika masukan yang dapat diverifikasi kosong. Continuity, conflict, dan calibration harus dibandingkan pada kandidat yang sama dan trace yang sama setelah tahap upstream terukur. [Definisi ablation](../src/tcaqa/benchmark.py#L169-L263)

## 7. Funnel kegagalan terperinci

Denominator utama rules adalah 8.053 baris. **Lulus** berarti keluaran tahap terpenuhi. **Tidak lulus/skip** dihitung terhadap total dan dibedakan dari fail bersyarat pada tabel. Angka tahap yang belum diobservasi ditulis `UNKNOWN`. "Tanpa kandidat" pada 2.892 baris yang masuk extractor direkonstruksi dari reason stack yang selalu menyertakan `NO_CANDIDATES`. Rules membentuk kandidat langsung dari daftar klaim, sehingga 16 fragmen unresolved juga tidak menyumbang klaim afirmatif. `verify_candidates`, `_consistency`, dan `decide_answerability` tetap dipanggil pada report tanpa klaim. Ini merupakan invocation teknis dengan 0 fakta yang dinilai.

| Tahap yang diminta | Rules lulus atau invocation | Tidak lulus, gagal atau skip | Arti dan dasar |
|---|---:|---:|---|
| 1. Question diterima | 8.053 | 0 (0%) | Seluruh ID unik punya output. |
| 2. Question diparse | 8.053 panggilan parser. 7.641 waktu usable. | Parser memberi objek bahkan ketika gagal dinormalisasi. Parser intent mandiri `UNKNOWN`. | `parse_question_time` dipanggil sebelum scope. |
| 3. Entity resolved | 2.892 subject string bersama relasi. | 5.161 (64,09%) tanpa joint result. Entity linking mandiri `UNKNOWN`. | Regex tidak mengeluarkan satu argumen bila joint match gagal. |
| 4. Relation resolved | 2.892 relation bersama subject. | 5.161 (64,09%) tanpa joint result. Akurasi per baris Test `UNKNOWN`. | ID ini keluaran runtime secara logis. Log Phase 09 menyimpan relasi **referensi**, bukan output resolver. |
| 5. Scope resolved | 2.892 | 4.749 gagal di antara 7.641 yang mencapai tahap (62,15%). 412 skip. | Exit path dari reason primer. |
| 6. Query interval extracted | 7.641 comparison window valid | 412 (5,12%) gagal proyek | Terjadi sebelum tahap 3–5. Lolos cue metric adalah pembilang yang berbeda. |
| 7. Candidate evidence retrieved | Tidak ada ranker retrieval di track rules. 2.892 scan segmen. | 5.161 tidak mencapai scanner. Hit rate retrieval `UNKNOWN`. | Untuk neural, 128 model span di luar engine. 0 dikonsumsi engine. |
| 8. Assertion extracted | 0 klaim afirmatif. 16 baris fragmen unresolved. | Pada 2.892 scanner, 2.876 tanpa onset yang dicatat (99,45%), 16 ditolak (0,55%). | `NO_CANDIDATES` pada kedua cabang. Jumlah segmen per alasan belum tersimpan. |
| 9. Evidence linked ke relasi | 0 | 8.053 tanpa link | 0 record target yang bisa dibangun dari klaim. |
| 10. Temporal validity verified | 0 | 8.053 tanpa match fakta. 0/0 untuk akurasi kondisional. | Rule diagnostic temporal semuanya `UNKNOWN`. |
| 11. Consistency checked | 2.892 pemanggilan, 0 penilaian dengan fakta | 5.161 skip fungsi dan 2.892 assessment kosong | Tidak ada peluang test utama untuk melihat false conflict. |
| 12. Answerability assessed | 2.892 pemanggilan policy, 0 evaluasi kandidat supported | 5.161 exit dengan `UNCERTAIN` sebelum policy. Sisanya policy tanpa kandidat. | Veto confidence tidak melepaskan klaim baru. |
| 13. Final decision released | 8.053 abstention, 0 ANSWER | 8.053 (100%) tanpa jawaban | Semua request memiliki disposition yang ditulis. |

```mermaid
flowchart LR
    A["8.053 request"] --> B["7.641 query interval usable"]
    A --> T["412 query time unresolved"]
    B --> C["2.892 scope lolos"]
    B --> S["4.749 scope unresolved"]
    C --> D["2.876 tanpa scoped assertion"]
    C --> U["16 fragmen unresolved"]
    D --> E["0 klaim afirmatif, link, dan match"]
    U --> E
    E --> F["0 jawaban"]
```

**CONFIRMED, Dev tanpa perubahan model.** Menjalankan implementasi sekarang pada seluruh 6.108 Dev memberi 5.752 waktu usable, 2.878 scope dan 6 klaim. Enam itu menghasilkan dua `MATCH`, dua `NO_MATCH`, satu `PARTIAL`, dan satu `UNKNOWN` karena granularitas. Dua jawaban keluar, satu Easy dan satu Hard, keduanya normalized EM 1. Ini setara 0,033% coverage pada Dev. Seluruh 2.878 relasi runtime yang berhasil sama dengan metadata referensi setelah inferensi. Dari 356 gagal waktu, 198 adalah bagian dekade approximate, 147 multi-cue, dan 11 short year ambigu. Ini memberi saluran untuk mengevaluasi perubahan setelah memisahkan label gold dari masukan. [Parser](../src/tcaqa/temporal/parser.py#L120-L143) · [Dev files](../data/processed/timeqa-v1)

```powershell
@'
from collections import Counter
from pathlib import Path
import json
from tcaqa.pipeline import answer_question
from tcaqa.benchmark_metrics import quality

c = Counter()
matches = Counter()
for name in ("dev.easy.jsonl", "dev.hard.jsonl"):
    with (Path("data/processed/timeqa-v1") / name).open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            assert row["split"] == "dev"
            d = row["document"]
            out = answer_question({"question": row["question"], "document": {
                "document_id": d["document_id"], "text": d["text"]}})
            result = out["result"]
            c["rows"] += 1
            c[result["reason_codes"][0]] += 1
            c["scope"] += bool(out["question_scope"])
            c["claims"] += bool(out["evidence_records"])
            for finding in out["evidence_findings"]:
                if finding["temporal"]:
                    matches[finding["temporal"]["status"]] += 1
            if result["candidate_answers"]:
                answers = tuple(x["answer"] for x in result["candidate_answers"])
                c["exact answers"] += quality(answers, tuple(row["gold_answers"]))[0]
print(c, matches)
'@ | & .\.venv\Scripts\python.exe -B -X utf8 -
```

**Instrumentation berikutnya.** Simpan per-stage `entered`, `eligible`, `passed`, `failed`, `skipped` dan multi-reason, tidak hanya reason primer. Rekam candidate IDs, offsets, predicted vs reference scope, selected time cue, paragraph/segment ID, status/attachment, per-fact interval status, conflict pair provenance, calibration eligibility dan reason final. Pisahkan telemetry inferensi dari kolom label evaluator. Simpan denominator dan definisi setiap hit count bersama versi artifact.

## 8. Analisis question scope resolution

**CONFIRMED.** `_QUESTION_FORMS` mengikat 12 pola literal pada `P39` (jabatan), `P54` (tim), `P108` (pemberi kerja), dan `P166` (penghargaan). `_question_scope` menggunakan offset cue waktu untuk memotong prefix. Cue harus didahului whitespace dan hanya boleh diikuti whitespace atau `?`. Seluruh prefix harus lulus `fullmatch`. Subject terbentuk dari pengulangan word token dengan beberapa apostrof/tanda hubung. Tanda kurung, nama kompleks, variasi sintaksis, relasi di luar daftar, dan kualifier tertentu bisa gagal. `_AMBIGUOUS_SUBJECT` menolak beberapa kata seperti `and`, `only` dan `before`. Implementasi belum memiliki named entity linking, role arguments, arah relasi formal, dan coreference. [pipeline.py:17–50, 124–139](../src/tcaqa/pipeline.py#L17-L50)

Dalam log rules, 4.339 baris mempunyai relasi referensi di luar empat kelas. Dari baris itu, 4.058 berhenti pada scope dan 281 berhenti lebih dini pada waktu. Empat kelas yang sudah didukung mempunyai 3.714 baris. Sebanyak 691 masih berhenti pada scope, 131 pada waktu, dan 2.892 mencapai extractor. Dengan demikian, 85,45% dari 4.749 kegagalan scope berada pada relasi di luar katalog. Sisanya menunjukkan keterbatasan bentuk pertanyaan bahkan ketika katalog relasi sesuai. Relasi referensi digunakan hanya untuk tabulasi. [Agregat per relasi](../data/processed/benchmark-phase09/metrics.json) · [Per-row reasons](../data/processed/benchmark-phase09/predictions.jsonl)

**CONFIRMED pada Dev.** Semua 2.874 kegagalan scope setelah validasi waktu jatuh pada `body_fullmatch_failed` dalam pemecahan diagnostik yang mengikuti precondition resolver. Sebanyak 446 punya relasi referensi dalam empat kelas. Tidak ada kegagalan dari suffix gate atau guard subject pada cohort Dev resmi yang mencapai tahap diagnosis itu. Probe sintetik tetap menunjukkan batas antarmuka. Dengan dokumen `Mira served as archivist in 2012.`, `What role did Mira hold in 2012?` menghasilkan `ANSWER`. Variasi `In 2012, what role did Mira hold?`, `What job did Mira have in 2012?` dan nama dengan parenthesis menghasilkan `QUESTION_SCOPE_UNRESOLVED`. Menambahkan tahun kelahiran ke nama membuat parser melihat dua cue dan berhenti lebih awal. Cakupan terhadap pertanyaan Inggris alami belum diketahui di luar probe dan perbandingan Human Test. [Pola dan gate](../src/tcaqa/pipeline.py#L124-L139) · [Pemilihan cue](../src/tcaqa/temporal/parser.py#L125-L143)

**Rekomendasi.** Pertahankan pola yang diterima sebagai fast path dengan coverage yang jelas. Tambahkan resolusi terpisah untuk entity spans, intent dan role arguments, kandidat relation ID dan arahnya, serta temporal qualifier. Bangun alias dengan judul/pengulangan mention yang dapat ditautkan dalam dokumen. Ukur ambiguity, none-of-catalog, alias collision, dan false resolution secara terpisah. Metadata relasi TimeQA dapat dipakai sebagai target supervision Train/Dev atau evaluator-only. Runtime berlaku untuk kedua mode dan menerima input publik yang konsisten.

## 9. Analisis evidence dan assertion extraction

**CONFIRMED.** `_sentences` memotong pada whitespace setelah `.`, `!` atau `?`. Pada segmen yang sudah di-strip, `extract_literal_claims` memakai `onset.match` dengan subject literal, spasi, dan predicate yang langsung menyusul. Contoh predicate tim hanya `played for`. Segmentasi tidak mengumpulkan referensi antarsegmen. Setelah onset, `_statement_prefix` mengharuskan aturan waktu terminal dan menolak beberapa temporal expressions. Pemeriksaan berikutnya menolak boundary tidak lengkap, assertion negated yang dikenal, grammar value yang tidak cocok, coordination atau atribut value tertentu, serta wording hedged/indefinite. Klaim yang lolos membawa span assertion dan nilai object. `build_evidence_record` memeriksa dokumen, sumber, dan prefix subject–predicate–object dengan predicate yang sama. Ini menggabungkan ketepatan provenance dengan sebuah grammar yang terbatas. [evidence.py:18–49, 178–235, 238–307, 310–388](../src/tcaqa/verification/evidence.py#L238-L307)

| Petunjuk dari Dev pada 2.872 `NO_SCOPED_ASSERTIONS` | Baris | Apa yang dibuktikan |
|---|---:|---|
| Subject dan predicate yang dikenali hanya ditemukan di segmen berbeda | 1.398 | Pola kata ada di dokumen, tanpa segmen yang menyatukan. |
| Subject exact ada, predicate katalog tidak ditemukan | 1.159 | Exact-subject gate bukan satu-satunya penyebab. |
| Subject dan predicate sama-sama ada di satu segmen, tanpa pola adjacent | 258 | Onset yang disyaratkan tidak ada walau dua petunjuk dekat. |
| Subject exact tidak ditemukan pada pencarian case-insensitive berbatas token | 57 | Perlu audit peluang alias/coreference, bersama kemungkinan scope salah. |

Probe tersebut mereplikasi regex `_literal_words` dan definisi segmen. Ia melihat keberadaan kata, sehingga tabel **tidak** memberi hit rate evidence semantik. Pengembalian metadata paragraf kanonik melalui request pada seluruh 2.878 Dev dengan scope tetap memberi alasan primer identik. **INFERRED.** Pembuangan metadata paragraf pada benchmark layak diperbaiki untuk provenance dan retrieval, tetapi perubahan tunggal itu tidak menjelaskan kegagalan Dev. [Adapter](../src/tcaqa/benchmark.py#L142-L147) · [Validasi paragraf](../src/tcaqa/pipeline.py#L75-L121)

Probe sintetis dengan question yang sama menunjukkan bahwa `Mira was appointed archivist in 2012.`, `In 2012, Mira served as archivist.`, dan alias surname saja tidak lolos onset. `Mira served as archivist and trainer in 2012.` menjadi fragmen unresolved. Bench melakukan pencarian lexical anchored. Ia belum memiliki retrieval top-k atau entity graph lokal. MiniLM menghasilkan offset jawaban yang cocok sebagai *proposal*. Hubungan subject–relation–object, attachment waktu, polarity, dan qualifier tetap memerlukan bukti sendiri. [Extractor](../src/tcaqa/verification/evidence.py#L246-L307) · [Model span](../src/tcaqa/baseline/scoring.py#L37-L67)

**CONFIRMED, dua lapis offset.** Norma dataset menyimpan answer slice Unicode zero-based, end-exclusive, serta batas paragraf. Runtime menelusuri offset dalam sumber yang sama dan melarang doc ID atau exact source slice yang salah. Benchmark menghapus title/paragraph metadata dan mempertahankan text. Ini menghilangkan alat bantu segmentasi tanpa menggeser offset. Audit 128 span Dev tersimpan mengonfirmasi semua top span masih exact dengan `document.text[start:end]`. Risiko saat menerima PDF/DOCX nanti adalah normalisasi ekstraksi yang menggeser offset. Gunakan satu versi teks stabil dan mapping ke halaman/paragraf. [normalize.py:93–104, 177–219](../src/tcaqa/data/normalize.py#L177-L219) · [Verifikasi sumber](../src/tcaqa/verification/evidence.py#L310-L357)

**Representasi.** `EvidenceClaim` dan `TemporalEvidenceRecord` cocok sebagai basis, dengan subject, relation, object, span, `object_id` opsional, provenance dan `TemporalMention`. Tambahkan tipe internal `FactHypothesis` terpisah dari hasil verified. Ikat span subject/predicate/object dan cue waktu ke dokumen plus hash versi. Tandai polarity, modality, temporal role, attachment certainty, alternatif interpretasi, per-endpoint granularity, status unknown dan provenance `rule/model/manual`. Bedakan valid time dan waktu pelaporan. Serialisasi canonical sekarang membawa interval dan evidence spans, sedangkan detail time mention dan identity juga ada di `evidence_findings`. Apabila hasil kontrak perlu berubah, lakukan versioning setelah persetujuan dan uji round-trip. [evidence.py:92–141](../src/tcaqa/verification/evidence.py#L92-L141) · [consistency.py:63–77](../src/tcaqa/verification/consistency.py#L63-L77)

## 10. Analisis temporal extraction dan reasoning

### Temporal interval extraction

**CONFIRMED.** `_PATTERN` dan `parse_bound` mengenali point/range, `before/after`, `since/until`, `during`, beberapa inklusi eksplisit, dan bentuk English month/day/decade. `extract_temporal_expressions` menyimpan semua lexical mention dan offset. `parse_question_time` memilih satu bila unik atau mengembalikan `MULTIPLE_TEMPORAL_EXPRESSIONS`. `parse_bound` memisahkan normalized, approximate, dan unresolved. Pada periode relatif, short year, dekade awal/akhir, batas hilang, dan ekspresi negated, sistem mempertahankan ketidakpastian. Label `overlap` didukung engine, sementara parser belum memiliki produksi lexical khusus untuk intent overlap umum. [parser.py:16–143](../src/tcaqa/temporal/parser.py#L16-L143) · [normalization.py:73–285](../src/tcaqa/temporal/normalization.py#L73-L285)

**CONFIRMED.** Variabel "berhasil ekstraksi" dapat berarti cue terdeteksi dengan offset/label cocok, comparison window bisa diproyeksikan, atau cue terikat ke fakta benar. Ketiganya belum sama. Dev mempunyai 5.961 exact cue match, 5.752 jendela yang usable, dan enam klaim yang bisa diproses secara temporal. Pada fase evidence, semua interval eksplisit berujung open dipertahankan dengan status unresolved. Tanggal bare dengan normalisasi baik juga diubah menjadi unresolved jika tidak punya marker whitelist. Probe `since 2010` dan `archivist 2012` masing-masing memicu `OPEN_EVIDENCE_SCOPE_UNRESOLVED` dan `BARE_EVIDENCE_DATE_UNRESOLVED`. Batas ini melindungi dari perluasan validity yang belum terikat. Label definitif hanya layak setelah attachment divalidasi. [evidence.py:350–382](../src/tcaqa/verification/evidence.py#L350-L382) · [Gate usable](../src/tcaqa/temporal/intervals.py#L141-L149)

### Temporal reasoning

| Kemampuan | Logika yang ada | Prioritas evaluasi mendatang |
|---|---|---|
| Jendela perbandingan | Ordinal Gregorian half-open `[start, end_exclusive)`. Bucket year/month/day/decade dan batas representasional ±∞ jika open side eksplisit. | Pertahankan model dan unit test. Bedakan open yang sah dari unknown yang tidak bisa diproyeksikan. |
| Boundary dan granularitas | Flag override default. `before/after/until` eksklusif pada cutoff, `since` inklusif pada start, range biasa inklusif. Kurangi bucket boundary berpresisi lebih rendah untuk jendela guaranteed. | Pertahankan precision relatif query dan batas kalender. Tambahkan round-trip struktur bukti dengan heterogenitas per endpoint. |
| Logika match | `NO_MATCH` bila disjoint. `before/after` butuh seluruh jendela kemungkinan fakta di sisi cutoff. Point/range/during/since/until butuh coverage seluruh query. `overlap` menerima shared window terjamin atau query yang memuat jendela kemungkinan. | Definisikan quantifier pertanyaan dari data Train/Dev independen. Uji "kapan/pernah sebelum" dibanding "seluruh interval". |
| Relasi interval | `allen_relation` membedakan 13 relasi. Touching endpoints dapat menjadi `MEETS` tanpa overlap pada jendela half-open. `PARTIAL` dan `UNKNOWN` tetap berbeda. | Pertahankan hubungan interval. Variasi dengan temporal relation relatif/event-anchored perlu grounding tersendiri. |
| Dukungan beberapa klaim | Verifier memakai `MATCH` dari satu klaim individual per nilai. Union coverage lintas klaim belum tersedia. | Ukur kesalahan pada fakta yang sama. Union hanya untuk identity, relation, dan qualifier sama, periode terjamin tanpa gap, serta bukti nonkonflik. |

Probe dengan dua catatan harian untuk tanggal berturutan memberi `ABSTAIN/PARTIAL` pada query dua hari. Probe `before 2012` pada fakta 2010–2014 memberi `PARTIAL_DIRECTIONAL_SUPPORT`. Ini **CONFIRMED** sebagai kebijakan saat ini. **HYPOTHESIS** bahwa suatu mode query seek-existence atau union terbatas meningkatkan valid recall perlu kumpulan label independen. Zero coverage Test tidak dapat menguji penyebab hilir ini. D-013 wajib dipakai sebagai baseline. [Interval engine](../src/tcaqa/temporal/intervals.py#L53-L111) · [Projection dan match](../src/tcaqa/temporal/intervals.py#L244-L399) · [D-013](../DECISIONS.md#d-013--calendar-interval-comparison-policy)

## 11. Analisis consistency verification

**CONFIRMED.** `_consistency` menyaring klaim dengan `NO_MATCH`, kemudian mempertimbangkan pasangan yang berpotensi beririsan pada query. ID review yang sama mewakili alias dan tidak dianggap berbeda. Jika identitas belum direview, teks sama yang dinormalisasi juga dieliminasi dari pasangan. Conflict eksplisit memerlukan scope eksklusif yang dinyatakan, dua reviewed distinct object IDs, dan hari overlap yang terjamin pada query. Cardinality atau identitas tidak pasti menghasilkan `UNKNOWN` dengan reason. Dua klaim berbeda yang disjoint dan legitimate succession dapat tetap konsisten. Untuk `multi_valued`, fungsi mengizinkan nilai simultan lewat default bila ada dukungan positif. [consistency.py:100–179](../src/tcaqa/verification/consistency.py#L100-L179)

Jalur otomatis hanya menetapkan `P166` multi-valued. `P39/P54/P108` tetap unknown. Extractor mengisi object ID kosong, sehingga explicit exclusive conflict path diuji dengan reviewed inputs. `pointwise/accumulate` menggambarkan generator TimeQA. Fase sebelumnya menemukan label yang mempunyai beberapa nilai sah. Jangan gunakan mode generator sebagai aturan eksklusivitas. Probe sintetik dengan jabatan berbeda di 2012 dan 2013 menghasilkan jawaban 2012. Jika keduanya 2012, jalur otomatis memberi `ABSTAIN/MATCH/UNKNOWN`, reason `RELATION_CARDINALITY_UNKNOWN`. [pipeline.py:288–314](../src/tcaqa/pipeline.py#L288-L314) · [Audit relation metadata](dataset_audit/PHASE_00_AUDIT.md#relation-metadata) · [D-014 dan D-016](../DECISIONS.md)

**INFERRED, skala dan false conflict.** Saat extractor lebih luas, alias yang tidak dikanonisasi, dua tim berbeda tingkat, atau dua jabatan dengan qualifier berbeda dapat memicu false conflict atau ambiguity. Dedup perlu mempertahankan semua provenance, mengelompokkan subject/relation/scope/qualifier, dan menilai identity sebelum eksklusivitas. `combinations` berbiaya O(m²) terhadap fakta relevan. Ukur dahulu per dokumen. Untuk himpunan besar, indeks waktu atau sweep-line dapat menekan jumlah pasangan sambil menjaga semantics. Existing proof overlap tetap dipakai. Tambahkan tes copied mentions, same-role alias, dual affiliation, polarity, coarser boundaries dan multi-valued conflict yang benar-benar kontradiktif untuk pasangan subject–relation–object yang sama.

## 12. Analisis answerability dan confidence calibration

**CONFIRMED.** MiniLM CPU pinned memakai window 384 token, stride overlap 128, batch empat, empat thread, seed 17, dan batas jawaban 30 token. Pada setiap window, class token null dihitung dari jumlah start/end logits. Engine memilih span joint terbaik di seluruh dokumen dan **minimum** null score di seluruh window. `margin = best_span_score − min_window_null_score`. Dua komponen dapat berasal dari window berbeda. Ini adalah preferensi skor berdasarkan scoring heuristic. Ia belum menjadi probabilitas temporal validity, kualitas evidence, kebenaran jawaban, atau calibrated grounded correctness. [baseline/model.py:23–29, 113–174](../src/tcaqa/baseline/model.py#L113-L174) · [EvidenceScore](../src/tcaqa/baseline/scoring.py#L16-L34)

**CONFIRMED.** Phase 03 membagi Dev calibration/reporting secara deterministik dari document ID, masing-masing 64 baris dengan strata 32 Easy dan 32 Hard. Phase 07 memverifikasi asal skor, mencari threshold Dev dengan balanced answerability accuracy, lalu tie-break F1 jawaban, nilai paling dekat nol, dan threshold lebih besar. Labels berasal dari gold set `[]` vs nonempty. Threshold beku `-7.928755164146423` memakai perbandingan ketat `>`. Dua calibration bins adalah empirical fraction gold-nonempty, 60/62 di atas dan 1/2 di bawah/sama. Runtime menggunakannya sebagai laporan deskriptif, dengan calibration opsional sebagai veto. [baseline/evaluation.py:46–116, 153–203](../src/tcaqa/baseline/evaluation.py#L46-L116) · [calibrate_threshold](../src/tcaqa/baseline/metrics.py#L119-L138) · [Phase 07 JSON](../data/processed/answerability-phase07.json)

| Partisi atau audit score-only | Gold nonempty / empty | Ukuran atau batas yang diamati |
|---|---:|---|
| Dev calibration | 61 / 3 | Deteksi 1/3 gold-empty. Recall abstention 33,3%. Dua prediksi empty total. Wilson 95% ilustratif untuk 1/3 adalah 6,15–79,23%. |
| Dev reporting | 55 / 9 | Deteksi 1/9. Precision abstention 1/3. Balanced accuracy 53,74%, selective risk 72,13% pada 95,31% coverage. |
| Sample Test skor tercatat | 110 / 18 | 125 margin lolos. Median gold-nonempty 3,8146 dan gold-empty −2,9125. Top gold-empty 18,0208. AUROC ranking margin versus label answerability 0,8045. |

**INFERRED.** Tiga negatif membuat pemilihan threshold sensitif pada satu baris. Audit belum cukup untuk mengesahkan probability bin atau reliability pada candidate yang sudah terverifikasi. Frozen Test score dipakai untuk analisis distribusi saja. Tidak ada pencarian threshold pada Test. Pada sample Test, jumlah window per row 3–48 dengan median 7. Pemakaian ekstrem max/min memberi hipotesis bias length/window. Uji di Dev dengan matching panjang dokumen dan per-window aligned null difference. Ukur reliability pada strata, cek window/candidate/top-k dan freeze setiap definisi skor baru sebelum banding. [Artefak skor Dev](../data/processed/baseline-phase03/predictions.jsonl) · [Prediksi Phase 09](../data/processed/benchmark-phase09/predictions.jsonl)

Lebih dulu kumpulkan kandidat valid dan label berbeda untuk dataset-answerable, kandidat benar, source entailment, temporal support, dan konfliktual. Pilih operating point hanya pada Dev document-group calibration yang representatif. Pisahkan Dev untuk tuning komponen, kalibrasi dan reporting, atau gunakan group cross-validation bila sampel kecil. Perluas negative Dev dengan gold-empty, before/after counterfactual yang dikurasi, evidence hilang, waktu salah, dan konflik. Simpan dataset asal tiap tipe. Ukur reliability/Brier/ECE dengan bin support, AUROC/AUPRC untuk target yang disebutkan, risk–coverage dan false acceptance. Bandingkan margin yang ada, score calibrated sederhana dan verifier features. Confidence hanya menahan jawaban yang sudah lolos safety gate. [Kamath et al., 2020](https://aclanthology.org/2020.acl-main.503/) · [Guo et al., 2017](https://proceedings.mlr.press/v70/guo17a.html)

## 13. Analisis evidence-based abstention

| Keadaan | Output runtime saat ini | Batas interpretasi |
|---|---|---|
| Dukungan penuh source/time/consistency | `ANSWER / ANSWERABLE`, citation dan `VERIFIED_EVIDENCE`. Margin yang dipasang boleh memveto. | Sintetik demo dan dua jawaban Dev menunjukkan cabang ini bekerja. |
| Dukungan parsial | `ABSTAIN / UNCERTAIN`, `INCOMPLETE_TEMPORAL_COVERAGE` dan potongan interval terjamin bila ada. | Schema menerima `QUALIFIED_ANSWER`. D-015 menetapkan hanya `ANSWER` dan `ABSTAIN` untuk jalur sekarang. |
| Waktu ambigu | `ABSTAIN / UNCERTAIN` melalui query unresolved atau temporal reason dari evidence. | Granularity, ketidakjelasan batas, dan cue belum terikat perlu reason terpisah untuk perbaikan. |
| Bukti konflik | `ABSTAIN / UNCERTAIN`, consistency `CONFLICT` dan reason, atau `UNKNOWN` untuk pasangan belum direview. | Label contradiction berada pada axis consistency. |
| Bukti hilang atau extraction gagal | `ABSTAIN / UNCERTAIN` dengan alasan scope, absence, unresolved, atau model link. | Kegagalan menemukan bukti meninggalkan keberadaan fakta dalam dokumen sebagai unknown. |
| Semua kandidat yang ditautkan terbukti disjoint | `ABSTAIN / UNANSWERABLE` jika seluruh kandidat dan scope yang disediakan disjoint. | Status relatif ke klaim yang berhasil ditemukan. Gold-empty adalah label benchmark yang terpisah. |

**CONFIRMED, precedence.** `_evidence_abstention` mengutamakan consistency findings, validitas query, candidate/link, lalu detail temporal. Orkestrator dapat menimpa status decision dan primary reason dengan fragmen unresolved global. Probe `Mira did not serve as curator in 2000. Mira served as archivist in 2012.` untuk 2012 menghasilkan `ABSTAIN / MATCH / UNKNOWN` karena fragmen tahun 2000. Ini adalah potensi false abstention setelah ekstraksi menjadi lebih luas. Pertahankan guard untuk fragmen yang mungkin relevan. Uji prioritas berbasis scope dan overlap yang bisa diverifikasi sebelum mengubahnya. Probe disjoint sederhana menghasilkan `UNANSWERABLE` yang dapat dijelaskan. [policy.py:75–187](../src/tcaqa/answerability/policy.py#L75-L187) · [Override pipeline](../src/tcaqa/pipeline.py#L324-L340)

**Rekomendasi tiga arah bersyarat.** Pertahankan dua public decisions untuk perbaikan upstream awal. `QUALIFIED_ANSWER` layak dipertimbangkan untuk pertanyaan yang menerima jawaban subset dengan interval yang disebut eksplisit dan ditautkan ke sumber. Syaratnya adalah subwindow finite/terjamin, argumen dan waktu terikat, bukti bebas konflik pada subwindow, batas klaim mengikuti cakupan bukti, dan output menyebut bagian yang tidak terjawab. Pertanyaan yang meminta full coverage atau mengandung ambiguitas material tetap abstain. Nilai qualified secara terpisah untuk validity subwindow, unsupported extension, false accept dan credit partial. Perubahan kontrak/policy memerlukan review owner. Gate ini bisa dinilai setelah klaim valid mulai masuk. [Schema hasil](../schemas/verification_result.schema.json) · [D-015](../DECISIONS.md#d-015--strict-temporal-sufficiency-and-optional-dev-confidence-veto)

## 14. Pengujian sintetik dan batas benchmark

Fixture Phase 09 membuat object IDs dan cardinality yang ditentukan, menyediakan sentence assertions dan memanggil `verify_candidates` lalu `decide_answerability`. Ia menguji interval, conflicting overlap, disjoint, coarse dan multi-answer. Ia melewati dua gerbang utama `_question_scope` dan `extract_literal_claims` yang mendominasi failure benchmark. Lima belas kasus memberi signal regresi kecil. Konflik positif hanya satu. Dua keluaran statistik 100% belum mengestimasi generalisasi document-level. [benchmark_fixtures.py:15–121](../src/tcaqa/benchmark_fixtures.py#L15-L121)

Suite yang dijalankan juga mempunyai tes end-to-end nyata pada fixture tertentu. Ada exact offsets, JSON/text, paragraph boundaries, award multiplicity, top-span link, dan margin veto. Probe audit tambahan memakai kalimat buatan seperti di bagian 8–13, tanpa mengambil contoh dari Test. Tambahkan kesulitan kombinatorial pada Train/Dev (alias+fronted time, scattered evidence, multiple roles, two dates, split document revision) serta independent adjudication lapisan scope/fact. Laporkan suite sintetik, Dev diagnosis, dan held-out benchmark dalam tabel berbeda. [Tests pipeline](../tests/test_pipeline.py#L42-L200) · [Tests score/anchor](../tests/test_pipeline.py#L283-L326)

**CONFIRMED, tanggal insidental.** Pada `In 2012, Mira wrote about having been an archivist.`, filter Temporal QA menerima interval untuk span `archivist`. Tahun mengkualifikasi tindakan menulis. Kalimat itu belum membuktikan jabatan pada tahun yang sama. Strict runtime memberi `NO_SCOPED_ASSERTIONS`. Ini menunjukkan mengapa timestamp per segmen perlu ditautkan ke predikat yang diperiksa.

```powershell
@'
from tcaqa.benchmark import _temporal_candidate
from tcaqa.pipeline import answer_question

def request(q, text):
    return {"question": q, "document": {"document_id": "synthetic", "text": text}}
q = "What role did Mira hold in 2012?"
base = "Mira served as archivist in 2012."
cases = (
    (q, base, "VERIFIED_EVIDENCE"),
    ("In 2012, what role did Mira hold?", base, "QUESTION_SCOPE_UNRESOLVED"),
    (q, "Mira was appointed archivist in 2012.", "NO_SCOPED_ASSERTIONS"),
    (q, "Mira did not serve as curator in 2000. " + base, "UNRESOLVED_SCOPED_ASSERTION"),
    (q, "Mira served as archivist since 2010.", "MISSING_RESOLVED_EVIDENCE_TIME"),
    ("What role did Mira hold before 2012?",
      "Mira served as archivist from 2010 to 2014.", "INCOMPLETE_TEMPORAL_COVERAGE"),
)
for query, text, reason in cases:
    result = answer_question(request(query, text))["result"]
    assert result["reason_codes"][0] == reason
    print(result["decision"], result["temporal_status"], result["reason_codes"])
text = "In 2012, Mira wrote about having been an archivist."
start = text.index("archivist")
assert _temporal_candidate(request(q, text), (start, start + len("archivist")))
assert answer_question(request(q, text))["result"]["reason_codes"][0] == "NO_SCOPED_ASSERTIONS"
'@ | & .\.venv\Scripts\python.exe -B -X utf8 -
```

## 15. Integritas dataset dan metodologi evaluasi

### Dataset dan preprocessing

**CONFIRMED.** SHA-256 ZIP cocok dengan audit, `dc2d0f40e889218135e860d00d2efad3a84c13fadb5becca74e4eccc09caa3b5`. Bentuk asli dicek dengan membaca member Train/Dev dan metadata relasi. QA Train gzip JSONL memakai `idx/question/context/targets/from/end/paragraphs`. QA Dev JSONL menyimpan field yang sama kecuali offset `from/end`. Anotasi Train berbentuk array JSON dengan `index/type/link/questions/paras`. File berakhiran `.json` di kedua jalur tersebut mewakili serialization berbeda. `from/end` adalah answer offsets. Pemisahan anotasi menyimpan `raw_time` sendiri. Source canonical menerapkan join pada source family, group dan ordinal. Exact context, target list, dan offsets diverifikasi sebelum menulis record. Target `[""]` dinormalisasi ke array kosong dan `is_unanswerable`. Hard negative boleh tanpa segment hanya pada kondisi yang dibatasi code. [loaders.py:31–84](../src/tcaqa/data/loaders.py#L31-L84) · [normalize.py:243–356](../src/tcaqa/data/normalize.py#L243-L356) · [Audit raw](dataset_audit/PHASE_00_AUDIT.md#raw-schema-and-gold-evidence)

Manifest mencatat preprocessing version 1, 45.492 QA, 5.638 anotasi, 22.486 segment, 42.910 spans, 13.308 annotation-derived spans, 3.136 multi-answer rows, 6.230 unanswerable rows, dan 520 generated Hard negatives. Issue count nol menunjukkan hasil validator terhadap aturan saat ini. Semantik interval anotasi dan presisi yang benar-benar didukung teks perlu penilaian terpisah. Dari 102 relasi upstream, 76 mode accumulate, delapan pointwise dan 18 n/a. Normalisasi menyimpan raw family, variant, relation ID, group ID, context hash, dan answer/source locator. Dengan demikian preprocessing menyediakan bahan evaluasi dan metadata dokumen, walau adapter benchmark mengirim sebagian document-side fields ke engine. Ketiadaan evidensi runtime adalah persoalan ekstraksi dari text. Memasok annotation gold sebagai masukan akan menggelembungkan coverage. [Manifest](../data/processed/timeqa-v1/validation_report.json) · [timeqa.py:157–209, 232–290](../src/tcaqa/data/timeqa.py#L157-L209) · [Data contracts](../DATA_CONTRACTS.md)

### Split, pairing, dan sampling

- **CONFIRMED dari audit dan freeze.** Pasangan Train/Test berbagi lima raw ID dalam satu group dan 33 konteks identik. Dev/Test berbagi lima raw ID dalam group lain dan delapan konteks identik. Train/Dev mempunyai 26 konteks identik dengan 0 raw ID/group bersama. Sebagian overlap mempunyai target atau interval yang berbeda. Sumber `source_split`, group dan ordinal mencegah join annotation lintas split. Overlap corpus meningkatkan risiko ketika training baru dilakukan. Jalur runtime benchmark saat ini mengambil question dan dokumen saja.
- **CONFIRMED.** Human Test dan main Test mempunyai 989 raw ID berpasangan pada tiap difficulty. Semua pasangan memiliki set gold yang sama pada artefak pairing. Human Test bertumpang tindih konteks dengan main Train dan Dev, dan Human Train/Human Test juga berbagi dua konteks. Easy dan Hard mempunyai dependensi ID pada split yang sama. Denominator 8.053 menghitung baris varian. Neural memilih 32 per file dengan ranking hash `17:raw_id` dan canonical ID sebagai tie-break. Gabungan memberi bobot sama untuk empat file. Perbandingan antar metode neural memakai cohort yang sama. Perbandingan dengan track semua rules perlu denominator eksplisit.
- **CONFIRMED.** Eksklusi dua group audited menurunkan rules cohort menjadi 8.021 dan menghasilkan coverage nol. Filter tersebut menghapus group tertentu. Ia belum membuat seluruh cohort document/page-disjoint. Human pairing menunjukkan abstention pada kedua wording, sehingga robustness parafrasa belum terbukti pada jawaban yang sukses.
- **UNKNOWN.** Paparan artikel atau QA identik pada pretraining model publik tidak diaudit. Laporkan model card dan definisikan independent-doc performance ditinjau dari split proyek.

[Audit split](dataset_audit/PHASE_00_AUDIT.md#split-integrity) · [Sampling dan pair](../src/tcaqa/benchmark.py#L106-L147) · [Phase 09 protocol](PHASE_09_EVALUATION.md#frozen-protocol)

**CONFIRMED, batas freeze.** `_freeze` mengunci hash source, manifest, calibration, dan provenance model, lalu memeriksa digest file Dev. Empat input holdout dicatat dengan variant dan row count. `_read_rows` memeriksa jumlah, split, ID dan label shape, lalu menghasilkan checksum file aktual saat run. Konfigurasi pra-run belum memuat expected checksum per file holdout. Kustodian dapat menyimpan expected digest sebelum run agar perubahan payload dengan format dan count sama terdeteksi. Kontrol ini hanya butuh hash bytes yang disediakan evaluator. [Freeze](../src/tcaqa/benchmark.py#L59-L103) · [Reader](../src/tcaqa/benchmark.py#L106-L130)

### Metrik, laporan, dan independensi

`quality` mengambil EM/F1 terbaik antara nilai prediksi dan gold, memberi 1 pada keduanya kosong dan 0 bila hanya satu kosong. Set EM menguji seluruh set yang dinormalkan, sehingga lebih informatif untuk multi-answer daripada best-of saja. Exact evidence F1 membandingkan pasangan start/end dengan `answer_spans` gold. Label ini menilai span jawaban. Entailment kalimat, argument spans, dan attachment temporal memerlukan label tersendiri. Answerability memakai gold-empty/return-nonempty. Positive answers dapat salah isi walau true positive bagi keputusan menjawab. `margin_auroc` memasukkan label gold-empty dan margin yang sama untuk semua metode neural. Decision AUROC pada keputusan biner memiliki dua tingkat saja. [benchmark_metrics.py:27–49, 87–151](../src/tcaqa/benchmark_metrics.py#L27-L49)

Coverage `answered/N` dan risk `wrong_answered/answered` terverifikasi. Kurva mengelompokkan margin yang tie dan menyapu kandidat eligible sebelum cutoff. `aurc = area/eligible` dengan step atas, sehingga standard 0,6807 memakai eligible 128, temporal 0,5208 memakai eligible empat, dan full undefined dengan eligible nol. Bandingkan risk pada coverage bersama, laporkan eligible count dan maximum coverage, serta joint error seperti kegagalan yang terlepas di seluruh N. Benchmark cue referensi dibangun dari template dan subject referensi dari group untuk evaluasi. Runtime tidak menerima label ini. Human operator strata berasal dari prediksi, sehingga Human dan official memerlukan denominator cue yang dilaporkan terpisah. [Risk curve](../src/tcaqa/benchmark_metrics.py#L51-L84) · [Cue reference](../src/tcaqa/temporal/evaluation.py#L34-L60) · [Phase 09 metrik](PHASE_09_EVALUATION.md#comparisons-and-metrics)

**Protokol baru.** Simpan Phase 09 sebagai pembanding beku. Gunakan Train dan Dev untuk perbaikan, tuning, calibration dan ablation diagnosis. Kelompokkan page, context hash, raw ID dan pasangan varian, lalu pilih split tanpa overlap sambil menjaga coverage strata relasi, operator, open/coarse dan negative type. Siapkan held-out baru dengan dokumen yang belum dilihat dan pertanyaan natural beranotasi. Sebelum membuka labelnya, freeze source, model, sampling, group exclusions, annotation guide, kebijakan partial, metric denominators, dan ambang release. Pisahkan tabel official historical, development, independently held-out TimeQA-style, dan unseen user-like PDF/DOCX/TXT atau dokumen teks tervalidasi. Laporkan coverage, risk, QA set scoring, retrieval recall, exact/overlap span, temporal validity independen, conflict dan latency per kelompok. Berikan interval dengan bootstrap cluster page dan pair-aware comparisons ketika support memadai. [Evaluation plan](../EVALUATION_PLAN.md) · [D-017](../DECISIONS.md#d-017--frozen-timeqa-evaluation-and-ablation-protocol)

## 16. Matriks root cause

| ID dan klasifikasi | Masalah dan bukti | Lokasi | Akar penyebab dan kepastian | Dampak dan dependensi | Rekomendasi | Validasi |
|---|---|---|---|---|---|---|
| R1 · Question understanding | 4.749 scope fails, 4.058 di luar katalog dan 691 di empat relasi. Probe parafrasa gagal. | `pipeline.py:17–50, 124–139` | Joint literal template dengan katalog empat relasi dan aturan posisi cue. **CONFIRMED, tinggi.** | Primer. Extractor tidak dipanggil saat scope gagal. | Resolver bertahap entity/intent/relation/temporal role, fast path untuk pola presisi. | Scope precision/recall, per relasi dan parafrasa, disjoint Dev. |
| R2 · Evidence extraction | 2.892 mencapai extractor, 0 klaim Test. Dev enam dari 2.878 scope. | `evidence.py:18–49, 216–307, 350–388` | Onset anchored, predicate kecil, grammar value/waktu terminal, validasi semantik memakai grammar yang sama. **CONFIRMED, tinggi.** | Primer. Sekadar adanya span exact belum membentuk fakta. Verifier hilir kehilangan masukan. | Retrieval top-k dalam dokumen dan structured assertion hypotheses, verifier provenance terpisah. | Gold unit recall@k, linked assertion P/R, direction/time attachment dan negative fixture. |
| R3 · Integration/architecture | 128 skor tersedia pada evaluator. 0 masuk sebagai kandidat engine pada sample gagal. | `pipeline.py:291–305`, `benchmark.py:221–263, 443–462` | Neural hanya dipanggil saat rules menghasilkan klaim dan membatasi final candidate ke top span. **CONFIRMED, tinggi.** | Primer. Sinyal neural tak bisa memperluas scope atau fakta. | Candidate proposer bounded sebelum verifikasi, span top-k opsional dengan exact links. | Uji injected scorer, no-claim path, duplicate occurrence, candidate parity. |
| R4 · Temporal extraction | 412 Test waktu unusable. Dev 198 approximate, 147 multi-cue, 11 short year. | `parser.py:120–143`, `intervals.py:244–286` | Single-cue policy dan projection konservatif. **CONFIRMED, tinggi** untuk Dev. Detail Test **UNKNOWN**. | Lebih kecil dari R1/R2. Gagal waktu memblokir resolver. | Pilih temporal qualifier setelah mark entity/time mentions. Jaga uncertainty aslinya. | Cue F1 dan attachment accuracy, relative/multi-cue dan title date. |
| R5 · Temporal reasoning | Dua hari bersebelahan gagal `MATCH` bila bukti terpisah. Cutoff campuran memberi `PARTIAL`. | `intervals.py:320–399`, `consistency.py:229–245` | Decision menuntut satu klaim full-match dan containment sesuai D-013. **CONFIRMED, tinggi** pada probe. Dampak Test **UNKNOWN**. | Potensi bottleneck setelah R2. | Uji operator intent dan union terjamin per exact fact identity. | Adjudicated boundary, gap, existential vs full period, no unsupported extension. |
| R6 · Consistency verification | Explicit conflict berjalan pada reviewed fixtures. Runtime default unknown selain P166. | `consistency.py:100–179`, `pipeline.py:288–290` | Auto object identity/cardinality belum direview. **CONFIRMED, tinggi** untuk perilaku. | Potensi ambiguity/false block saat claim recall meningkat. | Dedup, typed qualifiers dan relation/cardinality registry konservatif. | Legitimate succession, role overlap, aliases, concurrent team, confirmed conflict. |
| R7 · Answerability calibration | Hanya tiga negatif Dev calibration. Model margin 125/128 lolos di Test. | `baseline/model.py:139–174`, `baseline/metrics.py:119–138`, `policy.py:46–58` | Raw min/max margin adalah skor preferensi dan target calibration cuma nonempty gold. **CONFIRMED, tinggi**. Bias panjang **HYPOTHESIS**. | Gate belum berpengaruh pada zero coverage. Penting setelah proposals tersedia. | Grouped Dev calibration untuk kandidat benar dan evidence validity. | Reliability, Brier, precision/recall, risk–coverage, stratified confidence stability. |
| R8 · Abstention policy | Fragmen masa lalu memveto fakta 2012 yang sudah match pada probe. | `pipeline.py:324–340`, `policy.py:75–187` | Override unresolved satu dokumen tanpa relevansi waktu yang explicit. **CONFIRMED, tinggi** pada fixture. | Potential false abstention di hilir R2. Pada 16 Test unresolved, klaim kandidat kosong. | Scope unresolved per kandidat yang relevan, audit tiga arah secara terpisah. | Irrelevant vs relevant negative, conflict, exact coverage, reason code parity. |
| R9 · Preprocessing | Adapter runtime hanya ID dan text. Menambahkan paragraphs mengubah 0 reason primer pada 2.878 scoped Dev. | `normalize.py:177–219, 328–355`, `benchmark.py:142–147` | Metadata extraction tidak dipertahankan di adapter. **CONFIRMED, tinggi**. Dampak besar dari metadata saja tidak terbukti. | Provenance/retrieval akan mendapat manfaat potensial. Blocker utama tetap grammar. | Passed-through exact spans dan offsets, tanpa gold. | Unicode/CRLF, paragraph mapping, frozen equivalence untuk text unchanged. |
| R10 · Data | Overlap antar split dan antar varian serta coarse annotations. | `reports/dataset_audit/PHASE_00_AUDIT.md:67–103`, `timeqa.py:211–229` | Desain corpus menyediakan paraphrase siblings dan repeated contexts. **CONFIRMED, tinggi** untuk overlap, pretraining leakage **UNKNOWN**. | Menurunkan independensi estimasi dan dapat menyesatkan training baru. | Grouped split dan unseen docs, sensitivity yang benar-benar page/context-disjoint. | Assertions fingerprint antar group, report effective sample, no Test tuning. |
| R11 · Evaluation methodology | Ablation tanpa parser selalu empty, tanpa abstention sama dengan baseline, all downstream ablations coverage nol. | `benchmark.py:169–263, 378–469`, `benchmark_metrics.py:51–84` | Bypass stage mengubah lebih dari satu gerbang dan output tidak membawa eligibility trace. **CONFIRMED, tinggi.** | Null ablation tidak mengidentifikasi dampak causal gerbang. | Shared candidate trace, intervensi satu faktor, pengukuran conditional dan end-to-end. | Per-stage denominator, branch-specific fixture, parity runtime/benchmark, paired comparison. |

R1–R3 menerangkan kegagalan utama yang diamati. R4–R11 mengidentifikasi risiko dan pengukuran yang harus dipisahkan setelah perbaikan upstream. Overlap data perlu dikelola sebagai faktor desain eksperimen. Semua relasi dan lokasi di tabel dapat ditelusuri ke modul yang dirinci pada bagian 4–15.

## 17. Temuan riset akademik dan teknis

Riset berikut ditelaah dari paper atau dokumentasi primer. Transfer ke TCA-QA di bawah merupakan penilaian desain. Ukuran dan hasil eksperimen paper tidak diklaim berlaku langsung untuk data atau perangkat TCA-QA. Host benchmark memakai Windows 11, Python 3.12.1, Core i5-10310U dan CPU runtime. Audit Phase 00 mencatat 15,72 GiB RAM OS-visible. Phase 03 mencatat sekitar 267 detik untuk 128 query/1.014 windows termasuk proses evaluasi yang dilaporkan. Anggaran itu mendukung top-k kecil dan model existing. Estimasi kebutuhan training baru masih harus diukur. [Audit hardware](dataset_audit/PHASE_00_AUDIT.md#baseline-source-and-environment) · [Build log Phase 03](../BUILD_LOG.md#phase-03--2026-11-23) · [Frozen model](PHASE_09_FROZEN.json)

| Area dan publikasi | Metode atau temuan yang relevan | Aplikasi dan praktikalitas pada TCA-QA |
|---|---|---|
| Temporal QA · *A Dataset for Answering Time-Sensitive Questions*, Wenhu Chen, Xinyi Wang, William Yang Wang (2021). [Paper](https://arxiv.org/abs/2108.06314) | Menyelaraskan fakta Wikidata yang berubah dengan Wikipedia, meminta verifikasi manusia, lalu menghasilkan pertanyaan dari anotasi. | Sumber target TimeQA dan argument untuk audit target, waktu, serta evidence terpisah. Gunakan pipeline lokal dan pertahankan batas split. |
| Temporal QA · *TORQUE: A Reading Comprehension Dataset of Temporal Ordering Questions*, Qiang Ning et al. (2020). [Paper](https://aclanthology.org/2020.emnlp-main.88/) | Pertanyaan manusia tentang urutan event dari teks pendek, termasuk hubungan yang tersirat. | Inspirasi uji before/after event-anchored, parafrasa, dan multiple-event distractor. Desain fixture murah. Pemindahan model/dataset belum diperlukan. |
| Temporal QA · *TimeBench: A Comprehensive Evaluation of Temporal Reasoning Abilities in Large Language Models*, Zheng Chu et al. (2024). [Paper](https://aclanthology.org/2024.acl-long.66/) | Memisahkan beberapa kemampuan temporal untuk evaluasi granular. | Pisahkan cue parsing, fakta, interval reasoning dan temporal QA. Gunakan taxonomy sebagai panduan test, tanpa menjalankan benchmark LLM luas pada CPU. |
| Retrieval · *The Probabilistic Relevance Framework: BM25 and Beyond*, Stephen Robertson dan Hugo Zaragoza (2009). [DOI](https://doi.org/10.1561/1500000019) | Ranking lexical dengan term saturation, frekuensi dan penyesuaian panjang unit. | Baseline praktis dan inspectable untuk paragraf/kalimat dokumen aktif. Tambahkan entity aliases dan relation clues. Rank adalah prioritas pencarian. |
| Retrieval · *Dense Passage Retrieval for Open-Domain Question Answering*, Vladimir Karpukhin et al. (2020). [Paper](https://aclanthology.org/2020.emnlp-main.550/) | Dual encoder mengurutkan passage berdasarkan kecocokan semantik. | Jika lexical miss pada parafrasa terukur, uji dense reranking lokal top-k dan cache per doc hash. Jaga scope satu dokumen. Encoder/index baru menambah footprint. |
| Entity linking · *End-to-End Neural Entity Linking*, Nikolaos Kolitsas, Octavian-Eugen Ganea, Thomas Hofmann (2018). [Paper](https://aclanthology.org/K18-1050/) | Joint mention detection dan disambiguasi entity dengan kandidat. | Gunakan prinsip mention–candidate–identity dalam inventory lokal dan reject ambiguity. Full KB linking berat dan dapat menambah sumber di luar dokumen. |
| Question decomposition · *Multi-hop Reading Comprehension through Question Decomposition and Rescoring*, Sewon Min et al. (2019). [Paper](https://aclanthology.org/P19-1613/) | Mengubah pertanyaan compositional menjadi subquestion dan menilai gabungan intermediate answer. | Dekomposisi entity, relasi, dan waktu untuk trace. Gunakan target dalam dokumen aktif. Multi-hop model baru punya biaya komputasi dan data lebih besar. |
| Semantic roles · *Deep Semantic Role Labeling: What Works and What’s Next*, Luheng He et al. (2017). [Paper](https://aclanthology.org/P17-1044/) | Pelabelan predicate–argument dengan constrained decoding, termasuk dependensi yang lebih jauh. | Gunakan prinsip argumen dan arah predicate. Label SRL masih perlu mapping ke relasi TimeQA. Tunggu bukti Dev sebelum dependensi parser/model baru. |
| Assertion extraction · *Open Language Learning for Information Extraction*, Mausam et al. (2012). [Paper](https://aclanthology.org/D12-1048.pdf) | OLLIE memperluas pola relasi dan membawa konteks seperti atribusi/condition pada hasil ekstraksi. | Simpan modality, polarity dan context bersama argumen. Port konsep ke rules Python. Implementasi OIE penuh perlu biaya integrasi dan mapping relasi. |
| Relation extraction · *DocRED: A Large-Scale Document-Level Relation Extraction Dataset*, Yuan Yao et al. (2019). [Paper](https://aclanthology.org/P19-1074/) | Relasi document-level memanfaatkan beberapa mention dan bukti lintas kalimat. | Uji retrieval beberapa konteks lokal dan link subjek lintas kalimat. Kurasi sampel kecil untuk Train/Dev dahulu. Model document-level menambah biaya anotasi dan inferensi. |
| Relation extraction · *REBEL: Relation Extraction By End-to-end Language generation*, Pere-Lluís Huguet Cabot dan Roberto Navigli (2021). [Paper](https://aclanthology.org/2021.findings-emnlp.204/) | BART menghasilkan triplet relasi untuk katalog luas. | Opsi riset jika recall aturan dan reranking tidak memadai. Triplet generatif membutuhkan grounding exact span dan attachment temporal. Jejak dan biaya CPU lebih besar. |
| Interval · *Maintaining Knowledge about Temporal Intervals*, James F. Allen (1983). [DOI](https://doi.org/10.1145/182.358434) | Mendefinisikan relasi interval dan propagasi constraint. | Engine sekarang telah memakai relasi geometris Allen. Pertahankan projection dan property tests, tambah semantics pertanyaan serta uncertainty secara terkontrol. |
| Normalisasi · *SUTime: A Library for Recognizing and Normalizing Time Expressions*, Angel X. Chang dan Christopher D. Manning (2012). [Paper](https://aclanthology.org/L12-1122.pdf) | Tagger temporal English rule-based dengan normalisasi bertahap dan konteks waktu. | Mendukung mempertahankan extraction rules dan memisahkan penemuan mention dari resolusi temporal. Java/dependency baru belum diperlukan. |
| Verification · *FEVER: a Large-scale Dataset for Fact Extraction and VERification*, James Thorne et al. (2018). [Paper](https://aclanthology.org/N18-1074/) | Pisahkan evidence retrieval, entailment/refutation/insufficiency dan pengukuran oracle. | Ukur candidate retrieval dan verification secara terpisah. Untuk TCA-QA, contradiction membutuhkan attachment waktu dan scope yang sama, di samping semantic claim. |
| Temporal contradiction · *Probing Language Models for Understanding of Temporal Expressions*, Shivin Thukral, Kunal Kukreja, Christian Kavouras (2021). [Preprint](https://arxiv.org/abs/2110.01113) | NLI probes memisahkan urutan, durasi dan magnitudo unit temporal. | Uji model entailment dengan minimal pairs waktu. Decision interval tetap deterministik. Probe ringan dapat dibuat tanpa checkpoint baru. |
| Answerability · *Know What You Don’t Know: Unanswerable Questions for SQuAD*, Pranav Rajpurkar, Robin Jia, Percy Liang (2018). [Paper](https://aclanthology.org/P18-2124/) | Unanswerable questions yang terlihat masuk akal memaksa model membedakan context yang kurang bukti. | Buat Dev negatives dengan plausible wrong-time evidence dan distractors, lalu adjudicate jawaban dan dukungan temporal. |
| Selective prediction · *Selective Classification for Deep Neural Networks*, Yonatan Geifman dan Ran El-Yaniv (2017). [Paper](https://arxiv.org/abs/1705.08500) | Reject option memungkinkan trade-off coverage dan risk, dengan prosedur memilih tingkat risiko. | Preregistrasi risk/coverage operating point di Dev dengan confidence interval dan minimum support. Tetap hitung risiko temporal yang tidak terlihat dari answerability saja. |
| Calibration · *On Calibration of Modern Neural Networks*, Chuan Guo, Geoff Pleiss, Yu Sun, Kilian Q. Weinberger (2017). [Paper](https://proceedings.mlr.press/v70/guo17a.html) | Membandingkan reliability dan temperature scaling. | Gunakan calibration sederhana bila support cukup dan score sesuai target. Raw span margin gabungan belum bisa diperlakukan sebagai probability yang telah dikalibrasi. |
| Selective QA · *Selective Question Answering under Domain Shift*, Amita Kamath, Robin Jia, Percy Liang (2020). [Paper](https://aclanthology.org/2020.acl-main.503/) | Calibrator memprediksi kesalahan QA, terutama dalam domain shift. | Gunakan label candidate correctness dan evidence quality. Score-only gold answerability tetap sebagai baseline. CPU calibrator ringan setelah data layak. |
| Risk curve · *Overcoming Common Flaws in the Evaluation of Selective Classification Systems*, Jeremias Traub et al. (2024). [Paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/047c84ec50bd8ea29349b996fc64af4b-Paper-Conference.pdf) | Membahas keterbatasan agregat selective metrics dan mengusulkan AUGRC dengan interpretasi risiko kegagalan tanpa deteksi. | Simpan curves dan risk at common coverage. Pertimbangkan AUGRC terpisah setelah normalisasi universe terdokumentasi, overhead komputasi kecil. |
| Conversational QA · *Open-Domain Question Answering Goes Conversational via Question Rewriting*, Raviteja Anantha et al. (2021). [Paper](https://aclanthology.org/2021.naacl-main.44/) | Memisahkan pertanyaan yang ditulis ulang, retrieval dan reading dengan provenance. | Adopsi rewrite slot yang terlacak untuk follow-up dalam dokumen aktif. Jalur web dan asumsi multi-document dari dataset perlu tetap di luar runtime ini. |

**Sintesis hybrid.** Arsitektur repositori sudah punya pemisahan logika interval dan kebijakan output dari MiniLM. Perannya baru terbatas karena neural scorer terletak setelah generator klaim literal. Tahap awal yang paling murah adalah deterministic candidate retrieval dan extractor semi-structured untuk memberi verifier input yang terlatih pada Train/Dev. Gunakan neural span/reranker existing untuk perluasan proposal yang dapat ditautkan. Model atau NLI baru menjadi opsi setelah recall, precision, dan biaya diketahui. Verifier symbolic tetap memvalidasi sumber, validity interval, dan konsistensi. [Desain repo](../ARCHITECTURE.md#3-module-boundaries) · [FEVER](https://aclanthology.org/N18-1074/) · [DocRED](https://aclanthology.org/P19-1074/)

## 18. Perbaikan arsitektur yang direkomendasikan

```mermaid
flowchart TD
    A["Dataset selector atau upload adapter"] --> D["ActiveDocument: ID, hash, text, offsets"]
    H["History untuk resolusi referensi"] --> Q["Resolver: entity, intent, relation, query time"]
    D --> Q
    D --> I["Index paragraf dan kalimat lokal"]
    Q --> R["Retrieval dan kandidat top-k"]
    I --> R
    R --> F["Fact hypotheses dan temporal attachment"]
    F --> P["Grounding: span, role, polarity, provenance"]
    P --> T["Interval engine dan consistency verifier"]
    T --> C["Optional Dev-calibrated veto"]
    C --> Z["ANSWER atau ABSTAIN dengan bukti dan reason"]
    Q --> U["Trace per tahap"]
    R --> U
    P --> U
    T --> U
    Z --> U
```

### Alternatif yang dipertimbangkan

| Alternatif | Kelebihan yang diharapkan | Biaya dan batas | Keputusan audit |
|---|---|---|---|
| Tambah daftar regex umum saja | Transparan, cepat, tidak ada dependency. | Rule interactions, maintenance, dan variasi bahasa. Pengulangan grammar pada verifier tetap membatasi scaling. | Gunakan sebagai fast path atau baseline terukur. |
| Alias/title lokal + resolver intent dan relation lexicon | CPU murah, scope dapat diaudit dan mempertahankan offset. | Entity ambigu dan paraphrase di luar lexicon memerlukan ranking atau abstention. | Pilihan pertama, tambah classifier kecil hanya bila Dev membutuhkannya. |
| Lexical retrieval + structured rule extractor + optional MiniLM top-k | Memisahkan recall candidate dan ketepatan evidence. Bisa menggunakan model dan tokenizer yang sudah tersedia. | Parameter k dan segmentation perlu Dev, noise dan dependency attachment perlu label. | Pilihan utama. Measure at fixed budget dan protect hard gate. |
| Dense retrieval atau compact cross-encoder | Memperluas lexical paraphrases dan ranking kandidat semantik. | Model, dependency, compute, dan calibration baru. Score semantik belum mengesahkan span/time. | Pilot bersyarat jika recall lexical mencapai plateau yang terdokumentasi. |
| Generative relation extractor atau LLM end-to-end | Triplet dan paraphrase lebih fleksibel. | Grounding offset, modality, missing time, reproducibility, privacy dan resource. | Opsi eksperimen lanjutan dengan corpus dan reviewer yang disetujui. |

### Perubahan kode yang diusulkan

Path berikut adalah lokasi tanggung jawab yang disarankan. Modul baru dapat disesuaikan setelah review internal contracts. Dependency tambahan hanya masuk setelah bukti kebutuhan dan persetujuan.

| Change | Masalah, pendekatan, dan modul | Dependency dan compute | Manfaat, batas dan risiko | Tes dan acceptance |
|---|---|---|---|---|
| A · Telemetry dan adapter | `pipeline.py` dan `benchmark.py` menghasilkan per-stage trace. Adapter membawa offsets paragraf/title yang publik dan memisahkan gold evaluator. | Python stdlib, counters dan compact JSONL. Trace default off atau bounded. | Observability lintas metode. Ukuran log dan data sensitif unggahan perlu pengendalian. | Fixture audit per-stage, parity no-trace/trace, schema, tidak ada gold dalam request. Stage sums dapat direkonsiliasi. |
| B · Scope resolver | Buat modul `question_scope` dengan typed entity/intent/relation/time hypotheses, exact alias lokal, dan disambiguasi yang bisa abstain. Pindahkan selection cue sehingga parser menemukan beberapa mention sebelum attachment. | Stdlib dan katalog kecil Train/Dev. Model klasifikasi kecil opsional sesudah profiling. | Menaikkan recall parafrasa dan relasi. Alias collision dan arah relasi salah dapat menambah unsupported facts. | Exact subject/relation/direction, known/unknown relation, fronted time, pronoun ambiguity, unguided quest. Lebih banyak correct scoped cases pada Dev holdout dengan precision floor disepakati. |
| C · Retrieval dan candidate generation | Tambahkan segmenter yang mempertahankan offset Unicode dan mapping ke sumber, dan ranker dalam dokumen aktif. Opsional MiniLM top-k sebelum claim gate, bukan hanya setelahnya. | Stdlib lexical/BM25-style ranking dan model lokal existing. Batas window, k, dan waktu proses. | Lebih banyak evidence yang bisa diuji. Rank tinggi belum mengesahkan entailment. | Exact offsets, retrieval recall@k pada gold paragraph/span, parity CPU, adversarial same-name/distractors, 0 cross-document leakage. |
| D · Temporal facts dan grounding | Perluas `verification/evidence.py` dengan hypothesis/link types per argumen dan cue, negation/attribution, validity/observed time, exact proof, confidence provenance. Pisahkan validator offset dan extractor. | Typed dataclass dan stdlib pada tahap awal. Parser/SRL opsional sesudah audit. | Menghilangkan batas onset sambil menjaga provenance. Salah attach timestamp atau relation membuka false facts. | Labeled fact P/R, attribution/negation, alias/coref terkendali, cue attachment span, unknown end vs explicit open. Semua citation menunjuk dokumen ID/hash aktif. |
| E · Temporal reasoning | Pertahankan `temporal/intervals.py`. Uji proposal typed query intent, finite guarantees, dan union untuk exact identity. Terapkan hanya semantics yang disepakati. | Deterministik CPU. Sorting intervals O(m log m) jika union perlu. | Membantu partial/cutoff dan multi-assertion evidence. Gap tersembunyi atau mixed precision berisiko melebihkan jawaban. | Boundary, gap, same-value union, approximate, range reversal, `MEETS`, event anchors. Seluruh 58 interval tests dan safety fixtures tetap lulus. |
| F · Consistency | Perkuat `verification/consistency.py` dengan dedup provenance, object identity, role qualifiers dan review registry. Bandingkan relevant pairs saja. | Registry kecil yang direview. Indeks interval hanya jika m besar. | Menghindari conflict palsu dari variasi alias dan valid succession. Aturan eksklusif terlalu umum berisiko memblokir jawaban benar. | Exclusive overlaps, overlapping multi-value, same-object aliases, date granularity, relevant unresolved. Conflict memerlukan evidence review dan guaranteed overlap. |
| G · Calibration dan policy | `answerability/evaluation.py` dan `policy.py` memakai Dev document-group, kandidat yang sudah eligible, label correctness dan support terpisah. Revisi fragmen veto berdasarkan temporal relevance yang terbukti. | Ukuran awal calibration kecil. Baseline ranking dan empirical reliability bisa stdlib. Logistic/isotonic opsional bila cukup label. | Abstain terarah pada risiko nyata. Sample size, drift dan optimisme Dev perlu interval/reporting yang dipisah. | Freeze threshold sebelum holdout, strict error gates, calibration variance, negative competence, margin comparison. Operating point preregistered pada Dev. |
| H · Bounded qualification | Jika disetujui, extend response mapper dan schema versioning untuk subset terjamin yang eksplisit. | Rules saja, latensi rendah. Butuh adjudication label subset. | Bisa mengungkap fakta parsial aman. Pengguna dapat membaca subset sebagai cakupan penuh. | Qualified citation offsets/subwindow, tests no extrapolation, overlap/identity, exact wording dan metric partial terpisah. |
| I · Benchmark integrity | Revisi evaluator untuk hash/provenance semua input freeze via kustodian, stage denominators, auto/manual/oracle tracks, paired uncertainty, dan reproducible ablations dari candidate trace. | Stdlib dan compute dari cohort yang telah ditentukan. Cache scores by document/version/seed. | Mengurangi confounding dan memberi measured impact. Oracle source IDs/labels raw tidak boleh bocor ke runtime. | Freeze rejection, grouping hash guards, parity benchmark/CLI, hand-calculated metrics, report deterministic archive dan label isolated. |
| J · Multi-turn dan akses dokumen | Tambahkan conversation wrapper, dataset selector, TXT lalu PDF/DOCX adapters, dan Streamlit setelah core gate. Notebook master memanggil modul yang sama dan membaca artefak versi. | UI/package parser baru memerlukan persetujuan. Ingestion dipisah. OCR diukur dan diprioritaskan terpisah. | Follow-up dan demo dua mode. Risiko stale state, upload text error, cached cross-document evidence. | Active doc hash per session, clear references saat switch, explicit history resolution, page/paragraph mapping, session isolation, no citation outside active doc. |

### Kesiapan integrasi dua mode

**Dataset-Based QA.** Mulai dari selector yang mengambil dokumen kanonik, exact text dan provenance saja. Pisahkan *view* percakapan dari evaluator dan storage label. Gunakan data yang diizinkan untuk demonstrasi, misalnya dokumen buatan atau Dev. Engine melihat kontrak yang sama seperti Custom Document QA.

**Custom Document QA.** TXT UTF-8 dapat masuk melalui kontrak saat ini. PDF perlu ekstraksi text plus page/offset map dan penanganan layout/scans. DOCX perlu aturan paragraf/table dan offset mapping. Pastikan evidence bisa dilacak dari versi text yang ditampilkan ke unit sumber. Ukuran/format dan keamanan parser termasuk acceptance test adapter.

**Conversation wrapper.** Simpan session ID, active document ID/hash, turn ID, state resolusi yang sumbernya diketahui, dan confidence/ambiguity. Bangun standalone question atau scope patch dari history yang relevan. Bukti untuk setiap keputusan berasal dari engine pada dokumen aktif. Jika dua antecedent masuk akal, minta klarifikasi atau abstain dengan reason. Switching dokumen mengosongkan references, latest answer-derived state, dan cache index/QA untuk namespace lama. Uji dua sesi, dua dokumen, multi-turn time shift, referensi tanpa antecedent, dan stale source hash. Gunakan `st.session_state` sebagai state UI per sesi dengan isolation di wrapper/service. `st.file_uploader` adalah jalur input. Implementasi parsing dan provenance tetap menjadi tugas adapter. [QReCC](https://aclanthology.org/2021.naacl-main.44/) · [Streamlit Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state) · [Streamlit file uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader)

## 19. Roadmap remediasi prioritas

```mermaid
flowchart LR
    A["09.1 Audit dan laporan"] --> B["09.2 Trace, scope, evidence dan attachment"]
    B --> C["09.3 Semantics waktu dan consistency"]
    C --> D["09.4 Calibration dan decision policy Dev"]
    D --> E["09.5 Freeze, re-evaluation dan ablations"]
    E --> F["Gate kualitas engine"]
    F --> G["Milestone produk: multi-turn + dua mode"]
```

| Prioritas dan fase | Tujuan dan tugas utama | Dependensi | Deliverable dan pengujian | Acceptance dan Definition of Done |
|---|---|---|---|---|
| P0 · 09.1, audit | Reproduksi hasil, membaca alur aktual, menyusun root causes, riset dan roadmap. | Artefak Phase 00, 03, 07–10, test suite lokal. | Laporan ini. Recompute metrik dari predictions, cek hashes, replay Dev, probe synthetic, 215 tes existing. | Temuan dapat ditelusuri dan scope audit dipenuhi. Laporan menjadi bahan persetujuan fase berikut. |
| P0 · 09.2a, diagnosis terinstrumentasi | Tetapkan typed stage trace/denominator, pipeline/CLI parity, grouped Dev slices, dan label annotation guide untuk scope/source/time. | Persetujuan owner. Baseline Dev disimpan. | Trace API/runner pengukuran, data card, negative taxonomy, fixed Dev IDs; unit tests adapter, schema, rekonsiliasi alasan/missing. | Semua tahap terhitung atau punya alasan skip. Gold berada di evaluator. Existing outputs tidak berubah ketika trace dimatikan. |
| P0 · 09.2b, scope dan evidence extraction | Perluas relation/alias resolution, time cue selection, segment-aware lexical retrieval, dan assertion extraction. Ukur nilai tambah existing MiniLM top-k sebagai proposal. | 09.2a; label scope, relation-argument, evidence unit dan attachment di Train/Dev. | Resolver dan retrieval adapter, internal fact hypotheses, Dev comparison per relation/wording, exact offset audit; integration tests zero-claim path, aliases, multi-cue dan polarity. | Correct scope, candidate recall dan verified assertion recall meningkat pada grouped Dev report terhadap baseline yang sama. Falsely supported facts dijaga di bawah batas yang disetujui. Ada nonzero supported QA pada beberapa group, seluruh jawaban bersitasi. |
| P1 · 09.3, reasoning dan verification | Pertahankan engine. Uji scope/cardinality per relasi, proof of overlap, query quantification, explicit open/unknown dan union hanya jika dibenarkan. Audit relevance fragmen dan duplicate claims. | 09.2b; kandidat kuat dan temporal/consistency labels independen di Dev. | Unit/property tests dan ablation atas kandidat yang sama, migration plan bila contract berubah. | Semua boundary dan negatif safety pass. Distinguish succession, companion roles, overlap conflicts dan case yang tidak dapat diputuskan. Perubahan casing/union/partial diterima owner setelah bukti. |
| P1 · 09.4, calibration dan abstention | Kumpulkan Dev document-group calibration serta reporting, bandingkan fitur/Pipeline confidence, tetapkan selective risk operating point dan reason taxonomy. | Enough grounded candidates/negatives dari 09.2–09.3. | Frozen Dev config, calibration plots/bins, confidence intervals, daftar agreement untuk dukungan parsial. Tests score disjointness, stability, veto precedence dan uncertainty. | Ambang dan evaluand jelas. Recall negatif, correctness dan risk–coverage dinilai dari kelompok Dev terpisah. Hard safety gate tetap aktif. |
| P1 · 09.5, re-evaluation | Jalankan frozen comparison dan ablation yang dapat diinterpretasi pada dokumen baru, plus targeted controls. Simpan Phase 09 historis. | 09.4, frozen manifest, independently held-out corpus dan owner target. | Hashes, predictions dengan stage telemetry, subgroup/paired report, latency dan resource; repeatability tests dan evaluator gold isolation audit. | Nonzero coverage dengan margin yang bermakna serta memenuhi target minimum coverage dan maximum risk yang didaftarkan sebelumnya. Tidak ada critical failure pada safety suite. Product readiness didasarkan pada evidence validity dan quality bersama-sama. |
| P2 · Integrasi produk percakapan, milestone lanjutan | Tambah conversation wrapper, master notebook, TimeQA selector dan TXT; lalu PDF/DOCX dan Streamlit. | Gate engine 09.5 lolos dan izin UI/dependency. Masing-masing adapter punya provenance scheme. | Mode parity, session/doc switching tests, conversational rewrite examples, smoke dan demo notebook dari kontrak yang sama. | Dokumen aktif konsisten, citation lintas dokumen terblokir, history hanya memperjelas pertanyaan, dan kedua mode memakai engine yang sama. |

Urutan ini menggunakan telemetry sebelum mengubah perilaku dan membangun kandidat sebelum menilai dampak interval/consistency serta calibration. Test kontrak dan sintetik dapat dikembangkan paralel setelah persetujuan. Mengembangkan UI sebelum pengukuran coverage/risk engine akan menempatkan interface di depan blocker teknis utama. Roadmap ini adalah usulan. Catatan Phase 10 historis tetap merupakan handoff riset. [Status](../STATUS.md) · [Definition of Done](../DEFINITION_OF_DONE.md)

## 20. Strategi pengujian dan acceptance criteria

| Gate | Pengujian yang diperlukan | Kriteria keputusan |
|---|---|---|
| Scope | Alias/initials, appositive subject, nama bertahun, pertanyaan natural, before/after, polysemy, unrecognized relation, entity atau role ambigu. Metric entity/span, relation/direction, joint accuracy, coverage bersyarat dan false scope. | Dev-only protocol mencatat baseline serta count. Usulan peningkatan joint correct scope pada group terpisah harus disertai precision floor yang ditetapkan sebelum run. |
| Candidate retrieval dan fact assembly | Annotated unit recall@k, exact offset precision, semantic role entailed, attachment time, evidence across sentences, wrong subject/role, negative/hedged/attributed, unrelated date, zero/all-delayed proposals. | Strata relasi/waktu yang telah didefinisikan meningkat. Setiap verified fact menautkan subject–relation–object dan valid time ke versi dokumen aktif. Kinerja diukur pada anggaran k/windows/latency CPU yang sama. |
| Temporal dan consistency | Boundary closed/open/unknown, leap day/coarse precision, disjoint, touching, conservative union/gaps, legitimate changes, multi-valued/equal ID, reviewed conflicts, relevant unresolved. Tambah randomized interval invariants yang deterministik. | Seluruh regression tests dan hand-adjudicated safety suites lulus. Unsupported extension, false conflict pada legal succession, dan silent contradiction merupakan blocker. |
| Decision dan calibration | Synthetic candidate eligibility, verified/partial/ambiguous/conflicting/unsupported, asymmetric costs, negative recall, grouped rank/calibration checks, margin parity CLI/API/benchmark. | Risk–coverage dari target dan held-out blocks yang didefinisikan. Threshold dan acceptance margin dibekukan via Dev. Ukur conditional risk pada calon yang eligible dan end-to-end false accept pada seluruh request. |
| Leakage dan reproduce | Hash freeze dan canonical source, duplicate/raw ID/group membership, provenance, model revision, deterministic rerun dan oracle separation. | Split baru group-disjoint sebelum digunakan. Seluruh field gold dilarang di runtime. Metrik agregat dapat direkonstruksi dari trace/labels yang dilindungi. |
| Product dan unseen docs | Untested user-like documents dengan explicit evidence, natural questions, missing/conflicting time dan multi-turn setelah core gate. Measure coverage/risk, answer set EM dan latency, dua sesi dan switch. | Laporan unseen-doc terpisah tersedia dengan group/document counts. Satu jawaban bersumber ketika sah dan abstention jelas ketika gagal. Semua keputusan memiliki auditable trace. |

**Pendaftaran target.** Target kuantitatif minimum coverage, batas risiko, jumlah group/negatives, dan resource budget wajib disepakati dari Train/Dev sebelum 09.5. Angka Phase 09 tetap sebagai baseline diagnosis. Tetapkan juga toleransi drift parser dari Dev cue baseline, dan latency p50/p95 pada CPU yang sama, setelah mengukur pilot. Laporkan point estimate bersama uncertainty pada unit page/document. Peningkatan coverage yang datang dari jawaban tanpa bukti tidak memenuhi kriteria. Jangan pilih threshold sesudah label holdout dibaca. [PRD success criteria](../PRD.md#9-success-criteria) · [Evaluation plan](../EVALUATION_PLAN.md) · [Product DoD](../DEFINITION_OF_DONE.md#3-product-level-dod)

**Definition of Done lintas fase.** Untuk tiap fase, catat scope/owner review, test yang relevan dan hasil, fmt/lint, artifact/checksum/seed, config version, split provenance, dan perubahan docs/contracts bila disetujui. Repo punya 215 tes lulus sebagai baseline. Kritis: kalimat/tanggal palsu, sumber salah, temporal extension, conflict palsu sistematis, Test tuning, dan abstention tanpa alasan menghentikan acceptance. Phase 09.1 menggunakan unit tests existing. Freeze lama dan Test tetap dalam keadaan awal. [Definition of Done](../DEFINITION_OF_DONE.md)

## 21. Risiko, keterbatasan, dan pertanyaan terbuka

- **UNKNOWN, akar per-instance di Test.** Artefak Test memberi primary/final reason, gold answer set dan model margin, tanpa segment onset counters, subject standalone, query window per baris, OOD subtype, atau exact time attachment. Test tidak dijalankan kembali pada implementasi eksperimen. Audit tidak mengukur kontribusi numerik tiap perubahan yang diusulkan.
- **CONFIRMED, inferensi statistik terbatas.** Sample neural kecil dan berkorelasi antardifficulty. Empat keluaran Temporal QA dan tiga negatif calibration Dev tidak cukup untuk kesimpulan risk atau threshold yang stabil. Hasil synthetic terbatas pada kasus yang disiapkan. Dokumentasikan uncertainty dan bias sampling.
- **HYPOTHESIS, biaya dan recall.** Alias/lexical retrieval dan extractor semi-structured dapat memulihkan fakta tanpa model baru. Ukur retrieval misses, precision loss, latency dan footprint CPU di Dev sebelum menambah model. Training model baru mungkin memerlukan compute yang belum dialokasikan.
- **UNKNOWN, definisi target baru.** Owner perlu menetapkan kontrol precedence untuk pertanyaan meminta semua nilai, anytime vs throughout, evidence dengan waktu approximate, serta apakah tugas bisa memberi qualified answer. Pertanyaan multi-turn dengan temporal referent dan tanpa date memerlukan kontrak yang terukur, termasuk kondisi klarifikasi.
- **INFERRED, annotation–text tension.** Answer target dan raw intervals dapat mendukung scoring benchmark saat exact quotation waktu penuh tidak tersedia. Short/ambiguous bounds dan pad negatives memerlukan adjudication. Laporkan QA EM bersama annotation independent support agar keberhasilan fungsi dapat diinterpretasi.
- **INFERRED, kebocoran operasional mode produk.** UI rerun, doc changes dan cache dapat memakai turn di luar active document bila state boundary tidak dirancang. Uji namespace dan active source hash sebelum demo lintas dokumen. Tentukan privacy/retention unggahan dari kebutuhan produk.
- **UNKNOWN, kontrol versi penuh.** Working tree belum punya commit historis. Exact current snapshot dan Phase 09 fingerprints diverifikasi. Relasi historis sebelum fingerprint tidak mempunyai bukti berupa Git diffs.

## 22. Rekomendasi akhir engineering

1. **Mulai 09.2 dengan stage instrumentation dan baseline Dev teranotasi.** Pisahkan entity, relation, time selection, candidate retrieval, fact/link dan gate release. Ini membuat perubahan pertama bisa diuji per tahap.
2. **Perluas scope dan assertion extraction dengan hybrid minimal.** Gunakan resolver typed dan alias lokal, lexical retrieval yang mempertahankan offset, structured assertion hypotheses, dan MiniLM existing hanya bila ia menambah proposal yang dapat dibuktikan. Pertahankan temporal model, exact source citation, dan strict evidence gate sebagai invariant.
3. **Ukur ulang dari Dev hingga held-out baru.** Pilih threshold dari data eligible di Dev, bedakan per-stage QA quality dari calibration dan conflict reliability, dan jalankan benchmark baru dengan konfigurasi beku sesudah target disetujui. Antarmuka percakapan menyusul setelah gate kualitas engine terpenuhi.

Audit ini memberikan landasan untuk persetujuan 09.2. Material perubahan semantics, dependencies/model, schema dan produk pada bagian 18–20 adalah proposal. Implementasinya belum dimulai.

## 23. Referensi dan sumber riset

### Sumber primer eksternal

- Temporal QA dan ekstraksi: [Chen, Wang dan Wang 2021, TimeQA](https://arxiv.org/abs/2108.06314), [Ning et al. 2020, TORQUE](https://aclanthology.org/2020.emnlp-main.88/), [Chu et al. 2024, TimeBench](https://aclanthology.org/2024.acl-long.66/), [Chang dan Manning 2012, SUTime](https://aclanthology.org/L12-1122/).
- Retrieval dan scope: [Robertson dan Zaragoza 2009, BM25](https://doi.org/10.1561/1500000019), [Karpukhin et al. 2020, DPR](https://aclanthology.org/2020.emnlp-main.550/), [Kolitsas, Ganea dan Hofmann 2018, entity linking](https://aclanthology.org/K18-1050/), [Min et al. 2019, question decomposition](https://aclanthology.org/P19-1613/).
- Assertions: [He et al. 2017, SRL](https://aclanthology.org/P17-1044/), [Mausam et al. 2012, OLLIE](https://aclanthology.org/D12-1048.pdf), [Yao et al. 2019, DocRED](https://aclanthology.org/P19-1074/), [Huguet Cabot dan Navigli 2021, REBEL](https://aclanthology.org/2021.findings-emnlp.204/).
- Reasoning dan consistency: [Allen 1983, interval relations](https://doi.org/10.1145/182.358434), [Thorne et al. 2018, FEVER](https://aclanthology.org/N18-1074/), [Thukral, Kukreja dan Kavouras 2021, temporal NLI probes](https://arxiv.org/abs/2110.01113).
- Confidence: [Rajpurkar, Jia dan Liang 2018, SQuAD 2.0](https://aclanthology.org/P18-2124/), [Geifman dan El-Yaniv 2017, selective classification](https://arxiv.org/abs/1705.08500), [Guo et al. 2017, calibration](https://proceedings.mlr.press/v70/guo17a.html), [Kamath, Jia dan Liang 2020, selective QA](https://aclanthology.org/2020.acl-main.503/), [Traub et al. 2024, AUGRC](https://proceedings.neurips.cc/paper_files/paper/2024/file/047c84ec50bd8ea29349b996fc64af4b-Paper-Conference.pdf).
- Integrasi: [Anantha et al. 2021, QReCC](https://aclanthology.org/2021.naacl-main.44/), [model card MiniLM deepset, revisi lokal](https://huggingface.co/deepset/minilm-uncased-squad2/tree/934656cdda79824eabf503ed56e15c01ddbdbe3f), [docs Streamlit Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), [docs Streamlit upload](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader).

### Sumber dan verifikasi lokal

- Dokumen desain: [AGENTS](../AGENTS.md), [knowledge](../TCA_QA_KNOWLEDGE.md), [PRD](../PRD.md), [architecture](../ARCHITECTURE.md), [roadmap](../IMPLEMENTATION_ROADMAP.md), [data contracts](../DATA_CONTRACTS.md), [evaluation plan](../EVALUATION_PLAN.md), [decision log](../DECISIONS.md), [status](../STATUS.md), [Definition of Done](../DEFINITION_OF_DONE.md).
- Baseline dan fase: [Audit Phase 00](dataset_audit/PHASE_00_AUDIT.md), [Phase 07](../phases/PHASE_07_ANSWERABILITY_ABSTENTION.md), [Phase 08](../phases/PHASE_08_END_TO_END_INTEGRATION.md), [Phase 09](../phases/PHASE_09_EVALUATION_AND_REPORTING.md), [Build log](../BUILD_LOG.md).
- Artefak: [Frozen Phase 09](PHASE_09_FROZEN.json), [Phase 09 report](PHASE_09_EVALUATION.md), [metrics](../data/processed/benchmark-phase09/metrics.json), [predictions](../data/processed/benchmark-phase09/predictions.jsonl), [synthetic labels](../data/processed/benchmark-phase09/synthetic.json), [calibration Phase 07](../data/processed/answerability-phase07.json), [Dev baseline scores](../data/processed/baseline-phase03/predictions.jsonl), [validasi normalisasi](../data/processed/timeqa-v1/validation_report.json).

Perintah audit Git adalah `git status --short --branch`, `git branch --show-current`, `git log -8 --oneline`, `git diff --stat` dan `git diff --cached --stat`. Perintah unit tests adalah `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q`. Cek cakupan per tahap dan artefak dapat direproduksi dengan potongan read-only di bagian 5 dan 7.
