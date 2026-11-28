# Metode dan batas interpretasi

## Segmentasi

E7 full fine-tuning menggunakan DINOv3 ViT-S/16 dan decoder asli checkpoint.
Verifikasi SHA-256 dilakukan sebelum pemuatan; state dimuat dengan
`weights_only=True` dan `strict=True`.

Citra RGB 8-bit diproses dalam tile **512 × 512**, tanpa overlap dan tanpa resize
seluruh citra. Padding tepi dipotong kembali ke ukuran asli. Delapan kelas:
lahan terbuka, rumput, perkerasan, jalan, pohon, air, pertanian dan bangunan.

Proporsi aplikasi dihitung atas seluruh piksel RGB. Evaluasi penelitian memakai
piksel referensi berlabel; kedua penyebut tersebut tidak boleh disamakan diam-diam.

## Dua jalur skrining

**Indikator area terbangun**

```text
built_up = fraction(building) + fraction(road) + fraction(pavement)
```

Urutan menurun; relevan untuk tugas yang menargetkan lingkungan terbangun.
Skor bukan penilaian bahaya atau kebutuhan sosial.

**Kendali mutu prediksi**

Rata-rata entropy prediktif ternormalisasi diurutkan menurun. Tujuannya meninjau
prediksi yang paling tidak pasti. Ketidakpastian bukan ukuran tingkat masalah
suatu wilayah, dan telaah prediksi tidak otomatis berarti survei lapangan.

Kedua skor tidak dicampur. Ikatan skor diurutkan menurut ID secara deterministik.
Kuota dihitung dengan pembulatan ke atas; pilihan 0% dan 100% didukung.
Satu citra hanya memberikan indikator, bukan pembandingan relatif yang bermakna.

## Telaah manusia

Status dan catatan adalah input pengguna per citra dalam memori sesi server.
Tidak memodifikasi mask, confidence, entropy, skor atau urutan model.
Status “Sudah ditelaah” bukan bukti kunjungan atau validasi lapangan.

## Biaya dan jam-orang

```text
C0 = N × biaya_per_lokasi
C1 = K × biaya_per_lokasi + biaya_skrining
H0 = N × jam_per_lokasi
H1 = K × jam_per_lokasi + jam_skrining
```

Selisih adalah skenario bersyarat berdasarkan input pengguna. Cakupan kebutuhan
pemeriksaan harus tetap terjaga. Tidak ada klaim penghematan lapangan tervalidasi.

## Bukti dan keterbatasan

- E7 dipilih berdasarkan validasi, epoch terbaik 11.
- Test mIoU 61,11% pada 528 citra / 15 wilayah OEM bersifat eksploratif.
- MAE indikator terbangun 1,96 poin persentase mengukur galat komposisi,
  bukan luas meter persegi atau kebutuhan survei.
- Confidence dan entropy mentah belum dikalibrasi.
- Data uji pernah ditinjau pada pengembangan sebelumnya.
- Hasil ini tidak membuktikan generalisasi Indonesia atau efektivitas kunjungan.
- Tidak ada inferensi kemiskinan, kekumuhan, kelayakan hunian, jumlah bangunan,
  luas fisik, koordinat palsu, atau optimasi rute dari citra tanpa geometri.

Rujukan angka: `results/tables/`, `web/assets/research_evidence.json`,
dan paper final yang diserahkan terpisah.
