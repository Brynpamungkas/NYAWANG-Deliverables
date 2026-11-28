"""NYAWANG: image-first screening workspace with original-model OEM examples."""
from datetime import datetime, timezone
import hashlib
import html
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import torch

from examples import SAMPLE_MODE, UPLOAD_MODE, example_catalog, load_examples
from model import (
    BASE_DIR, CLASS_LABELS, CLASS_NAMES, COLORS, EXPECTED_SHA256,
    MAX_FILES, MAX_TOTAL_BYTES, MAX_TOTAL_PIXELS, TILE_SIZE,
    CheckpointError, ImageValidationError, checkpoint_path, decode_image, load_runner,
)
from screening import (
    BUILT_UP, QUALITY, csv_export, color_mask, efficiency_simulation,
    heatmap, overlay_image, png_export, rank_locations, safe_filename, visit_count,
)
import ui
from review import REVIEW_STATES, review_frame, worksheet_html

PREPARE = "01 · Persiapan"
REVIEW = "02 · Telaah"
PLAN = "03 · Rencana"
METHOD = "Panduan"

st.set_page_config(page_title="NYAWANG · Pra-survei perkotaan", page_icon="◈", layout="wide")
ui.inject_styles()


@st.cache_resource(show_spinner=False)
def cached_model(path: str, size: int, mtime_ns: int):
    """Cache weights only, never user imagery or results."""
    del size, mtime_ns
    return load_runner(Path(path))


def clear_session():
    source = st.session_state.get("source_mode", SAMPLE_MODE)
    next_nonce = st.session_state.get("upload_nonce", 0) + 1
    st.session_state.clear()
    st.session_state.update(upload_nonce=next_nonce, source_mode=source)
    if source == SAMPLE_MODE:
        st.session_state["sample_ids"] = []


def switch_workspace(tab):
    st.session_state["workspace"] = tab


def save_review(key):
    reviews = st.session_state.setdefault("_field_reviews", {})
    previous = reviews.get(key, {})
    reviews[key] = {
        "status": st.session_state.get(f"review_state_{key}", previous.get("status", REVIEW_STATES[0])),
        "note": st.session_state.get(f"review_note_{key}", previous.get("note", "")),
    }


def label_text(value: str, fallback: str) -> str:
    text = "".join(character for character in value if character.isprintable()).strip()
    return (text or fallback)[:80]


def uploaded_inputs(files):
    if len(files) > MAX_FILES:
        st.error(f"Maksimum {MAX_FILES} citra per analisis. Hapus beberapa berkas.")
        return [], False
    if sum(file.size for file in files) > MAX_TOTAL_BYTES:
        st.error("Total unggahan melebihi 40 MiB. Hapus beberapa berkas.")
        return [], False
    previous = st.session_state.get("_decoded", {})
    current, items, seen = {}, [], set()
    for upload in files:
        data = upload.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        filename = upload.name.replace("\\", "/").split("/")[-1]
        if digest in seen:
            st.warning(f"{filename}: citra identik sudah ada; tidak dihitung sebagai lokasi baru.")
            continue
        seen.add(digest)
        try:
            rgb = previous[digest] if digest in previous else decode_image(data)
        except ImageValidationError as error:
            st.error(f"{filename}: {error}")
            continue
        current[digest] = rgb
        items.append({
            "id": f"upload:{filename.casefold()}:{digest}", "filename": filename, "digest": digest,
            "rgb": rgb, "default_name": Path(filename).stem, "source": "Citra unggahan Anda",
        })
    st.session_state["_decoded"] = current
    return items, within_pixel_budget(items)


def within_pixel_budget(items):
    if sum(item["rgb"].shape[0] * item["rgb"].shape[1] for item in items) > MAX_TOTAL_PIXELS:
        st.error("Total citra melebihi 8.388.608 piksel. Kurangi jumlah citra; tidak ada resize otomatis.")
        return False
    return True


