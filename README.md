<div align="center">

![NYAWANG — Dari citra, ke rencana pemeriksaan](docs/assets/nyawang-banner.svg)

**GeoAI untuk skrining pra-survei perkotaan**

Tim **BAA · Institut Teknologi Bandung**<br>
CAC 2026 — Machine Learning Solution Challenge

[Deploy Vercel](docs/VERCEL.md) · [Menjalankan Streamlit](#menjalankan-web) · [Deliverables](#deliverables) · [Hasil penelitian](#hasil-penelitian)

</div>

---

## Deployment Vercel

Target Vercel tersedia di **root repository**: frontend TypeScript/Vite + API
FastAPI, tetap memakai **E7 asli**. Versi Streamlit dipertahankan di `web/`.

**Import root `.` → preset FastAPI → Node 22 / Python 3.13.**
Build dan dependency sudah didefinisikan oleh `vercel.json`, `package-lock.json`,
`requirements.txt`, dan `requirements-vercel.lock`.

Wajib menyiapkan **Fluid compute / Large Functions** dan secret
`NYAWANG_CHECKPOINT_URL` untuk inference. Checkpoint tidak di-commit. Tanpa model,
UI memberikan pesan konfigurasi dan tidak membuat prediksi pengganti.
Hasil/catatan target Vercel berada di memori browser, bukan session state
Streamlit di server. Batas unggahan Vercel adalah 4 MiB/berkas.

**[Tutorial langkah demi langkah: login → deploy → upload model privat → uji analisis →](docs/TUTORIAL_VERCEL.md)**

[Panduan teknis: konfigurasi, dependency, batas plan dan troubleshooting](docs/VERCEL.md).

Repository siap dikonfigurasi dan diuji di akun tujuan; ini bukan klaim bahwa
deployment produksi sudah dilakukan atau seluruh penggunaan akan selalu gratis.
Hasil pemeriksaan target: [results/vercel_readiness.json](results/vercel_readiness.json).

## Tentang NYAWANG

**NYAWANG menghubungkan citra udara, segmentasi tutupan lahan, dan telaah manusia
untuk membantu menyusun pemeriksaan sebelum mobilisasi lapangan.**

Model DINOv3 ViT-S/16 yang telah diadaptasi memetakan delapan kelas tutupan lahan.
Komposisi piksel dan ketidakpastian prediksi kemudian digunakan dalam **dua jalur
skrining yang terpisah**, dengan kapasitas pemeriksaan yang dapat diatur pengguna.

```text
Citra RGB → E7 / segmentasi 8 kelas → komposisi + ketidakpastian
          → telaah petugas → ranking sesuai tujuan dan kapasitas → rencana pemeriksaan
```

NYAWANG adalah pendukung informasi awal, **bukan pengganti verifikasi lapangan**.
Sistem tidak mengklasifikasikan kemiskinan, status kumuh, kelayakan hunian, atau
kebutuhan survei absolut dari citra.

## Deliverables

| Komponen | Isi | Akses |
|---|---|---|
| [Aplikasi web](web/) | Source Streamlit, E7 inference, skrining, ekspor, tes | Publik |
| [Notebook riset](notebooks/NYAWANG_BAA_Final_Research_Kaggle.ipynb) | Audit data, EDA, reproduksi checkpoint dan evaluasi | Publik; tanpa output/attachment gambar |
| [Tabel evaluasi](results/tables/) | Metrik E2/E6/E7, indikator dan diagnostik kalibrasi | Publik; data agregat |
| [Kode video demo](demo/nyawang_intro/) | Storyboard, motion graphics dan renderer MP4 | Publik; tanpa aset citra/video |
| Paper final | `NYAWANG_BAA_IEEE_FINAL_SUBMISSION.pdf` | Diserahkan terpisah oleh penulis |
| Video pengantar demo | `NYAWANG_PENGANTAR_DEMO_FINAL.mp4` · 42 detik · 1080p | Diserahkan terpisah oleh penulis |

**Mengapa paper/video tidak langsung ada di repo?** Keduanya menampilkan citra
penelitian. Hak redistribusi sumber citra regional belum seluruhnya terverifikasi,
sehingga tidak otomatis dipublikasikan bersama source. Checkpoint dan citra mentah
juga tidak disertakan. Repository ini tidak membuat tautan unduhan palsu atau
menyatakan bahwa semua artefak sudah bebas didistribusikan.

Lihat [panduan penyerahan](docs/DELIVERABLES.md), [manifest dan checksum artefak
terpisah](deliverables.json), serta [ketentuan aset pihak ketiga](THIRD_PARTY_NOTICES.md).

## Aplikasi web

Empat ruang kerja menjaga alur dari pengamatan menuju rencana:

| Tahap | Fungsi |
|---|---|
| **01 · Persiapan** | Pilih contoh OpenEarthMap yang terpasang secara privat atau unggah citra RGB berizin |
| **02 · Telaah** | Bandingkan RGB dan hasil E7, periksa komposisi delapan kelas, confidence/entropy, isi catatan petugas |
| **03 · Rencana** | Pilih jalur skrining, atur kapasitas, tinjau alasan urutan dan simulasi sumber daya |
| **Panduan** | Cara penggunaan, landasan penelitian dan batasan interpretasi |

Ekspor mencakup CSV indikator/ranking/catatan, PNG mask/overlay/confidence/entropy,
dan lembar pra-survei HTML yang dapat dicetak. Target Vercel menyimpan hasil dan
catatan di memori browser; versi Streamlit memakai sesi server.
Catatan petugas **tidak mengubah skor model**.

### Dua tujuan yang tidak dicampur

1. **Area terbangun** — urutan proporsi **bangunan + jalan + perkerasan** tertinggi.
   Relevan jika pekerjaan menargetkan lingkungan terbangun, bukan karena banyak
   bangunan otomatis berarti bermasalah.
2. **Kendali mutu prediksi** — urutan **entropy prediktif rata-rata** tertinggi
   untuk menelaah hasil yang paling tidak pasti. Peninjauan prediksi tidak selalu
   memerlukan kunjungan lapangan.

Kuota `K = ceil(N × kapasitas)` menghasilkan daftar relatif, bukan ambang kebutuhan
survei. **Di luar kuota tidak berarti aman atau tidak perlu diperiksa.**

## Menjalankan web

Python **3.13** digunakan pada lingkungan lokal yang diuji.

```bash
git clone https://github.com/Brynpamungkas/NYAWANG-Deliverables.git
cd NYAWANG-Deliverables/web

python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip

# Build CPU; untuk GPU pilih build PyTorch yang sesuai perangkat.
python -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt

# Placeholder: pasang checkpoint E7 asli yang diperoleh secara sah.
export NYAWANG_CHECKPOINT=/path/privat/E7_full_best.pt
./run.sh
```

Buka **http://127.0.0.1:8501**.

- Tanpa checkpoint, antarmuka tetap menjelaskan kebutuhan model; **tidak ada prediksi dummy**.
- Clone publik tidak memuat foto contoh. Gunakan unggahan berizin, atau pasang
  contoh secara privat melalui `NYAWANG_SAMPLE_DIR`.
- Semua parameter dimuat dari checkpoint asli; tidak ada training ulang, unduhan
  pretrained weights saat inference, atau kebutuhan token Hugging Face.
- Instalasi dependency tetap memerlukan jaringan. Saat deployment, unggahan
  diproses di **server aplikasi**, bukan selalu di perangkat browser pengguna.

SHA-256 checkpoint E7 yang diterima:

```text
292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b
```

[Petunjuk lengkap, contoh privat dan Docker](web/README.md).

## Hasil penelitian

Data yang lolos audit: **2.687 pasangan citra dan mask dari 75 kelompok wilayah**.
Pembagian dilakukan berdasarkan kelompok wilayah. Uji OEM tetap disebut
**eksploratif**, bukan holdout independen yang membuktikan generalisasi Indonesia.

| Konfigurasi | mIoU validasi | mIoU uji eksploratif |
|---|---:|---:|
| E2 · frozen | 61,95% | 58,43% |
| E6 · progressive | 64,99% | 60,55% |
| **E7 · full fine-tuning** | **65,28%** | **61,11%** |

E7 dipilih berdasarkan validasi sebelum pengujian; bukan dipilih ulang dari hasil uji.
Uji eksploratif mencakup **528 citra dari 15 wilayah**. MAE indikator area terbangun
E7 adalah **1,96 poin persentase**.

Angka bersumber dari [evaluation_summary.csv](results/tables/evaluation_summary.csv)
dan [indicator_summary.csv](results/tables/indicator_summary.csv).
Angka penelitian bukan confidence citra yang sedang ditinjau. Perbedaan E7–E6
tidak dinyatakan konklusif tanpa memperhatikan ketidakpastian evaluasi.

### Pengujian aplikasi

Lingkungan lokal pemilik, dengan model dan citra asli terpasang, mencatat
**49 tes lolos dan 26 pemeriksaan browser lolos**. Cakupannya meliputi inference,
dua ranking, kuota 0–100%, ekspor, isolasi sesi, catatan per lokasi, navigasi
keyboard, mobile dan pembesaran teks.

Laporan: [results/local_acceptance.json](results/local_acceptance.json).
Ini **bukan klaim bahwa clone publik atau Docker telah diuji end-to-end tanpa
aset privat**. Tes yang membutuhkan checkpoint/citra akan dilewati jika aset
tersebut tidak dipasang.

Salinan source publik juga diperiksa tanpa checkpoint/citra:
**42 tes lolos, 7 dilewati**, menggunakan environment Python lokal yang sudah
terpasang, bukan instalasi dependency baru.
[Laporan pemeriksaan source publik](results/public_source_acceptance.json).

```bash
# Dari root repository; pemeriksaan paket publik, tanpa dependency ML.
python3 scripts/verify_public_bundle.py

# Dari web/, setelah memasang dependency pengembangan.
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Struktur repository

```text
.
├── app.py                # Entrypoint FastAPI untuk Vercel
├── backend/              # API stateless + pengambilan artefak privat
├── frontend/             # Frontend TypeScript/Vite
├── vercel.json           # Preset, build, Functions, routing dan headers
├── package-lock.json     # Dependency frontend terkunci
├── requirements-vercel.lock # Dependency runtime Python CPU terkunci
├── web/                  # Aplikasi, model loader, ranking dan tes
├── notebooks/            # Notebook publik tanpa gambar/outputs
├── results/              # Tabel agregat dan catatan acceptance lokal
├── demo/nyawang_intro/   # Source motion graphics; aset visual dipasang privat
├── docs/                 # Metode, penyerahan, banner konseptual
├── scripts/              # Pemeriksaan kelengkapan/keamanan paket publik
├── deliverables.json     # Status publik/terpisah dan checksum artefak
└── THIRD_PARTY_NOTICES.md
```

## Batas penggunaan

- Proporsi piksel bukan luas fisik tanpa geometri dan resolusi spasial.
- Confidence dan entropy adalah diagnostik mentah, **belum dikalibrasi**.
- Penilaian kebutuhan lapangan memerlukan data pendukung dan petugas.
- Simulasi biaya/jam-orang bersifat bersyarat, bukan penghematan lapangan teruji.
- PNG ekspor tidak mempertahankan georeferensi GeoTIFF.
- Tidak ada deployment publik yang dilakukan sebagai bagian penyerahan ini.

Rincian: [metode dan keterbatasan](docs/METHODS.md).

## Tim dan atribusi

**BAA — Institut Teknologi Bandung**

- Bryan Pamungkas Prahara
- Aufa Tatsbita Zahra
- Aziza Dharma Putri

Menggunakan [OpenEarthMap](https://open-earth-map.org/) dan
[DINOv3](https://github.com/facebookresearch/dinov3).
Tim tidak mengklaim melatih foundation model DINOv3 dari awal.

Tidak ada lisensi open-source menyeluruh yang diasumsikan hanya karena repository
bersifat publik. Lihat [LICENSE.md](LICENSE.md) dan lisensi font Inter yang disertakan.
