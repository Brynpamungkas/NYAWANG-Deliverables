# NYAWANG Web · v4

Ruang kerja Streamlit untuk **persiapan → telaah citra → rencana pemeriksaan**.
Untuk gambaran penelitian dan daftar deliverables, lihat [README utama](../README.md).

## Instalasi

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt

export NYAWANG_CHECKPOINT=/path/privat/E7_full_best.pt
./run.sh
```

Path contoh adalah placeholder. Pasang checkpoint asli yang diperoleh secara sah,
atau tempatkan di `checkpoints/E7_full_best.pt`.
SHA yang diterima:
`292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b`.

Buka http://127.0.0.1:8501. `run.sh` mengikat localhost secara default.
`PORT=8502 ./run.sh` untuk port alternatif. GPU digunakan bila tersedia; contoh
instalasi di atas adalah build CPU. Tidak ada download bobot saat inference.

## Citra contoh tidak dibundel

`assets/example_catalog.json` memuat ID, path relatif, ukuran dan hash empat
contoh asli. Untuk pengguna yang berhak mengakses data:

```text
folder-contoh/
└── OpenEarthMap_wo_xBD/
    ├── vegas/images/vegas_25.tif
    ├── shanghai/images/shanghai_5.tif
    └── aachen/images/
        ├── aachen_1.tif
        └── aachen_10.tif
```

```bash
NYAWANG_SAMPLE_DIR=/path/privat/folder-contoh ./run.sh
```

Alternatif: letakkan struktur tersebut di `assets/private_samples/`.
Hash diperiksa; citra hilang/rusak tidak diganti dengan citra sintetis.
Tanpa contoh terpasang, gunakan **Unggah citra** RGB berizin.
Tanpa model terpasang, analisis diblokir dengan pesan yang jelas.

## Cara memakai

1. **Persiapan:** pilih sumber/berkas dan klik **Analisis Prioritas Survei**.
2. **Telaah:** bandingkan RGB dan hasil model, periksa komposisi/entropy,
   isi status dan catatan bila diperlukan.
3. **Rencana:** pilih Area terbangun atau Kendali mutu prediksi dan kapasitas.
4. Tinjau alasan urutan; unduh CSV/PNG/lembar pra-survei.

Mengganti tujuan/kapasitas hanya mengurutkan ulang hasil, tidak mengulang inference.
Mengganti sumber/daftar citra membatalkan hasil dan catatan yang tidak cocok.
Tombol hapus membersihkan state sesi. Model immutable dapat dipakai bersama;
gambar, hasil dan catatan tidak di-cache lintas pengguna.

## Batas input

- RGB 8-bit PNG/JPEG/TIFF, maksimal 8 berkas.
- 15 MiB/berkas, 40 MiB total.
- 4.194.304 piksel/citra; sisi maksimal 4.096 piksel.
- 8.388.608 piksel per analisis.
- Tanpa resize otomatis. Mask PNG menyimpan kelas 0–7, bukan georeferensi.

## Tes

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Opsional: browser suite memerlukan server + model + empat contoh asli.
python -m playwright install chromium
python tools/browser_acceptance_v4.py
```

`NYAWANG_BROWSER_EXECUTABLE` dapat menunjuk Chromium yang sudah terpasang.
Tanpa variabel ini, Playwright memakai browser kelolaannya.
Integrasi model/citra akan di-skip jika aset tidak tersedia; jangan menafsirkan
skip sebagai keberhasilan inference. Playwright belum tentu tersedia pada
semua distribusi Linux tanpa dependency sistem tambahannya.

## Docker opsional

Dockerfile disediakan tetapi **belum dibangun atau diuji runtime**:

```bash
docker build -t nyawang-web .
docker run --rm -p 127.0.0.1:8501:8501 \
  --mount type=bind,src="$PWD/checkpoints",dst=/app/checkpoints,readonly \
  --memory=4g --cpus=4 nyawang-web
```

Untuk contoh berizin, tambahkan bind mount read-only ke
`/app/assets/private_samples`. Checkpoint/citra tidak dimasukkan ke image.
Health endpoint: `/_stcore/health`.

Sebelum deployment internet: HTTPS, pembatasan request/konkurensi, monitoring RAM,
kontrol akses dan kebijakan data tetap diperlukan. Tidak ada deployment publik
yang dilakukan oleh repository ini. Lihat [batas metode](../docs/METHODS.md)
dan [pemberitahuan pihak ketiga](../THIRD_PARTY_NOTICES.md).