def usage_guide():
    with st.expander("Cara pakai dan arti prioritas", expanded=False):
        st.markdown(
            "**Cara menggunakan website**\n\n"
            "1. Pilih **Contoh OpenEarthMap** untuk langsung mencoba, atau **Unggah citra** RGB berizin.\n"
            "2. Klik **Analisis Prioritas Survei** pada Persiapan. E7 memetakan citra tanpa training ulang.\n"
            "3. Pada **Telaah citra**, bandingkan RGB dan keluaran model, lihat komposisi, lalu catat hasil telaah.\n"
            "4. Pada **Rencana**, pilih tujuan skrining dan anggaran kunjungan yang sesuai pekerjaan.\n"
            "   Kuota dibulatkan ke atas: 10 lokasi × 30% = 3 kunjungan.\n"
            "5. Tinjau urutan, simulasi sumber daya, lalu unduh CSV, PNG, atau lembar pra-survei siap cetak.\n\n"
            "**Mengapa area terbangun diprioritaskan?**\n\n"
            "Hanya pada tujuan **Area terbangun**, pertanyaannya adalah: *lokasi mana yang paling banyak "
            "memuat bangunan, jalan, dan perkerasan?* Karena itu proporsi ketiganya diurutkan dari tertinggi. "
            "Contoh penggunaan: skrining awal lokasi untuk pemeriksaan lingkungan terbangun atau infrastruktur. "
            "**Banyak bangunan tidak otomatis berarti berbahaya, miskin, kumuh, atau lebih membutuhkan survei.**\n\n"
            "Jika tujuannya **memeriksa hasil model yang paling tidak pasti**, pilih **Kendali mutu prediksi**. "
            "Urutannya memakai entropy tertinggi, bukan proporsi bangunan. Ini prioritas verifikasi prediksi, "
            "bukan penilaian tingkat masalah suatu wilayah.\n\n"
            "**Fungsi yang tersedia:** segmentasi delapan kelas, overlay, persentase tutupan lahan, peta "
            "confidence dan entropy, pemeringkatan sesuai tujuan/kuota, unduh CSV/PNG, dan simulasi biaya/jam-orang.\n\n"
            "Jika sasaran Anda adalah kebutuhan survei lapangan yang sesungguhnya, diperlukan kriteria "
            "pekerjaan, data pendukung, dan penilaian petugas. Dua skor ini belum merupakan label kebutuhan "
            "survei yang divalidasi. **Belum Diprioritaskan bukan berarti aman atau tidak perlu diperiksa.**"
        )


def evidence_panel():
    with st.expander("Tentang model dan batas penggunaan"):
        evidence_path = BASE_DIR / "assets/research_evidence.json"
        if evidence_path.is_file():
            evidence = json.loads(evidence_path.read_text())
            st.markdown(
                "**E7 Full Fine-Tuning, DINOv3 ViT-S/16**. Checkpoint asli epoch 11, "
                "Save Version 12; evaluasi berhasil direproduksi di Save Version 16.\n\n"
                f"- Test mIoU **{evidence['test_mIoU'] * 100:.2f}%**, pixel accuracy "
                f"**{evidence['test_pixel_accuracy'] * 100:.2f}%**.\n"
                f"- MAE area terbangun **{evidence['built_up_MAE_pp']:.2f} poin persentase**; "
                f"Spearman **{evidence['built_up_spearman']:.4f}**.\n"
                f"- Proksi kuartil area terbangun tertinggi: **{evidence['proxy_hits']}/{evidence['proxy_targets']} "
                f"target** pada **{evidence['proxy_budget']}/{evidence['test_images']} citra**."
            )
        else:
            st.info("Berkas bukti penelitian belum terpasang; angka penelitian tidak ditampilkan.")
        st.markdown(
            "Hasil OpenEarthMap ini **eksploratif**, bukan validasi kebutuhan survei lapangan atau "
            "generalisasi wilayah Indonesia. Contoh yang tersedia berasal dari dataset penelitian, "
            "bukan holdout independen. Angka penelitian bukan confidence gambar yang sedang Anda lihat.\n\n"
            "Confidence dan entropy adalah diagnostik mentah, **belum dikalibrasi**. Proporsi di aplikasi "
            "memakai seluruh piksel RGB; penelitian memakai piksel referensi berlabel. Proporsi piksel "
            "bukan luas fisik tanpa geometri dan resolusi. Aplikasi tidak menentukan kemiskinan, "
            "status kumuh, atau kelayakan hunian.\n\n"
            "Sumber contoh: **OpenEarthMap**, mirror privat `brynpamungkas/openearthmap`. Hak tiap sumber "
            "regional perlu diperiksa sebelum redistribusi. Contoh lokal dan screenshotnya tidak otomatis "
            "disertakan ke paket source atau image Docker publik."
        )
        st.caption("Metode sesuai paper final Bagian IV dan V-D: ranking area terbangun dan entropy dipisahkan. "
                   "Tidak menggunakan skor campuran heuristik sebagai hasil skrining teruji.")
        st.code(EXPECTED_SHA256, language=None)
        st.caption("SHA-256 diperiksa sebelum weights_only=True dan strict=True. Tile 512×512, tanpa overlap, "
                   "padding tepi, resolusi asli. Tidak ada training atau download pretrained weights.")
        st.markdown("**BAA — Institut Teknologi Bandung**  \n"
                    "Bryan Pamungkas Prahara · Aufa Tatsbita Zahra · Aziza Dharma Putri")


