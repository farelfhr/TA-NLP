# Phase 09.2a — Instrumentasi dan baseline diagnostik

Pemilik proyek menyetujui fase ini pada 2026-11-23. Ruang lingkupnya mencakup trace lokal opt-in, replay Dev, sampel Train, serta persiapan anotasi berbasis kelompok dokumen. Dasar pekerjaan adalah [audit kegagalan Phase 09.1](../../reports/PHASE_09_FAILURE_ANALYSIS.md). [Laporan eksekusi](../../reports/PHASE_09_2A_EXECUTION_REPORT.md) menghubungkan hasil dengan implementasi dan bukti lokal.

## Batas pekerjaan

- Pertahankan aturan scope, ekstraksi assertion, temporal, konsistensi, threshold, dan urutan abstention. Pertahankan schema QA publik dan alur pemanggilan model.
- Jalankan inferensi diagnostik pada Train dan Dev. Proyeksikan Test dan Human Test ke identifier serta hash untuk mengaudit overlap. Pertahankan artefak Phase 09 dan konfigurasi pembekuannya.
- Tambahkan hanya kemampuan observasi, evaluasi offline, tes, dan dokumentasi pendukung. Fase selesai setelah DoD diverifikasi dan diserahkan ke pemilik proyek.

## Rencana yang dijalankan

1. Simpan inventaris dan hash sebelum perubahan, verifikasi frozen artifacts, dan jalankan suite baseline.
2. Tambahkan hook observasi pada fungsi yang sudah berjalan. Dokumentasikan disposition, provenance, redaksi, dan batas pengukuran. Uji equivalence trace off/on, error isolasi, dan parity entry point.
3. Jalankan baseline Dev lengkap dan sampel Train tetap. Uji adapter benchmark dengan skor Dev historis dan threshold yang sudah dibekukan.
4. Bentuk komponen dokumen, catat overlap dan exclusions, lalu siapkan pilot anotasi dengan ID tetap.
5. Validasi reproduksibilitas, integritas frozen artifacts, dan batas perubahan. Catat hasil pada laporan, status, dan build log.

Gunakan [kontrak trace](../contracts/PHASE_09_2A_TRACE_CONTRACT.md) dan [panduan anotasi](../annotation/PHASE_09_2A_DEV_ANNOTATION_GUIDE.md) untuk membaca keluaran fase.
