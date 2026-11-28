# Deploy NYAWANG ke Vercel

Untuk panduan klik-per-klik dari awal, buka
[Tutorial Vercel](TUTORIAL_VERCEL.md).

## Target yang disiapkan

**Import root repository (`.`), bukan folder `web/`.**

```text
Browser → frontend TypeScript/Vite (CDN Vercel)
        → /api/* → FastAPI / Python Function → E7 asli, CPU
```

Versi Streamlit tetap utuh di `web/` untuk penggunaan lokal/container.
Target Vercel tidak mencoba menjalankan `streamlit run` sebagai Vercel Function.
Ia memakai loader/model dan utilitas PNG asli dari `web/model.py` dan
`web/screening.py`, dengan frontend statis serta API stateless.

Tidak ada training ulang, model pengganti, token Hugging Face, prediksi dummy,
atau keharusan memasang backend di penyedia hosting lain. Namun penyimpanan
checkpoint privat tetap wajib untuk melakukan inference.

## 1. Import repository

Di Vercel pilih **Add New → Project → Import Git Repository**:

| Pengaturan | Nilai |
|---|---|
| Repository | `Brynpamungkas/NYAWANG-Deliverables` |
| Branch | `main` |
| Root Directory | `.` / root repository |
| Framework Preset | **FastAPI** |
| Node.js | **22.x**, sesuai `package.json` / `.nvmrc` |
| Python | **3.13**, sesuai `.python-version` |
| Build Command | Dari `vercel.json`: `npm ci --include=dev && npm run build` |
| Output Directory | Biarkan default FastAPI; **jangan** override menjadi `dist` |
| Install Command | Biarkan default; Python membaca `requirements.txt` |

Build menghasilkan `public/` untuk CDN Vercel. Entrypoint Python adalah
`app.py`, yang mengekspor instance ASGI `app`. Jangan memilih preset Vite
untuk root proyek ini; frontend Vite dibangun sebagai bagian build FastAPI.

## 2. Aktifkan Fluid compute dan Large Functions

PyTorch lebih besar dari batas standard bundle Python 500 MB.
Target ini memerlukan **Large Functions (beta, hingga 5 GB)**:

```text
VERCEL_SUPPORT_LARGE_FUNCTIONS=1
NYAWANG_CPU_THREADS=1
```

Pastikan **Fluid compute / Active CPU** aktif di pengaturan proyek.
Menurut dokumentasi Vercel yang diperiksa 28 November 2026, proyek baru
eligible secara default; environment variable di atas menegaskan opt-in.
Ketersediaan beta, kuota dan kebijakan akun tetap ditentukan Vercel.

`maxDuration` diatur 300 detik agar sesuai batas Hobby yang didokumentasikan.
Hobby menyediakan maksimum 2 GB RAM / 1 vCPU. Pro/Enterprise dapat memiliki
kapasitas lebih besar. Tidak ada GPU yang diasumsikan.

**Jika akun tidak mendapat Large Functions, target ML ini tidak muat pada
bundle standard.** Jangan menghapus verifikasi model atau memakai prediksi
palsu untuk memaksa deployment. Gunakan akun/host yang mendukung kapasitasnya.

## 3. Pasang checkpoint secara privat

Model asli tidak diunggah ke repository publik. Berkas yang diterima:

```text
E7_full_best.pt
SHA-256:
292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b
```

Tambahkan secret berikut pada **Project Settings → Environment Variables**
untuk Production dan Preview yang memang akan digunakan:

| Variable | Kebutuhan |
|---|---|
| `NYAWANG_CHECKPOINT_URL` | Wajib untuk inference: URL HTTPS berkas checkpoint asli |
| `NYAWANG_CHECKPOINT_BEARER` | Jika origin memerlukan `Authorization: Bearer …` |
| `NYAWANG_ACCESS_CODE` | Disarankan: kode demo untuk membatasi penggunaan API |
| `NYAWANG_SAMPLE_BASE_URL` | Opsional: direktori HTTPS berisi contoh OEM yang haknya sudah dipastikan |
| `NYAWANG_SAMPLE_BEARER` | Token untuk origin contoh jika diperlukan |

