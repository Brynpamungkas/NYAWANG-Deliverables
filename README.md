# NYAWANG — Submission CAC 2026

**GeoAI untuk skrining pra-survei perkotaan**<br>
Tim BAA · Institut Teknologi Bandung

## Berkas untuk juri

| Berkas | Akses |
|---|---|
| Paper final (`NYAWANG_Paper.pdf`) | Di paket `NYAWANG_Submission.zip` yang diserahkan langsung kepada juri |
| **[Notebook riset](NYAWANG_Notebook.ipynb)** | Audit data, EDA, dan evaluasi. Salinan publik tanpa lampiran gambar; notebook asli tersedia di paket submission. |
| Video demo (`NYAWANG_Video_Demo.mp4`) | Di paket submission bersama paper |
| [Hasil evaluasi](NYAWANG_Hasil_Evaluasi.csv) dan [galat indikator](NYAWANG_Hasil_Indikator.csv) | Tabel agregat pendukung |

## Ringkasan penelitian

NYAWANG memakai DINOv3 untuk memetakan delapan kelas tutupan lahan dari citra udara.
Informasi tersebut mendukung dua tujuan pemeriksaan yang terpisah: meninjau wilayah
dengan proporsi area terbangun tertinggi dan menelaah prediksi yang paling tidak pasti.

E7 dipilih berdasarkan **mIoU validasi 65,28%**. Pada uji eksploratif OpenEarthMap
(528 citra dari 15 wilayah), E7 mencapai **mIoU 61,11%** dan galat absolut rata-rata
indikator area terbangun **1,96 poin persentase**. Hasil ini mendukung skrining awal;
keputusan survei tetap memerlukan verifikasi petugas.

**Tim:** Bryan Pamungkas Prahara · Aufa Tatsbita Zahra · Aziza Dharma Putri

**Atribusi:** [OpenEarthMap](https://open-earth-map.org/) ·
[DINOv3](https://github.com/facebookresearch/dinov3).
Paper dan video diserahkan terpisah karena memuat citra penelitian dengan ketentuan
distribusi regional. Menyediakan salinan publik ini tidak mengubah lisensi sumber
atau memberikan lisensi open-source untuk kode proyek.
