<h1 align="center">BackOS</h1>

<p align="center"><b>Satu keyboard dan satu mouse untuk Mac dan PC Windows Anda.</b><br>Geser mulus antarlayar, pindah antarmesin dengan Alt-Tab, pindahkan berkas, dan bagikan clipboard. Gratis dan sumber terbuka.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Rilis terbaru"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Lisensi: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Platform: macOS dan Windows">
</p>

<p align="center">Fork komunitas dari <a href="https://github.com/kalkman-code/beamer">Beamer</a> karya Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), dibangun di atas karyanya dan dikembalikan di bawah GPL-3.0.<br>BackOS © 2026 GoblinPaul. Pemberitahuan hak cipta dari proyek asal tetap dipertahankan.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · **Bahasa Indonesia**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS di Windows: halaman Overview, dengan sebuah Mac terhubung di sebelah kanan PC">
  </picture>
</p>

## Cara kerjanya

Letakkan Mac dan PC berdampingan. Gerakkan mouse keluar dari tepi satu layar, dan penunjuk muncul di komputer lainnya.
Keyboard mengikuti penunjuk, dan salin-tempel berfungsi di antara keduanya.

## Mulai dalam 3 langkah

1. **Unduh** BackOS untuk setiap komputer dari [halaman rilis](https://github.com/Goblinpaul/BackOS/releases/latest) (detail di bawah).
2. **Buka di kedua mesin.** Keduanya harus berada di jaringan lokal yang sama.
3. **Pasangkan.** Di PC, klik **Pair Nearby…** (atau **Enter Code…**) dan konfirmasi kode yang tampil di kedua layar. Selesai: gerakkan mouse ke seberang.

## Yang ditambahkan BackOS ke Beamer

- **Alt-Tab antarmesin:** tekan Alt+Tab di PC untuk memilih jendela Mac, dengan gambar mini opsional.
- **Berkas:** salin di Explorer, pindahkan ke seberang, tempel di Finder (dan sebaliknya), dengan progres dan pembatalan.
- **Riwayat clipboard** di kedua sisi; salinan dari pengelola kata sandi ditandai sensitif dan tidak pernah disimpan.
- **Tangkapan layar dengan anotasi** dan pemilih warna yang menyalin nilai heksadesimal.
- **Penyambungan ulang yang lebih cerdas:** pemantau yang menemukan kembali mesin lain setelah IP-nya berubah.
- **Antarmuka dalam bahasa Inggris, Portugis (Brasil), dan bahasa Beamer lainnya**, dipilih sesuai bahasa sistem Anda.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab antarmesin: jendela PC dan Mac dalam satu kisi, dengan tangkapan terbaru di bawahnya">
  </picture>
  <br><sub>Alt+Tab menampilkan jendela kedua komputer dalam satu kisi, beserta tangkapan layar terbaru Anda.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Pengaturan Appearance dan Language: tema terang, gelap, atau sistem, serta bahasa aplikasi">
  </picture>
  <br><sub>Tema terang atau gelap mengikuti Windows, dan bahasa pilihan Anda, diterapkan tanpa memulai ulang.</sub>
</p>

## Unduh BackOS

Dapatkan build terbaru dari [halaman rilis](https://github.com/Goblinpaul/BackOS/releases/latest).

| Platform | Berkas | Catatan |
|---|---|---|
| Windows 10 dan 11 | `BackOS-Setup.exe` | Tidak ditandatangani kode: SmartScreen menampilkan peringatan. Pilih **More info → Run anyway**. |
| macOS 13 atau lebih baru | `BackOS.dmg` | Tidak dinotarisasi: pertama kali, klik kanan aplikasi dan pilih **Open**. Lalu berikan izin Aksesibilitas, Pemantauan Input, dan Perekaman Layar saat diminta. |

Pasang BackOS di kedua mesin, buka di keduanya, lalu pasangkan dengan kode yang tampil di layar.
Kedua mesin harus berada di jaringan lokal yang sama. BackOS memakai port yang sama dengan Beamer (TCP 24820 dan
UDP 24821), jadi tutup Beamer sebelum menjalankan BackOS.

## Sumber terbuka

BackOS adalah kontribusi kami untuk dikembalikan kepada komunitas. Ia berdiri di atas Beamer, dan semua yang kami tambahkan
dirilis di bawah lisensi GPL-3.0 yang sama: bebas digunakan, dipelajari, diubah, dan dibagikan. Tanpa akun, tanpa
langganan, dan tanpa pelacakan: satu-satunya permintaan ke internet adalah pemeriksaan pembaruan harian opsional di
GitHub. Laporan bug, ide, dan pull request sangat disambut, dalam bahasa Inggris atau Portugis.

---

Dokumentasi lengkap tersedia dalam bahasa Inggris: lihat [README.md](README.md).