**Jangan gunakan prefix `VITE_` untuk secret.** Prefix tersebut dapat
memasukkan nilai ke JavaScript browser. Jangan menaruh URL/token privat di README,
`vercel.json`, kode, GitHub Actions secrets yang dicetak, atau commit `.env`.

### Opsi penyimpanan: Vercel Blob Private

1. Buat **Blob Store dengan akses Private** di tab Storage.
2. Unggah checkpoint asli ke store privat, bukan ke folder frontend/public.
3. Salin URL objek `.private.blob.vercel-storage.com/...` ke
   `NYAWANG_CHECKPOINT_URL`.
4. Untuk loader HTTPS tanpa SDK ini, berikan token store privat yang sesuai
   sebagai `NYAWANG_CHECKPOINT_BEARER`. Vercel mendokumentasikan pembacaan
   private blob memakai header Bearer `BLOB_READ_WRITE_TOKEN`.
5. Nilai environment variable harus token sebenarnya yang disimpan sebagai
   secret, **bukan string literal** `$BLOB_READ_WRITE_TOKEN`.
6. Simpan token hanya di server, gunakan store khusus dan rotasi jika perlu.
   Repository ini tidak mengimplementasikan refresh OIDC SDK.

Storage dan transfer memiliki kuota/pricing sendiri; tidak ada jaminan seluruh
pemakaian inference/storage akan selalu gratis.

URL HTTPS dari object storage privat lain juga dapat digunakan jika mendukung
download berkas dan autentikasi Bearer/signed URL yang sesuai.
Signed URL harus belum kedaluwarsa pada setiap cold start.

Saat cold start pertama yang membutuhkan model, server mengambil checkpoint,
memverifikasi SHA, dan menyimpannya dengan permission privat di direktori
temporary server. `load_runner` memverifikasi hash lagi sebelum deserialisasi.
Tidak ada endpoint untuk mengunduh checkpoint. Cold start berikutnya dapat
memerlukan pengambilan ulang karena filesystem bersifat ephemeral.

Tanpa URL/model, frontend tetap terbuka dengan pesan konfigurasi yang jelas,
tetapi tombol analisis dinonaktifkan. **Build berhasil bukan berarti model
telah dipasang atau inference produksi telah lolos.**

## 4. Contoh OpenEarthMap (opsional)

Clone publik tidak memuat foto. Unggahan RGB berizin tetap didukung.

Jika berhak menyajikan contoh melalui aplikasi, pasang struktur berikut pada
direktori HTTPS privat. Jangan mengubah nama asli atau menambahkan suffix acak:

```text
<NYAWANG_SAMPLE_BASE_URL>/
└── OpenEarthMap_wo_xBD/
    ├── vegas/images/vegas_25.tif
    ├── shanghai/images/shanghai_5.tif
    └── aachen/images/
        ├── aachen_1.tif
        └── aachen_10.tif
```

`NYAWANG_SAMPLE_BEARER` mengautentikasi origin yang sama. Hash setiap citra
diperiksa terhadap `web/assets/example_catalog.json`. Aplikasi hanya menerima
ID katalog tersebut; pengguna tidak dapat memasukkan URL remote arbitrer.
Menyajikan preview ke pengunjung tetap merupakan penggunaan/penyajian citra;
penyimpanan asal yang privat tidak otomatis menyelesaikan hak distribusinya.

## 5. Redeploy dan periksa

Sesudah menambahkan/mengubah variable, **Redeploy**:

1. Buka halaman aplikasi; pastikan tidak ada pesan “API belum siap”.
2. Buka `/api/health`: `status` harus `ok`. `model_configured` hanya menandakan
   konfigurasi ada, bukan bukti hash/model sudah berhasil dimuat.
3. Masukkan kode demo jika disetel.
4. Analisis satu citra berizin, kemudian beberapa citra.
5. Periksa model SHA, mask PNG asli, kedua ranking dan ekspor CSV.
6. Periksa Runtime Logs, penggunaan RAM dan durasi invocation di Vercel.

Checklist manual ini tetap diperlukan di akun tujuan. Kami tidak membuat
deployment publik atau mengunggah model secara otomatis.

## Dependency dan build