def simulation_panel(n, k, mode):
    with st.expander("Simulasi biaya dan jam-orang"):
        st.caption("Simulasi input pengguna, bukan penghematan lapangan yang telah terbukti. "
                   "Asumsi biaya/jam per lokasi tetap dan cakupan pemeriksaan tetap terjaga.")
        if mode == QUALITY:
            st.info("Jalur kendali mutu memprioritaskan telaah prediksi, bukan otomatis kunjungan lapangan. "
                    "Gunakan skenario biaya kunjungan ini hanya jika verifikasi memang perlu dilakukan di lokasi.")
        a, b = st.columns(2)
        with a:
            cost = st.number_input("Biaya survei per lokasi (Rp)", min_value=0.0, value=0.0, step=10000.0)
            hours = st.number_input("Jam-orang per lokasi", min_value=0.0, value=0.0, step=0.5)
        with b:
            sc = st.number_input("Biaya screening awal — total (Rp)", min_value=0.0, value=0.0, step=10000.0)
            sh = st.number_input("Jam-orang screening awal — total", min_value=0.0, value=0.0, step=0.5)
        values = efficiency_simulation(n, k, cost, hours, sc, sh)
        money = lambda value: f"Rp {value:,.0f}".replace(",", ".")
        st.write(f"Tanpa prioritisasi ({n} kunjungan): **{money(values['cost_without'])}**. "
                 f"Dengan prioritisasi ({k} kunjungan + screening): **{money(values['cost_with'])}**.")
        st.write(f"Potensi selisih biaya: **{money(values['cost_difference'])}**. "
                 f"Jam-orang: **{values['hours_without']:g} → {values['hours_with']:g}**, "
                 f"selisih **{values['hours_difference']:g}**.")
        if values["cost_difference"] < 0 or values["hours_difference"] < 0:
            st.info("Selisih negatif berarti biaya atau jam-orang justru bertambah.")
        st.caption("C₀ = Nc; C₁ = Kc + Cₛ. H₀ = Nh; H₁ = Kh + Hₛ. Kuota bukan alasan melewatkan pemeriksaan wajib.")


def prepare_ranking(items, names, mode, budget):
    records = []
    for item in items:
        result = st.session_state["analysis"]["results"][item["id"]]
        row = {
            "id": item["id"], "name": names[item["id"]], "filename": item["filename"],
            "source": item["source"], "image_sha256": item["digest"],
            "width": item["rgb"].shape[1], "height": item["rgb"].shape[0],
            "built_up_fraction": result.built_up_fraction,
            "mean_confidence": float(result.confidence.mean(dtype=np.float64)),
            "mean_entropy": float(result.entropy.mean(dtype=np.float64)),
            "checkpoint_sha256": EXPECTED_SHA256,
        }
        row.update({f"{label}_fraction": float(value) for label, value in zip(CLASS_NAMES, result.fractions)})
        records.append(row)
    return rank_locations(records, mode, **budget)


