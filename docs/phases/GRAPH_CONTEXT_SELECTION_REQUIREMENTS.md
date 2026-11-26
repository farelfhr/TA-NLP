# Requirement Tahap Berikutnya — Pemilihan Konteks Graf Temporal

- **Status** Usulan untuk tahap pengembangan berikutnya.
- **Tanggal** 26 November 2026.
- **Ruang lingkup** Satu artikel TimeQA berbahasa Inggris dengan subjek utama yang berasal dari judul atau masukan pengguna.

## Tujuan

Berikan MiniLM lebih banyak potongan artikel yang benar-benar memuat fakta relevan, lalu ukur berapa banyak fakta dan periode yang berhasil masuk ke graf dengan bukti yang tepat. Mulai dari jabatan (`P39`), tim olahraga (`P54`), pemberi kerja (`P108`), dan pendidikan (`P69`). Empat relasi ini sudah memiliki jalur ekstraksi neural di repo.

Pada Dev, aturan, MiniLM, dan NER + MiniLM sama-sama menghasilkan tiga relasi pada 2 dari 748 artikel. Dua dari 2.603 fakta referensi cocok dan satu dari 2.913 fakta temporal cocok persis. Penyaringan awal hanya meloloskan tiga konteks, sehingga model hampir tidak punya kesempatan untuk menemukan fakta tambahan. [Pipeline aplikasi](../PIPELINE_APLIKASI.md) · [Hasil pilot](../../BUILD_LOG.md#hybrid-graph-extraction-on-dev--2026-11-26)

## Alur yang harus didukung

```text
Judul, teks, dan paragraf artikel dengan offset asli
  → Usulkan konteks dari petunjuk entitas, rujukan subjek, dan frasa relasi
  → Urutkan kandidat dan pilih sesuai anggaran konteks per relasi
  → MiniLM mengusulkan objek dari setiap konteks terpilih
  → Periksa subjek, relasi, objek, periode, serta kutipan pendukung
  → Bentuk graf JSON dan tampilkan di UI
```

### 1. Pemilihan kandidat

- Pelajari variasi frasa relasi dan susunan tanggal dari contoh Train. Prioritaskan frasa yang sering muncul dan benar-benar mendukung empat relasi awal.
- Gunakan judul sebagai jangkar subjek. Nama belakang, alias, dan kata ganti bisa menambah kandidat jika konteks mendukung rujukannya. Jika beberapa orang bisa menjadi rujukan, simpan alasannya untuk evaluasi dan tahan klaim tersebut.
- Izinkan NER mengusulkan atau memprioritaskan potongan teks. Sediakan jalur berdasarkan frasa relasi untuk objek tanpa label NER, seperti nama jabatan.
- Mulai dari satu kalimat atau klausa. Gunakan kalimat berdekatan dalam paragraf yang sama jika diperlukan untuk memahami subjek atau waktu. Simpan ID dokumen, batas karakter konteks, tipe relasi yang diusulkan, dan alasan pemilihannya.
- Buat urutan kandidat yang dapat diulang. Mulai perbandingan dengan anggaran pilot yang sama, delapan konteks per artikel dan tipe relasi. Catat jika eksperimen menggunakan anggaran berbeda.

### 2. Verifikasi dan tampilan graf

- Panggil MiniLM untuk setiap pasangan konteks dan tipe relasi terpilih. Beberapa konteks dalam satu artikel dapat menghasilkan beberapa fakta.
- Sebelum membentuk edge, pastikan objek dan kutipan cocok dengan teks asli serta klausa mendukung subjek dan relasi. Tanggal harus terkait dengan fakta itu. Kemunculan tanggal yang berdekatan sendiri belum cukup.
- Pertahankan presisi tahun atau bulan dari artikel. Jika periode belum dapat dikaitkan, catat alasan pada diagnostik dan tahan edge temporal sampai bukti waktunya cukup.
- Gabungkan kutipan duplikat untuk fakta yang sama. Simpan periode berbeda sebagai edge tersendiri. Jalankan hasil melalui CLI dan UI yang sama agar filter tahun dan panel bukti bisa diuji.

## Data dan evaluasi

Gunakan contoh Train yang sudah disiapkan tanpa artikel yang berbagi ID atau teks dengan Dev dan Test. Gunakan Dev yang terpisah dari Test untuk memilih aturan, pemeringkatan, dan konfigurasi. Catat artikel yang dikeluarkan dan bandingkan baseline serta kandidat baru pada daftar artikel yang sama. Simpan Test untuk pengujian akhir setelah konfigurasi dibekukan. [Persiapan Train](../../README.md#prepare-train-examples-for-graph-extraction) · [Audit split](../../reports/dataset_audit/PHASE_00_AUDIT.md#split-integrity)

| Ukuran | Cara menghitung |
|---|---|
| **Recall kandidat** | Dari fakta referensi dengan anotasi posisi objek, hitung berapa yang memiliki setidaknya satu konteks untuk artikel dan relasi yang sama yang memuat seluruh span objek. Laporkan sebelum dan sesudah pembatasan jumlah kandidat. |
| **Kecocokan fakta akhir** | Gunakan evaluator graf untuk mengukur precision, recall, dan F1 subjek–relasi–objek. Laporkan hitungan per tipe relasi serta berapa artikel yang menghasilkan graf berisi fakta. |
| **Kecocokan waktu** | Hitung kecocokan persis kedua batas periode dan laporkan periode yang bertumpang tindih. Untuk sampel kesalahan, cek apa yang benar-benar didukung artikel dan presisi waktunya. |
| **Dukungan bukti** | Periksa offset semua kutipan terhadap teks asli. Ambil sampel fakta tambahan atau ambigu untuk penilaian manual terhadap subjek, relasi, objek, dan tanggal. |
| **Biaya inferensi** | Catat jumlah konteks yang diperiksa MiniLM dan waktu per artikel pada perangkat lokal dengan konfigurasi yang sama. |

Cakupan kandidat menjawab apakah model sudah melihat potongan yang memuat objek referensi. Untuk menemukan titik kegagalan berikutnya, lacak hasil setiap tahap dari konteks terpilih, objek yang diusulkan MiniLM, hingga fakta yang lolos verifikasi waktu. Simpan ID artikel, versi model, parameter, dan laporan supaya eksperimen bisa diulang. [Evaluator Dev](../../src/tcaqa/graph_evaluation.py)

## Urutan implementasi dan kriteria penerimaan

1. **Ukur baseline pemilihan konteks.** Tambahkan jejak kandidat yang bisa dinilai evaluator, lalu jalankan baseline pada daftar Dev yang dipakai untuk perbandingan.
2. **Perluas kandidat secara bertahap.** Uji rujukan subjek, variasi frasa relasi, dan jendela kalimat. Buat kasus uji untuk nama belakang yang ambigu, kata ganti dengan lebih dari satu rujukan, dua tanggal dalam satu klausa, fakta bertanggal yang berbeda dalam artikel yang sama, dan jabatan tanpa label NER.
3. **Bandingkan secara berpasangan.** Bandingkan baseline, pemilihan konteks baru dengan MiniLM, dan varian dengan bantuan NER. Tahap ini berhasil jika recall kandidat setelah pembatasan naik, recall dan F1 fakta akhir membaik, serta ada tambahan fakta dengan waktu dan kutipan yang terverifikasi. Nyatakan ukuran sampel tinjauan manual dan laporkan jika ketepatan bukti atau waktu menurun. Kasus uji dengan bukti ambigu atau periode yang tidak didukung harus tetap aman.
4. **Putuskan kebutuhan pelatihan dari hasil.** Jika konteks yang benar masih sering terlewat, lanjutkan perbaikan pemilihan konteks. Jika konteks yang benar sudah masuk tetapi MiniLM sering memilih objek yang salah, siapkan eksperimen *supervised fine-tuning* dengan Train. Gunakan Dev untuk mengecek apakah pelatihan memperbaiki pola kesalahan itu.

## Tinjauan manual dan luaran

Mulai dari [panduan persiapan Train](../../README.md#prepare-train-examples-for-graph-extraction) dan sampel `manual_review.jsonl` yang sudah disiapkan di folder hasil lokal. Prioritaskan tanggal yang berbeda dari anotasi, dua tanggal dalam satu kalimat, dan tanggal yang berada di kalimat lain. Untuk setiap kasus, catat ID artikel, subjek, relasi, objek, kutipan asli, awal dan akhir yang didukung teks, serta apakah waktunya eksplisit, disimpulkan, atau belum diketahui.

Luaran tahap ini adalah pemilih konteks dengan diagnostik, hasil perbandingan Dev yang bisa diulang, contoh keberhasilan dan kegagalan yang sudah ditinjau, serta demo yang menampilkan beberapa fakta dalam satu artikel dengan periode dan kutipannya. Hasil tersebut menjadi dasar untuk memutuskan perluasan relasi atau *fine-tuning*. [Definition of Done](../../DEFINITION_OF_DONE.md)
