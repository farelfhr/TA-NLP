# Pipeline Aplikasi Graf Pengetahuan Temporal

Aplikasi membaca satu artikel berbahasa Inggris, mengekstrak fakta yang memiliki waktu dan bukti, lalu menyajikannya sebagai graf interaktif. Tugas NLP utamanya adalah **Temporal Relation Extraction**. Satu fakta menyatakan hubungan antara **subjek** dan **objek**, disertai jenis relasi, waktu, dan kutipan yang mendukungnya.

## 1. Alur baseline berbasis aturan

```text
Pilih artikel TimeQA atau masukkan teks sendiri
  → Muat dokumen, nama subjek, dan posisi paragraf
  → Pecah dokumen menjadi kalimat atau klausa
  → Temukan kandidat fakta dengan aturan relasi
  → Kaitkan ekspresi waktu dan normalisasi tanggal
  → Simpan fakta dan kutipan dalam graf JSON
  → Tampilkan graf, filter tahun, dan panel bukti
```

### 1. Pemilihan sumber

Pengguna memilih artikel dari **Katalog TimeQA** atau memilih **Teks sendiri** dan memasukkan nama subjek beserta artikel. Jika ketiga file resmi TimeQA tersedia secara lokal, katalog memuat **4.931 artikel unik** berdasarkan ID halaman. UI meminta teks lengkap setelah artikel dipilih. Saat pengguna menekan **Bangun graf**, permintaan `POST /api/graph` mengirim ID artikel atau teks dan nama subjek ke server. [Loader TimeQA](../src/tcaqa/data/graph_documents.py) · [API graf](../src/tcaqa/graph_web.py)

### 2. Persiapan teks

Server menyiapkan ID dokumen, teks, dan nama subjek. Untuk TimeQA, subjek berasal dari judul dan paragraf disusun sesuai urutan sumber. Ekstraktor memecah paragraf menjadi kalimat sambil mempertahankan offset karakter terhadap teks dokumen. Offset ini dipakai lagi saat graf menampilkan kutipan. [Segmentasi teks](../src/tcaqa/graph.py)

### 3. Ekstraksi fakta berbasis aturan

Ekstraktor mencocokkan nama subjek, frasa relasi, dan kandidat objek lewat *regular expressions*. Contohnya, `played for` menjadi kandidat `P54` untuk keanggotaan tim olahraga. Baseline menyediakan pola untuk jabatan (`P39`), tim olahraga (`P54`), pemberi kerja (`P108`), pendidikan (`P69`), dan penghargaan (`P166`). Ada aturan terbatas untuk merujuk `he` atau `she` ke pengantar subjek dalam paragraf yang sama. [Aturan ekstraksi](../src/tcaqa/graph.py)

### 4. Pengaitan dan normalisasi waktu

Untuk kandidat yang cocok, baseline mencari satu ekspresi waktu yang terikat ke klausa. Ekspresi seperti `from 1993 to 2001` dinormalisasi sebagai rentang `1993`–`2001` dengan presisi tahun. Satu kalimat bisa menghasilkan beberapa fakta jika setiap klausa yang didukung aturan punya periode sendiri. Klausa dengan waktu ambigu atau batas yang belum bisa dinormalisasi dilewati. [Parser temporal](../src/tcaqa/temporal/parser.py) · [Pengaitan waktu ke klausa](../src/tcaqa/graph.py)

### 5. Pembentukan graf dan penyimpanan bukti

Subjek dan objek menjadi **node**. Relasi di antara keduanya menjadi **edge** yang membawa tipe relasi, waktu (`valid_time`), dan kutipan sumber (`evidence_spans`). Kutipan memuat ID dokumen dan batas posisi karakter. Kutipan tambahan bisa mendukung edge yang sama, sedangkan fakta dengan periode berbeda disimpan sebagai edge tersendiri. Jika ekstraktor tidak menemukan fakta yang memenuhi aturannya, server mengembalikan status `NO_SUPPORTED_TEMPORAL_FACTS`. [Pembentukan graf JSON](../src/tcaqa/graph.py)

### 6. Tampilan dan interaksi

UI menggambar relasi dan menampilkan riwayat fakta. Saat pengguna memasukkan tahun, UI menyaring relasi yang tercakup oleh label waktu dari server. Saat relasi diklik, panel bukti menampilkan kutipan asli dan menyorot ekspresi waktu jika tersedia di kutipan. [Kode UI](../src/tcaqa/web_assets/app.js)