- Node: `package.json` + **`package-lock.json`**, instalasi dengan `npm ci`.
- Python: `.python-version`, `requirements.txt` + **`requirements-vercel.lock`**.
- PyTorch: **2.13.0+cpu**, official Linux x86_64 / CPython 3.13 wheel dengan SHA
  pada URL. Direct wheel menghindari ambiguitas prioritas index uv/pip.
- Tidak ada paket CUDA/NVIDIA atau Streamlit dalam runtime Vercel.
- Tidak ada `npm install -g`, download backbone, atau model di static bundle.
- Root requirements memang menargetkan Linux x86_64 / Python 3.13.
  Untuk macOS/ARM pilih wheel yang sesuai, bukan memakai URL Linux tersebut.

Workflow [Vercel readiness](../.github/workflows/vercel-readiness.yml) memasang
dependency di runner bersih, membangun frontend, menguji API tanpa aset privat,
dan memeriksa bahwa `torch.version.cuda is None`. Tes E7 end-to-end di CI
dilewati kecuali aset privat sengaja disediakan di lingkungan yang sesuai.

## Batas target Vercel

- **4 MiB per berkas**, di bawah batas request standard Vercel 4,5 MB.
  Ini lebih kecil dari batas 15 MiB versi Streamlit.
- Maksimum 8 citra; request dilakukan **satu per satu**, bukan satu batch besar.
- 4.194.304 piksel/citra, sisi maksimal 4.096; total sesi 8.388.608 piksel.
- Preflight memvalidasi RGB/ukuran semua unggahan sebelum inference batch dimulai.
- PNG native dikirim sebagai respons streaming, bukan respons besar non-streamed.
- Per instance hanya satu inference aktif; permintaan bersamaan dapat memperoleh
  HTTP 429. Itu bukan limit global lintas instance atau pengganti firewall.
- Hasil, gambar dan catatan hanya di memori browser; reload menghapusnya.
  Tidak ada session state Streamlit yang diandalkan lintas invocation.
- Menghentikan sesi membatalkan request/urutan di browser; inference yang sudah
  berjalan di thread server dapat tetap selesai dan menggunakan compute.
- Cold start, kuota compute/bandwidth dan lonjakan traffic tetap perlu diperhitungkan.
  Gunakan access code, deployment protection atau rate limits sesuai kebutuhan.

## Menjalankan target Vercel secara lokal

```bash
# Root repo, Python 3.13 / Linux x86_64, Node 22.
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-vercel-dev.txt
npm ci
npm run build

# Placeholder berkas privat lokal:
export NYAWANG_CHECKPOINT=/path/privat/E7_full_best.pt
export NYAWANG_SAMPLE_DIR=/path/privat/folder-contoh
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Buka http://127.0.0.1:8000.
Untuk development frontend, `npm run dev` mem-proxy `/api` ke server port 8000.

```bash
npm test
python -m pytest tests/test_vercel_api.py -q
python scripts/verify_public_bundle.py
```

## Troubleshooting

| Gejala | Yang diperiksa |
|---|---|
| “No framework detected” / halaman Streamlit tidak jalan | Root `.` dan preset FastAPI, bukan `web/` |
| Bundle lebih dari 500 MB | Fluid compute, Active CPU, `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` |
| Gagal memasang Torch | Python 3.13 / Linux x86_64 dan akses ke official CPU wheel |
| `npm ci` gagal | Node 22 dan `package-lock.json`; jangan mengubah versi tanpa memperbarui lock |
| Tombol analisis nonaktif | Model URL belum disetel atau izin unggahan belum dicentang |
| HTTP 503 artefak privat | URL/token/expiry, bytes asli dan SHA, lalu Redeploy |
| HTTP 413 | Kurangi ukuran berkas; jangan mengandalkan kenaikan batas beta akun lain |
| HTTP 429 | Instance sedang inference; tunggu, jangan mengirim batch paralel |
| HTTP 504 / out of memory | Runtime Logs, cold start, citra, RAM/plan; jangan klaim kapasitas belum diuji |

## Acuan platform

Dokumentasi diperiksa 28 November 2026:

- [FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Python runtime](https://vercel.com/docs/functions/runtimes/python)
- [Batas Functions / Large Functions](https://vercel.com/docs/functions/limitations)
- [Vercel Blob Private, termasuk akses tanpa SDK](https://vercel.com/docs/vercel-blob/private-storage)