def controls():
    st.markdown("## Siapkan wilayah")
    source = st.radio("Sumber citra", [SAMPLE_MODE, UPLOAD_MODE], horizontal=True, key="source_mode")
    permission = True
    if source == SAMPLE_MODE:
        try:
            catalog = [row for row in example_catalog() if row["available"]]
        except (OSError, ValueError) as error:
            catalog = []
            st.error(f"Katalog contoh tidak dapat dibaca ({type(error).__name__}).")
        choices = {row["id"]: row for row in catalog}
        if choices:
            if "sample_ids" in st.session_state:
                filtered = [key for key in st.session_state["sample_ids"] if key in choices]
                if filtered != st.session_state["sample_ids"]:
                    st.session_state["sample_ids"] = filtered
                defaults = {}
            else:
                defaults = {"default": list(choices)[:3]}
            ids = st.multiselect("Lokasi contoh", list(choices),
                                 format_func=lambda key: choices[key]["title"], key="sample_ids", **defaults)
            items, errors = load_examples(ids)
            for error in errors:
                st.warning(error)
        else:
            items = []
            st.info("Contoh belum terpasang di server ini. Unggah citra, atau pasang folder NYAWANG_SAMPLE_DIR.")
        st.caption("Citra asli OpenEarthMap. Tidak perlu upload; hasil dihitung oleh model setelah Anda mulai analisis.")
        input_ok = within_pixel_budget(items)
    else:
        uploads = st.file_uploader("Unggah citra udara atau satelit RGB", type=["png", "jpg", "jpeg", "tif", "tiff"],
                                   accept_multiple_files=True, key=f"uploads_{st.session_state.get('upload_nonce', 0)}")
        items, input_ok = uploaded_inputs(uploads)
        permission = st.checkbox("Saya memiliki izin menggunakan citra ini untuk analisis.", key="image_permission")
    names = {item["id"]: item["default_name"] for item in items}
    if items and source == UPLOAD_MODE:
        with st.expander("Nama lokasi (opsional)"):
            for item in items:
                value = st.text_input(item["filename"], value=item["default_name"], max_chars=80,
                                      key=f"name_{item['id']}")
                names[item["id"]] = label_text(value, item["default_name"])
    path = checkpoint_path()
    if not path.is_file():
        st.error("Checkpoint E7 asli belum terpasang. Atur NYAWANG_CHECKPOINT atau salin checkpoints/E7_full_best.pt. "
                 "Tidak ada prediksi pengganti/dummy.")
    st.caption(f"{len(items)} wilayah siap dipetakan · resolusi citra dipertahankan.")
    run = st.button("Analisis Prioritas Survei", type="primary", width="stretch", key="analyze",
                    disabled=not (items and input_ok and permission and path.is_file()),
                    on_click=switch_workspace, args=(REVIEW,))
    with st.expander("Batas berkas dan privasi"):
        st.caption("Maks. 8 citra; 15 MiB/citra; total 40 MiB. Maks. 4.194.304 piksel/citra, "
                   "sisi 4.096 piksel, total 8.388.608 piksel. RGB 8-bit; tidak ada resize otomatis.")
        st.caption("Unggahan hanya di memori sesi server ini, bukan dikirim ke layanan pihak ketiga "
                   "atau disimpan ke disk. Model tetap E7 terlatih; tidak ada training ulang.")
    return source, items, names, input_ok, run


def planning_controls(n):
    st.markdown("### Dasar pemeriksaan")
    mode = st.selectbox("Tujuan skrining", [BUILT_UP, QUALITY], key="screening_mode")
    st.caption("Mencari proporsi bangunan + jalan + perkerasan tertinggi; bukan ukuran bahaya atau kebutuhan survei."
               if mode == BUILT_UP else
               "Memverifikasi prediksi paling tidak pasti; bukan mencari wilayah dengan masalah paling parah.")
    kind = st.radio("Jenis anggaran", ["Persentase", "Jumlah lokasi"], horizontal=True)
    if kind == "Persentase":
        percentage = st.slider("Kapasitas pemeriksaan (%)", 0, 100, 30, step=1)
        budget = {"fraction": percentage / 100}
    else:
        count = st.number_input("Jumlah lokasi untuk dikunjungi", min_value=0, max_value=max(1, n),
                                value=math.ceil(n * 0.3), step=1, key=f"budget_count_{n}", disabled=n == 0)
        budget = {"count": min(int(count), n)}
    k = visit_count(n, **budget)
    st.markdown(f'<div class="ny-quota"><strong>{k}</strong><span>pemeriksaan dari {n} wilayah</span></div>',
                 unsafe_allow_html=True)
    st.caption("Jalur terbangun mengalokasikan kunjungan sesuai indikator fisik. Jalur kendali mutu "
               "mengalokasikan peninjauan prediksi; tidak semua peninjauan memerlukan kunjungan lapangan.")
    return mode, budget


