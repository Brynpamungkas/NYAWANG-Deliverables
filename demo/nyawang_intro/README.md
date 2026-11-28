# NYAWANG — pengantar demo

Motion graphics **42 detik · 1920 × 1080 · 30 fps**. Teks Indonesia, hasil E7 asli,
screenshot web aktual dan musik instrumental sintetis orisinal.
Tidak ada narasi suara, rekaman lagu pinjaman, atau footage SIAGA.

Video jadi diserahkan terpisah. Folder ini hanya memuat source renderer.
Material referensi SIAGA menjadi referensi gaya, bukan aset yang disalin.

## Storyboard

| Waktu | Pesan |
|---|---|
| 0–5 | Banyak wilayah, kapasitas terbatas |
| 5–9,5 | Perkenalan NYAWANG / GeoAI untuk pra-survei perkotaan |
| 9,5–16 | Citra → segmentasi delapan kelas |
| 16–22 | Telaah manusia + ketidakpastian |
| 22–30 | Dua jalur skrining yang terpisah |
| 30–36 | Daftar pemeriksaan, ekspor, simulasi sumber daya |
| 36–42 | Identitas tim dan ajakan masuk ke demo |

Paper final menjadi acuan cerita; tidak ada klaim klasifikasi masalah sosial,
kelayakan hunian, prioritas absolut, atau penghematan lapangan tervalidasi.

## Render ulang dengan aset berizin

Memerlukan lingkungan web beserta dependency pengembangan, model E7 dan contoh OEM
yang dipasang secara privat, FFmpeg, dan Chromium. Source publik saja tidak cukup
untuk merender citra/screenshot tanpa data yang diperlukan.

```bash
# Dari web/ setelah environment diaktifkan:
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
./run.sh

# Di terminal kedua, dari root repo dengan environment yang sama aktif:
python demo/nyawang_intro/prepare.py
python demo/nyawang_intro/render.py
```

`NYAWANG_BROWSER_EXECUTABLE` opsional untuk memilih Chromium yang sudah terpasang.
FFmpeg harus tersedia di `PATH`. `prepare.py` mengambil screenshot server lokal
di `http://127.0.0.1:8501` dan memverifikasi checkpoint; tidak melatih ulang.

- `render.py --preview`: membuat contact sheet tanpa MP4.
- `render.py --output /path/hasil.mp4`: memilih tujuan output.
- Default: `demo/nyawang_intro/renders/NYAWANG_PENGANTAR_DEMO_FINAL.mp4`.
- Output yang sudah ada tidak ditimpa.
- Folder `assets/` dan `renders/` diabaikan Git karena dapat memuat citra penelitian.

Teks animasi sudah menjadi bagian video. Jangan menaruh subtitle opsional dengan
nama yang sama di samping MP4 untuk penayangan normal; beberapa pemutar akan
memuatnya otomatis dan menutupi desain.

Periksa lisensi sumber regional OpenEarthMap sebelum mempublikasikan hasil render.
