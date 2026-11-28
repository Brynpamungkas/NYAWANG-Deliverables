# Panduan deliverables

## Paket publik

Target Vercel ada di root (`app.py`, `backend/`, `frontend/`, dan konfigurasi
build/dependency). Implementasi Streamlit dipertahankan di `web/`.

1. `web/`: implementasi web v4 dan tes.
2. `notebooks/NYAWANG_BAA_Final_Research_Kaggle.ipynb`: source notebook,
   tanpa output, attachment gambar atau tabel kontak pribadi.
3. `results/tables/`: tabel evaluasi agregat asli E2/E6/E7.
4. `demo/nyawang_intro/`: HTML motion graphics, persiapan aset dan renderer.
5. `docs/`, README, manifest dan pemberitahuan lisensi.

File notebook asli tidak ditimpa. Perubahan salinan publik dicatat dalam
`notebooks/PUBLIC_EXPORT.json`; sel kode komputasi dipertahankan.

## Artefak yang diserahkan terpisah

| Artefak | Nama berkas | Alasan terpisah |
|---|---|---|
| Paper final | `NYAWANG_BAA_IEEE_FINAL_SUBMISSION.pdf` | Memuat citra penelitian |
| Video demo | `NYAWANG_PENGANTAR_DEMO_FINAL.mp4` | Memuat citra/screenshot penelitian |
| ZIP source lokal | `NYAWANG_Web_Source_v4.zip` | Arsip penyerahan lokal historis; source publik portabel ada di `web/` |

Nama, ukuran dan SHA-256 tercatat dalam `../deliverables.json`. Manifest bukan
tautan unduhan. Reviewer memperoleh artefak terpisah langsung dari penulis,
sesuai izin penggunaan dan akses yang berlaku.

Checkpoint, kredensial dan data mentah tidak menjadi bagian paket publik.
Tidak ada rilis GitHub yang mengunggah ulang material tersebut secara otomatis.

## Verifikasi setelah clone

```bash
python3 scripts/verify_public_bundle.py
```

Pemeriksaan memastikan struktur wajib, notebook tanpa attachment/output,
tidak ada file model/citra/video yang dilarang, dan tidak ada pola kredensial
yang dikenali. Ini pemeriksaan preventif, bukan jaminan legal atas seluruh isi.

## Jika akan mempublikasikan paper/video

Pastikan hak setiap citra regional, atribusi dan persetujuan penulis telah
diselesaikan. Baru setelah itu tambahkan artefak atau tautan publik yang
benar-benar tersedia; jangan mengganti status manifest sebelum publikasi nyata.