def analyze(items, signature):
    path = checkpoint_path()
    progress = st.progress(0.0, text="Memverifikasi model asli…")
    total = sum(math.ceil(item["rgb"].shape[0] / TILE_SIZE) * math.ceil(item["rgb"].shape[1] / TILE_SIZE)
                for item in items)
    results, completed = {}, 0
    try:
        with st.spinner("Memuat model E7 yang sudah dilatih…"):
            info = path.stat()
            runner = cached_model(str(path), info.st_size, info.st_mtime_ns)
        for index, item in enumerate(items, 1):
            def update(done, tiles, base=completed, current=index):
                progress.progress((base + done) / total,
                                  text=f"Lokasi {current}/{len(items)} · tile {done}/{tiles} · {base+done}/{total} selesai")
            result = runner.predict(item["rgb"], update)
            results[item["id"]] = result
            completed += result.tiles
        st.session_state["analysis"] = {
            "signature": signature, "results": results, "device": runner.device,
            "completed_at": datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"),
        }
        st.session_state["map_layer"] = "Overlay"
        progress.progress(1.0, text=f"Selesai · {completed} tile dianalisis model asli.")
    except (CheckpointError, ImageValidationError) as error:
        progress.empty()
        st.error(str(error))
    except (RuntimeError, MemoryError, OSError) as error:
        progress.empty()
        st.error(f"Analisis gagal ({type(error).__name__}). Kurangi ukuran/jumlah citra dan periksa perangkat. "
                 "Hasil parsial tidak dipakai sebagai prioritas.")


