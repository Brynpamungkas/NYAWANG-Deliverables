# Atribusi pihak ketiga dan batas distribusi

## OpenEarthMap

- Situs: https://open-earth-map.org/
- Mirror yang digunakan dalam riset: `brynpamungkas/openearthmap`.
- Metadata mirror tidak menyelesaikan hak redistribusi setiap sumber regional.
- Repository hanya memuat kode, ID/hash katalog contoh dan tabel agregat;
  bukan citra mentah atau galeri berisi piksel sumber.
- Paper, video, screenshot aplikasi dan notebook dengan attachment citra harus
  diperiksa hak publikasinya sebelum didistribusikan secara publik.

## DINOv3

- Upstream: https://github.com/facebookresearch/dinov3
- NYAWANG menggunakan/adaptasi ViT-S/16; tidak melatih foundation model dari awal.
- Checkpoint E2/E6/E7 asli dipasang secara privat dan tidak disertakan.
- Persyaratan lisensi upstream tetap berlaku, termasuk untuk bobot turunannya.

## Inter

- Font disimpan lokal, bukan diambil dari Google Fonts saat inference.
- Lisensi: SIL Open Font License 1.1.
- Berkas: `web/assets/fonts/Inter-Latin.woff2`, `OFL-Inter.txt`, `Inter-source.json`.

## Perangkat lunak dan bantuan desain

Streamlit, PyTorch, Transformers, NumPy, pandas, Pillow, Playwright dan FFmpeg
tetap mengikuti lisensi upstream masing-masing. Panduan UI UX Pro Max digunakan
pada pengembangan lokal; paket skill tidak didistribusikan di repository ini.

## Video

Kode motion graphics dan sintesis musik tersedia pada `demo/nyawang_intro/`.
Komposisi musik dibuat secara sintetis tanpa mengambil sampel rekaman lagu.
Video jadi tidak disertakan karena menampilkan citra dan screenshot penelitian.
Tidak ada footage SIAGA, foto tim lain, atau audio referensi yang disalin.