Pada artikel **Richard Court**, graf saat ini menghasilkan dua relasi `position held`:

| Subjek | Objek | Periode dalam artikel |
|---|---|---|
| Richard Court | Premier of Western Australia | 1993–2001 |
| Richard Court | Australian Ambassador to Japan | 2017–2020 |

Filter **1997** menampilkan jabatan Premier. Filter **2018** menampilkan jabatan Ambassador. Pengguna bisa membuka kutipan untuk masing-masing relasi. [Panduan menjalankan demo](../README.md#explore-the-graph-in-a-browser)

## 2. Alur hibrida dengan NER dan MiniLM

Jalur hibrida tersedia melalui CLI, aplikasi web, dan evaluator Dev. Aplikasi memakai kembali komponen MiniLM dari prototipe QA untuk memilih potongan jawaban. `--minilm-model-dir` mengaktifkan MiniLM. Tambahkan `--ner-model-dir` untuk mengaktifkan NER. Jalur hibrida awal menangani jabatan, tim olahraga, pemberi kerja, dan pendidikan. [Pemuat model](../src/tcaqa/graph_models.py) · [Ekstraktor hibrida](../src/tcaqa/graph_hybrid.py) · [Cara menjalankan](../README.md#run-the-hybrid-graph)

```text
Artikel dan subjek
  → Potongan teks dengan offset sumber
  → Pilih kandidat klausa dari petunjuk subjek, relasi, dan waktu
  → NER memprioritaskan potongan dengan entitas yang relevan
  → MiniLM mengambil kandidat objek per relasi dan per potongan
  → Periksa hubungan subjek–relasi–objek dan kaitkan waktunya
  → Gabungkan fakta duplikat serta simpan kutipan sumber
  → Graf JSON, filter tahun, dan panel bukti
```

1. **Temukan dan prioritaskan kandidat.** Aturan memilih klausa yang mengaitkan subjek, frasa relasi, dan periode eksplisit. NER memprioritaskan potongan yang objeknya memuat entitas dengan tipe sesuai, seperti organisasi untuk tim olahraga. Potongan tanpa label NER tetap bisa dipilih, misalnya jika objek jabatan berupa kata `archivist`. Secara default, MiniLM memeriksa hingga delapan potongan per tipe relasi dalam satu artikel.
2. **Ambil objek relasi.** Sistem membuat pertanyaan internal seperti *Which team did Mira play for?* lalu meminta MiniLM memilih satu potongan jawaban untuk setiap pasangan relasi dan konteks. Jika dua periode tim disebut pada dua potongan, keduanya diperiksa agar satu artikel bisa menghasilkan beberapa fakta.
3. **Periksa dukungan dan kaitkan waktu.** Offset jawaban dikembalikan ke posisi dalam artikel. Kandidat harus cocok dengan objek yang didukung klausa dan periodenya. Untuk pola `served as … and as …`, sistem memeriksa setiap jabatan dalam potongan terpisah dengan tetap menyimpan kalimat sumber dan kutipan yang menjelaskan subjek. Aturan juga dapat melengkapi nama jabatan dari potongan yang sama saat MiniLM memilih bagian awalnya dan sisanya terhubung melalui `of` atau `for`.
4. **Terbitkan graf.** Fakta yang lolos pemeriksaan menjadi node dan edge dengan periode dan kutipan. UI menerima graf melalui API yang sama dan menampilkan mode ekstraksi pada panel dokumen.

## 3. Evaluasi

Saat membangun graf, ekstraktor menerima teks dan nama subjek. Evaluator memakai anotasi TimeQA untuk mengukur kecocokan fakta, batas waktu, tipe relasi, dan posisi kutipan. Pada pengujian 748 artikel Dev, baseline aturan, MiniLM, dan NER + MiniLM menghasilkan tiga fakta yang sama pada dua artikel. Penyaringan awal hanya menemukan tiga potongan yang memenuhi pola, sehingga NER belum menambah cakupan pada pengujian ini. Prioritas pengembangan berikutnya adalah memperluas pemilihan konteks yang didukung sumber, termasuk cara merujuk subjek dan ragam frasa relasi. [Evaluator Dev](../src/tcaqa/graph_evaluation.py) · [Perbandingan hasil](../BUILD_LOG.md#hybrid-graph-extraction-on-dev--2026-11-26)