def render_canvas(items, names, ranked, source):
    if not items:
        ui.empty_canvas()
        return
    ids = [item["id"] for item in items]
    if st.session_state.get("review_location") not in ids:
        st.session_state["review_location"] = ids[0]
    has_results = ranked is not None
    if not has_results:
        st.session_state["map_layer"] = "Citra asli"
    first, second = st.columns([1.5, 1])
    with first:
        selected = st.selectbox("Lihat hasil lokasi" if has_results else "Lokasi yang ditinjau", ids,
                                format_func=lambda key: names[key], key="review_location")
    with second:
        layer = st.selectbox("Tampilan citra", ["Citra asli", "Segmentasi", "Overlay", "Confidence", "Entropy"],
                             key="map_layer", disabled=not has_results)
    item = next(item for item in items if item["id"] == selected)
    result = st.session_state["analysis"]["results"][selected] if has_results else None
    rgb = item["rgb"]
    image = rgb
    if result is not None:
        image = {
            "Citra asli": lambda: rgb, "Segmentasi": lambda: color_mask(result.mask),
            "Overlay": lambda: overlay_image(rgb, result.mask),
            "Confidence": lambda: heatmap(result.confidence, "confidence"),
            "Entropy": lambda: heatmap(result.entropy, "entropy"),
        }[layer]()
    source_text = f"OpenEarthMap / {item['sample_id']}" if source == SAMPLE_MODE else item["filename"]
    images, details = st.columns([2.5, 1], gap="large")
    with images:
        original, prediction = st.columns(2)
        with original:
            ui.image_canvas(rgb, title="Referensi · " + names[selected], layer="Citra asli", source=source_text,
                            native_size=(rgb.shape[1], rgb.shape[0]), reference=True)
        with prediction:
            ui.image_canvas(image, title=names[selected], layer=layer, source=source_text,
                            native_size=(rgb.shape[1], rgb.shape[0]))
        if result is not None:
            row = ranked[ranked.id == selected].iloc[0]
            ui.metrics(row.built_up_fraction, row.mean_confidence, row.mean_entropy)
    with details:
        with st.container(key="review_details"):
            st.markdown("### Komposisi wilayah")
            if result is not None:
                ui.composition(result.fractions, CLASS_LABELS, COLORS)
                st.caption("Persentase seluruh piksel RGB, bukan luas fisik. "
                           "Confidence dan entropy mentah belum dikalibrasi.")
                st.markdown("### Telaah petugas")
                record = st.session_state.get("_field_reviews", {}).get(selected, {})
                status = record.get("status", REVIEW_STATES[0])
                st.selectbox("Status telaah", REVIEW_STATES, index=REVIEW_STATES.index(status),
                             key=f"review_state_{selected}", on_change=save_review, args=(selected,))
                st.text_area("Catatan pemeriksaan", value=record.get("note", ""), max_chars=2000,
                             placeholder="Contoh: cek batas jalan; perlu citra yang lebih baru.",
                             key=f"review_note_{selected}", on_change=save_review, args=(selected,))
                st.caption("Catatan sesi ini tidak mengubah skor atau urutan model. "
                           "Status telaah bukan bukti kunjungan lapangan.")
            else:
                st.caption("Komposisi dan catatan tersedia setelah analisis model selesai.")
    if result is None:
        st.caption("Pratinjau citra asli, bukan hasil prediksi. Mulai analisis melalui tab Persiapan.")
    else:
        if layer in ("Overlay", "Segmentasi"):
            legend = "".join(
                f'<span><i style="background:rgb({color[0]},{color[1]},{color[2]})" aria-hidden="true"></i>{label}</span>'
                for label, color in zip(CLASS_LABELS, COLORS)
            )
            st.markdown(f'<div class="ny-legend">{legend}</div>', unsafe_allow_html=True)
        elif layer == "Confidence":
            st.caption("Terang 0 → hijau 1. Confidence mentah, bukan jaminan prediksi benar.")
        elif layer == "Entropy":
            st.caption("Terang 0 → amber 1. Entropy prediktif ternormalisasi, bukan ukuran masalah sosial.")
        st.caption(f"Output {result.mask.shape[1]} × {result.mask.shape[0]} piksel · {result.tiles} tile "
                   f"· inference {result.elapsed_seconds:.1f} detik. Ukuran pratinjau tidak mengubah inference.")
        with st.expander("Rincian tutupan lahan · 8 kelas"):
            coverage = pd.DataFrame({"Kelas": CLASS_LABELS, "Persentase (%)": result.fractions * 100})
            st.dataframe(coverage, hide_index=True, width="stretch", column_config={
                "Persentase (%)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.2f%%"),
            })
            st.caption(f"Total {result.fractions.sum()*100:.2f}% dari seluruh piksel RGB, bukan luas fisik.")
        with st.expander("Unduh hasil lokasi · PNG"):
            prefix = safe_filename(names[selected])
            outputs = [
                ("Mask kelas asli", result.mask, "mask", True),
                ("Overlay segmentasi", overlay_image(rgb, result.mask), "overlay", False),
                ("Peta confidence", heatmap(result.confidence, "confidence"), "confidence", False),
                ("Peta entropy", heatmap(result.entropy, "entropy"), "entropy", False),
            ]
            for label, array, suffix, semantic in outputs:
                st.download_button(label, png_export(array, semantic=semantic, kind=suffix),
                                   f"{prefix}_{suffix}.png", "image/png", on_click="ignore",
                                   key=f"png_{suffix}_{selected}")
            st.caption("Mask menyimpan ID 0–7, kelas, dan SHA model. PNG tidak membawa georeferensi TIFF sumber.")
    if source == SAMPLE_MODE:
        st.markdown('<p class="ny-source-label">Sumber: OpenEarthMap, mirror privat akun pengguna. '
                    'Contoh dataset penelitian, bukan validasi wilayah independen. Hak citra regional '
                    'perlu diperiksa sebelum redistribusi.</p>', unsafe_allow_html=True)


