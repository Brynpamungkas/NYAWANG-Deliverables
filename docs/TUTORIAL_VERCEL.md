# Tutorial: menerbitkan NYAWANG di Vercel

Tutorial ini untuk repository
[Brynpamungkas/NYAWANG-Deliverables](https://github.com/Brynpamungkas/NYAWANG-Deliverables).
Ikuti berurutan. Tidak perlu membuat repository baru atau mengubah dependency.

Ada dua tahap berbeda:

1. **Deploy web**: halaman dan API sudah tersedia di domain Vercel.
2. **Pasang model privat**: analisis E7 baru dapat digunakan setelah checkpoint
   asli dapat diakses server.

Jangan memasukkan checkpoint atau token ke GitHub publik.

## 1 — Login dan import repository

1. Buka https://vercel.com/ dan login dengan GitHub.
2. Pilih **Add New → Project**.
3. Cari **NYAWANG-Deliverables** pada akun **Brynpamungkas**.
4. Jika belum terlihat, gunakan pengaturan koneksi GitHub/Configure GitHub App
   dan berikan akses ke repository tersebut.
5. Klik **Import**.
6. Isi Project Name, misalnya `nyawang`. Jika nama sudah dipakai, pilih nama lain.

## 2 — Periksa konfigurasi build

Gunakan pengaturan berikut:

| Kolom | Pilihan |
|---|---|
| Framework Preset | **FastAPI** |
| Root Directory | Root repository; biarkan default `.` |
| Production Branch | `main` |
| Build Command | Dari `vercel.json`, jangan override |
| Output Directory | Default FastAPI, jangan diisi `dist` atau `public` secara manual |
| Install Command | Default |

**Jangan memilih folder `web/`.** Itu versi Streamlit, bukan entrypoint Vercel.
Jangan memilih preset Vite meskipun frontend memakai Vite.

Repo sudah menyediakan:

- Node **22.x** melalui `package.json` / `.nvmrc`.
- Python **3.13** melalui `.python-version`.
- Dependency CPU melalui `requirements.txt` dan `requirements-vercel.lock`.
- Build `npm ci --include=dev && npm run build` melalui `vercel.json`.

## 3 — Tambahkan environment variable awal

Pada **Environment Variables**, tambahkan:

| Key | Value |
|---|---|
| `VERCEL_SUPPORT_LARGE_FUNCTIONS` | `1` |
| `NYAWANG_CPU_THREADS` | `1` |
| `NYAWANG_ACCESS_CODE` | Kode demo pilihanmu; sebaiknya huruf/angka ASCII |

Pilih environment **Production** dan **Preview** bila keduanya akan digunakan.
Jangan salin kode/token sebenarnya ke README atau tangkapan layar.

Pastikan **Fluid compute** aktif pada pengaturan Functions proyek.
Proyek baru umumnya sudah mengaktifkannya; Large Functions tetap mengikuti
kelayakan beta dan kebijakan akun Vercel.

Klik **Deploy**, lalu tunggu build selesai.

**Hasil yang benar saat ini:** domain web dapat dibuka, tetapi muncul pesan
checkpoint belum dipasang. Tombol analisis masih nonaktif. Ini memang tahap
awal, bukan alasan untuk memasukkan checkpoint ke GitHub.

Jika build menolak bundle lebih dari 500 MB, periksa Fluid compute dan
`VERCEL_SUPPORT_LARGE_FUNCTIONS=1`, lalu redeploy. Jika akun tidak mendapat
Large Functions, hentikan di sini dan gunakan host/akun yang mendukungnya;
konfigurasi saja tidak dapat menghapus batas platform.

## 4 — Buat penyimpanan model yang privat

1. Masuk ke proyek Vercel yang baru dibuat.
2. Buka tab **Storage**.
3. Pilih **Create Storage → Blob**.
4. Pilih akses **Private**, bukan Public.
5. Beri nama, misalnya `nyawang-private`.
6. Hubungkan ke proyek NYAWANG.
7. Aktifkan **Add a read-write token env var to this connection** agar tersedia
   `BLOB_READ_WRITE_TOKEN`. Loader NYAWANG memakai header Bearer, bukan SDK OIDC.
8. Untuk langkah CLI berikut, hubungkan juga environment **Development**.
   Production/Preview tetap dipilih sesuai penggunaanmu.

Periksa kuota dan penawaran harga sebelum menyetujui layanan berbayar.
Ketersediaan Hobby bukan jaminan seluruh storage/traffic/inference selalu gratis.

## 5 — Upload checkpoint asli

Berkas lokal yang telah disiapkan di perangkat pengembangan:

```text
/home/bryan/nyawang-web/checkpoints/E7_full_best.pt
```

Ukurannya sekitar **90,9 MB**. Ini bukan file yang ada di repo publik.

Jika dashboard Blob menyediakan **Upload**, unggah berkas tersebut ke private
store. Jika tidak tersedia, gunakan terminal berikut.

### Upload melalui CLI

Pastikan Node.js 22 tersedia. Dari perangkat pengembangan:

```bash
cd /home/bryan/NYAWANG/NYAWANG-Deliverables
npx --yes vercel@latest login
npx --yes vercel@latest link
```

Saat `link` bertanya:

- Pilih akun/team yang sama dengan proyek tadi.
- Pilih **link ke existing project**.
- Pilih proyek NYAWANG yang dibuat pada langkah 1.
- Jangan membuat proyek baru atau menjalankan deploy kedua dari folder `web/`.

Kemudian:

```bash
npx --yes vercel@latest env pull .env.local
npx --yes vercel@latest blob put \
  "/home/bryan/nyawang-web/checkpoints/E7_full_best.pt" \
  --access private \
  --pathname "checkpoints/E7_full_best.pt"
```

CLI memakai project/store yang sudah dihubungkan. Upload Blob memakai multipart
secara default; checkpoint tidak dikirim melalui endpoint unggahan citra aplikasi.

Jika tidak menemukan store/credential, periksa koneksi **Development** pada
langkah 4, lalu ulangi `env pull`.

`.env.local` berisi secret dan sudah diabaikan Git. **Jangan unggah, commit,
atau kirim isi file ini ke chat.** Hindari menulis token langsung pada command
line karena dapat masuk shell history.

Setelah upload, salin URL file, misalnya:

```text
https://<store-id>.private.blob.vercel-storage.com/checkpoints/E7_full_best.pt
```

URL di atas hanyalah bentuk contoh. Gunakan URL file milikmu yang benar-benar
dikembalikan Blob, bukan menyalin placeholder tersebut.

## 6 — Hubungkan model ke aplikasi

Kembali ke **Project → Settings → Environment Variables**:

| Key | Value |
|---|---|
| `NYAWANG_CHECKPOINT_URL` | URL private blob checkpoint dari langkah 5 |
| `NYAWANG_CHECKPOINT_BEARER` | Nilai sebenarnya dari `BLOB_READ_WRITE_TOKEN` milik store yang sama |

Gunakan Production dan Preview yang memang terhubung dengan store.

Penting:

- Nilai Bearer adalah token sebenarnya, **bukan** tulisan `$BLOB_READ_WRITE_TOKEN`.
- Jangan gunakan `VERCEL_OIDC_TOKEN` sebagai secret permanen; token itu berumur pendek.
- Jangan beri prefix `VITE_` pada variable model/token.
- Jangan mengubah SHA di source agar model lain bisa dimuat.

SHA-256 yang benar:

```text
292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b
```

## 7 — Redeploy

1. Buka tab **Deployments**.
2. Pilih deployment terbaru.
3. Buka menu **⋯ → Redeploy**.
4. Tunggu sampai status **Ready**.
5. Buka ulang domain aplikasi.

Perubahan environment variable memerlukan deployment baru agar digunakan.

## 8 — Coba analisis nyata

1. Masukkan kode demo yang kamu setel pada langkah 3, lalu klik **Hubungkan**.
2. Pilih **Unggah citra**.
3. Pilih PNG/JPEG/TIFF RGB 8-bit yang berizin, **maksimum 4 MiB/berkas**.
4. Centang izin penggunaan.
5. Klik **Analisis Prioritas Survei**.
6. Tunggu proses. Cold start pertama perlu mengambil dan memverifikasi model.
7. Buka **Telaah citra**, bandingkan gambar dengan overlay/segmentasi.
8. Buka **Rencana**, coba kedua tujuan dan kuota.
9. Unduh CSV/PNG untuk memastikan ekspor berjalan.

`/api/health` dapat dipakai untuk diagnosis. `model_configured: true` hanya
menandakan konfigurasi ada; **bukan bukti inference atau verifikasi hash berhasil**.
Tetap lakukan pengujian citra di atas.

### Mengapa contoh OpenEarthMap belum muncul?

Foto contoh tidak ikut repository publik. Untuk percobaan pertama, gunakan
unggahan sendiri. Jika hak penyajian citra sudah dipastikan, konfigurasi
`NYAWANG_SAMPLE_BASE_URL` / `NYAWANG_SAMPLE_BEARER` sesuai
[panduan teknis Vercel](VERCEL.md). Jangan mempublikasikan citra regional
yang izin distribusinya belum jelas.

## Jika menemui masalah

| Masalah | Pemeriksaan pertama |
|---|---|
| Build gagal memasang dependency | Root `.`; FastAPI; Node 22; Python 3.13; lihat Build Logs |
| Bundle terlalu besar | Fluid compute dan Large Functions |
| “Model belum dipasang” | Model URL dan Redeploy |
| “Artefak privat tidak dapat diambil” | URL benar, store Private, token store sama, secret berlaku |
| Verifikasi checkpoint gagal | Berkas E7 asli dan SHA di atas; jangan ubah source hash |
| HTTP 401 | Kode akses demo, bukan token Blob |
| HTTP 413 | Berkas harus di bawah 4 MiB |
| HTTP 429 | Instance sedang inference; tunggu dan coba kembali |
| HTTP 504 / kehabisan RAM | Runtime Logs, cold start, ukuran citra dan kapasitas akun |

Jika meminta bantuan, kirim **pesan error dan tahap yang gagal**, dengan URL
privat/token/kode akses disamarkan. Jangan kirim isi environment variable.

## Checklist akhir

- [ ] Root repository `.` dan preset FastAPI.
- [ ] Fluid compute / Large Functions tersedia dan aktif.
- [ ] Build berstatus Ready.
- [ ] Checkpoint berada di storage **Private**, bukan GitHub/public.
- [ ] URL dan Bearer sudah disetel lalu redeploy.
- [ ] Satu inference citra berizin benar-benar berhasil.
- [ ] Ranking dan ekspor telah diperiksa.
- [ ] Tidak ada token atau data privat yang masuk repository.

Petunjuk teknis lebih lengkap: [VERCEL.md](VERCEL.md).
Dokumentasi CLI upload: [Vercel Blob CLI](https://vercel.com/docs/cli/blob).