def main():
    ui.header("cuda" if torch.cuda.is_available() else "cpu",
              compact=st.session_state.get("workspace", PREPARE) != PREPARE)
    prep, review, plan, method = st.tabs([PREPARE, REVIEW, PLAN, METHOD], key="workspace", on_change="rerun")
    with prep:
        panel, gallery = st.columns([1, 2.25], gap="large")
        with panel:
            with st.container(key="controls"):
                source, items, names, input_ok, run = controls()
        signature = hashlib.sha256((source + "|" + "|".join(sorted(item["id"] for item in items))).encode()).hexdigest()
        if "analysis" in st.session_state and st.session_state["analysis"]["signature"] != signature:
            st.session_state.pop("analysis")
            st.session_state.pop("_field_reviews", None)
            for key in list(st.session_state):
                if key.startswith(("review_state_", "review_note_")):
                    del st.session_state[key]
        with gallery:
            st.markdown('<p class="ny-section-label">Cakupan pengamatan</p>', unsafe_allow_html=True)
            st.markdown("## Mulai dari wilayah yang ingin dipahami.")
            st.caption("Contoh asli dari penelitian siap dicoba. Unggah citra Anda untuk konteks pekerjaan sendiri. "
                       "Kartu adalah pratinjau; hasil model hanya muncul setelah analisis.")
            ui.input_gallery(items, names, analyzed="analysis" in st.session_state)
            st.markdown('<div class="ny-note"><strong>Bukan pelabelan masalah wilayah.</strong> '
                        'NYAWANG menyediakan informasi fisik awal untuk dipadukan dengan data sosial, '
                        'sanitasi, dan observasi petugas. Keputusan tetap membutuhkan verifikasi.</div>',
                        unsafe_allow_html=True)
    # All four tabs render on every rerun so inputs/results remain session-local and
    # changing tabs cannot silently reset the source, budget, or uploaded files.
    with plan:
        st.markdown("## Susun rencana pemeriksaan")
        planning, output = st.columns([1, 2.25], gap="large")
        with planning:
            with st.container(key="plan_controls"):
                mode, budget = planning_controls(len(items))
    with review:
        st.markdown("## Telaah sebelum menetapkan kunjungan.")
        if run:
            analyze(items, signature)
        ranked = prepare_ranking(items, names, mode, budget) if "analysis" in st.session_state and items and input_ok else None
        if ranked is None:
            st.info("Belum ada hasil analisis. Siapkan citra dan mulai analisis pada tab Persiapan.")
        else:
            st.caption("Bandingkan pengamatan asli dengan keluaran E7. Catat temuan dan hal yang memerlukan data tambahan.")
        render_canvas(items, names, ranked, source)
        if ranked is not None:
            st.button("Lanjut ke rencana pemeriksaan", type="primary", on_click=switch_workspace, args=(PLAN,))
    with plan:
        with output:
            if ranked is not None:
                analysis = st.session_state["analysis"]
                k = int(ranked.budget_k.iloc[0])
                reviews = st.session_state.get("_field_reviews", {})
                reviewed = sum(reviews.get(item["id"], {}).get("status") == "Sudah ditelaah" for item in items)
                ui.plan_summary(len(items), k, reviewed)
                st.markdown("## Hasil prioritas")
                st.write("**Tujuan urutan ini:** " + (
                    "pemeriksaan area dengan proporsi terbangun tertinggi." if mode == BUILT_UP
                    else "verifikasi hasil model dengan ketidakpastian tertinggi."
                ))
                st.caption(f"{len(items)} lokasi dianalisis · kuota {k} pemeriksaan · perangkat {analysis['device'].upper()} · "
                           f"selesai {analysis['completed_at']}. Mengubah tujuan atau anggaran tidak menjalankan inference ulang.")
                if len(items) == 1:
                    st.info("Hanya satu citra: seluruh indikator ditampilkan, tetapi peringkat relatif memerlukan "
                            "lokasi pembanding. Tidak ada ambang kebutuhan survei absolut yang telah divalidasi.")
                ui.ranking_list(ranked)
                st.caption("Draf algoritmik untuk ditinjau petugas, bukan rute perjalanan atau keputusan otomatis. "
                           "Belum Diprioritaskan bukan berarti aman atau tidak membutuhkan survei. "
                           "Data tidak memuat koordinat untuk menyusun rute geografis.")
                frame = review_frame(ranked, reviews)
                st.markdown("### Bawa hasil ke tahap berikutnya")
                st.caption("Unduhan mencakup indikator, alasan urutan, status telaah, dan catatan Anda. "
                           "Lembar HTML dapat dibuka di browser lalu dicetak atau disimpan sebagai PDF.")
                csv_col, sheet_col = st.columns(2)
                with csv_col:
                    st.download_button("Unduh daftar prioritas · CSV", csv_export(frame), "NYAWANG_prioritas.csv",
                                       "text/csv", on_click="ignore", key="ranking_csv")
                with sheet_col:
                    st.download_button("Unduh lembar pra-survei", worksheet_html(frame, analysis["completed_at"]),
                                       "NYAWANG_lembar_pra_survei.html", "text/html", on_click="ignore")
                simulation_panel(len(items), k, mode)
                st.button("Hapus citra dan hasil sesi", on_click=clear_session)
            else:
                st.markdown('<div class="ny-canvas-empty"><strong>Rencana dimulai dari hasil pengamatan.</strong>'
                            '<p>Analisis citra di Persiapan, telaah hasilnya, lalu susun kuota pemeriksaan di sini. '
                            'Tidak ada ranking atau angka prediksi contoh yang dibuat-buat.</p></div>',
                            unsafe_allow_html=True)
    with method:
        st.markdown('<section class="ny-paper"><h2>Performa model → informasi wilayah → keputusan pra-survei.</h2>'
                    '<p>Visi paper NYAWANG adalah menghubungkan pemetaan tutupan lahan, ketelitian indikator, '
                    'dan pemeriksaan dengan sumber daya terbatas. Bukan hanya menampilkan mask segmentasi, '
                    'dan bukan mengklasifikasikan kelayakan hunian.</p></section>', unsafe_allow_html=True)
        usage_guide()
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("### Jalur 1 / Indikator area terbangun")
            st.write("Bangunan + jalan + perkerasan → urutan menurun → Top-K sesuai kapasitas. "
                     "Ini proksi untuk pekerjaan yang menargetkan lingkungan terbangun, bukan indeks kebutuhan sosial.")
        with right:
            st.markdown("### Jalur 2 / Kendali mutu prediksi")
            st.write("Entropy prediktif rata-rata → urutan menurun → hasil yang ditelaah lebih dulu. "
                     "Jalur ini menargetkan ketidakpastian model. Skornya tidak dicampur dengan indikator terbangun.")
        evidence_path = BASE_DIR / "assets/research_evidence.json"
        if evidence_path.is_file():
            evidence = json.loads(evidence_path.read_text())
            st.markdown("### Landasan penelitian, bukan hasil sesi ini")
            st.caption("Paper final, Bagian V–VI · evaluasi OEM eksploratif. "
                       "Angka ini bukan confidence citra yang Anda unggah atau bukti penghematan lapangan.")
            facts = [
                (f"{evidence['test_mIoU'] * 100:.2f}%", "mIoU uji eksploratif", f"{evidence['test_images']} citra · E7"),
                (f"{evidence['built_up_MAE_pp']:.2f} pp", "MAE indikator terbangun", "Selisih proporsi prediksi vs referensi"),
                (f"{evidence['proxy_hits']}/{evidence['proxy_targets']}", "target proksi tercakup",
                 f"Kuota {evidence['proxy_budget']}/{evidence['test_images']} citra, bukan label kebutuhan survei"),
            ]
            st.markdown('<div class="ny-summary">' + "".join(
                f"<div><small>{label}</small><strong>{value}</strong><small>{detail}</small></div>"
                for value, label, detail in facts) + "</div>", unsafe_allow_html=True)
        evidence_panel()
    st.markdown('<div class="ny-foot">NYAWANG · BAA — Institut Teknologi Bandung<br>'
                'Pendukung skrining awal, bukan pengganti verifikasi lapangan.</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
