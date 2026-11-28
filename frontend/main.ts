import "./styles.css";
import { CLASSES, COLORS, csv, escape as e, filename, number, percent, quota, rank,
  REVIEW_STATES, SHA, validateAnalysis, worksheet } from "./domain.ts";
import type { Analysis, ImageKey, Mode, ReviewStatus } from "./domain.ts";

type Example = { id: string; title: string; width: number; height: number; available: boolean; source: string };
type Input = { id: string; name: string; preview: string; file?: File; sample?: Example };
type Health = { model_configured: boolean; access_code_required: boolean };
const app = document.querySelector<HTMLDivElement>("#app")!;
const mark = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M3 9V4a1 1 0 0 1 1-1h5M15 3h5a1 1 0 0 1 1 1v5M21 15v5a1 1 0 0 1-1 1h-5M9 21H4a1 1 0 0 1-1-1v-5"/><path d="m7 14 5-7 5 7-5 3-5-3Z"/></svg>`;
const steps = ["Persiapan", "Telaah citra", "Rencana", "Panduan"];
const state = {
  step: 0, source: "samples", catalog: [] as Example[], items: [] as Input[],
  results: [] as Analysis[], selected: "", layer: "overlay" as ImageKey,
  health: null as Health | null, accessCode: "", permission: false, busy: false, loading: false,
  status: "Menghubungkan ke API…", error: "", mode: "built" as Mode,
  budgetKind: "percentage" as "percentage" | "count", capacity: 30, count: 0, generation: 0,
  cost: 0, hours: 0, screeningCost: 0, screeningHours: 0,
};
let controller: AbortController | null = null;
const headers = () => ({ "X-Nyawang-Access-Code": state.accessCode });
function releaseInputs() {
  for (const item of state.items) if (item.preview.startsWith("blob:")) URL.revokeObjectURL(item.preview);
}
function invalidate() { state.results = []; state.selected = ""; state.error = ""; }
function errorMessage(error: unknown) { return error instanceof Error ? error.message : "Permintaan gagal."; }
async function request(path: string, options: RequestInit = {}): Promise<Response> {
  const response = await fetch(path, { ...options, cache: "no-store",
    headers: { ...headers(), ...options.headers } });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Server menolak permintaan (HTTP ${response.status}).`);
  }
  return response;
}
async function connect() {
  const generation = ++state.generation;
  state.loading = true; state.error = ""; state.status = "Memeriksa konfigurasi…"; render();
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    if (!response.ok) throw new Error("API belum siap. Periksa deployment Python di Vercel.");
    const health = await response.json();
    if (generation !== state.generation) return;
    state.health = health;
    if (state.health!.access_code_required && !state.accessCode) {
      state.status = "Masukkan kode akses untuk memakai contoh dan model."; return;
    }
    const catalog = await (await request("/api/catalog")).json();
    if (generation !== state.generation) return;
    state.catalog = catalog;
    releaseInputs();
    state.items = [];
    if (state.source === "samples") {
      for (const sample of state.catalog.filter(row => row.available).slice(0, 3)) {
        let preview = "";
        try {
          preview = URL.createObjectURL(await (await request("/api/example?sample_id=" + encodeURIComponent(sample.id))).blob());
        } catch (error) { if (generation === state.generation) state.error = errorMessage(error); }
        if (generation !== state.generation) { if (preview) URL.revokeObjectURL(preview); return; }
        state.items.push({ id: sample.id, name: sample.title, sample, preview });
      }
    }
    state.status = state.health!.model_configured ? "E7 dikonfigurasi · diverifikasi saat analisis" : "Checkpoint E7 belum dipasang";
  } catch (error) {
    if (generation === state.generation) { state.error = errorMessage(error); state.status = "Koneksi belum siap"; }
  } finally {
    if (generation === state.generation) { state.loading = false; render(); }
  }
}
async function chooseSample(id: string, checked: boolean) {
  const generation = ++state.generation;
  invalidate();
  if (!checked) {
    const item = state.items.find(row => row.id === id);
    if (item?.preview.startsWith("blob:")) URL.revokeObjectURL(item.preview);
    state.items = state.items.filter(row => row.id !== id); render(); return;
  }
  state.loading = true; state.status = "Memverifikasi dan menyiapkan contoh…"; render();
  try {
    const sample = state.catalog.find(row => row.id === id)!;
    const blob = await (await request("/api/example?sample_id=" + encodeURIComponent(sample.id))).blob();
    if (generation !== state.generation) return;
    state.items.push({ id: sample.id, sample, name: sample.title, preview: URL.createObjectURL(blob) });
    state.status = "Contoh siap · hasil model belum dihitung";
  } catch (error) {
    if (generation === state.generation) { state.error = errorMessage(error); state.status = "Contoh tidak dapat disiapkan"; }
  } finally {
    if (generation === state.generation) { state.loading = false; render(); }
  }
}
function gallery() {
  if (!state.items.length) return `<div class="empty"><strong>Pilih wilayah yang ingin dipahami.</strong><p>Contoh tidak dibundel ke repo publik. Pasang contoh privat di server atau unggah citra RGB berizin.</p></div>`;
  return `<div class="gallery">${state.items.map((item, index) => `<article class="site">
    ${item.preview ? `<img src="${e(item.preview)}" alt="Citra asli ${e(item.name)}">` : `<div class="image-placeholder">RGB / TIFF<br>Pratinjau setelah validasi</div>`}
    <div class="site-body"><small>WILAYAH ${String(index + 1).padStart(2, "0")}</small><h3>${e(item.name)}</h3>
    <p>${item.sample ? `${item.sample.width} × ${item.sample.height} piksel · OpenEarthMap` : `${number(item.file!.size / 1024**2)} MiB · unggahan Anda`}</p>
    <span class="image-state">RGB asli · ${state.results.length ? "hasil tersedia" : "belum dianalisis"}</span></div></article>`).join("")}</div>`;
}
function preparation() {
  const ready = state.items.length > 0 && state.health?.model_configured &&
    (state.source === "samples" || state.permission) && !state.busy && !state.loading;
  return `<div class="workspace-grid"><aside class="card">
    <h2>Siapkan wilayah</h2><fieldset ${state.busy || state.loading ? "disabled" : ""}><legend>Sumber citra</legend>
    <div class="choice-row"><label><input type="radio" name="source" value="samples" ${state.source === "samples" ? "checked" : ""}> Contoh OpenEarthMap</label>
    <label><input type="radio" name="source" value="uploads" ${state.source === "uploads" ? "checked" : ""}> Unggah citra</label></div>
    ${state.source === "samples" ? `<div class="sample-choices">${state.catalog.map(row => `<label><input type="checkbox" data-sample="${e(row.id)}" ${state.items.some(i => i.id === row.id) ? "checked" : ""} ${row.available ? "" : "disabled"}>
      <span>${e(row.title)}${row.available ? "" : " · belum dipasang"}</span></label>`).join("") || "<p>Belum ada katalog yang dapat diakses.</p>"}</div>
      <p class="caption">Contoh asli hanya tersedia jika dipasang secara privat oleh administrator. Tidak ada foto pengganti.</p>` :
      `<label class="upload-label" for="files">Citra udara / satelit RGB 8-bit</label>
      <input id="files" type="file" multiple accept=".png,.jpg,.jpeg,.tif,.tiff">
      <p class="caption">Maksimum 8 berkas, 4 MiB/berkas pada target Vercel. Piksel tidak di-resize saat inference.</p>
      <label class="permission"><input id="permission" type="checkbox" ${state.permission ? "checked" : ""}> Saya memiliki izin menggunakan citra ini untuk analisis.</label>`}
    </fieldset>
    ${!state.health?.model_configured ? `<div class="notice">Model belum dipasang. Atur secret server <code>NYAWANG_CHECKPOINT_URL</code> sesuai panduan deployment. Analisis tidak diganti dengan hasil dummy.</div>` : ""}
    <button class="primary full" data-action="analyze" ${ready ? "" : "disabled"}>Analisis Prioritas Survei</button>
    <details><summary>Batas berkas dan privasi</summary><p>4.194.304 piksel/citra, sisi maksimal 4.096 piksel, total 8.388.608 piksel. RGB 8-bit; TIFF multispektral/16-bit ditolak.</p>
    <p>Unggahan diproses di server Vercel dan tidak disimpan ke disk oleh aplikasi. Hasil dan catatan hanya di memori browser; hilang saat reload/hapus sesi. Checkpoint boleh di-cache privat di server.</p></details>
  </aside><section><div class="eyebrow">Cakupan pengamatan</div><h2>Mulai dari wilayah yang ingin dipahami.</h2>
    <p class="caption intro-copy">Citra asli menjadi titik awal. Hasil segmentasi baru muncul setelah analisis E7 selesai.</p>
    ${gallery()}
    <div class="process"><div><b>01 / Petakan</b><p>Delapan kelas tutupan lahan, bukan satu label untuk seluruh wilayah.</p></div>
    <div><b>02 / Telaah</b><p>Bandingkan pengamatan dan ketidakpastian hasil model.</p></div>
    <div><b>03 / Rencanakan</b><p>Sesuaikan pemeriksaan dengan tujuan dan kapasitas petugas.</p></div></div>
    <div class="notice">Informasi fisik awal untuk dipadukan dengan data sosial, sanitasi, dan observasi petugas. Bukan pelabelan wilayah bermasalah.</div></section></div>`;
}
function review() {
  if (!state.results.length) return `<div class="empty"><h2>Telaah dimulai dari pengamatan.</h2><p>Analisis citra pada Persiapan. Tidak ada keluaran contoh yang dibuat-buat.</p><button data-step="0">Ke Persiapan</button></div>`;
  const selected = state.results.find(row => row.id === state.selected) || state.results[0];
  state.selected = selected.id;
  const layerName = ({ rgb: "Citra asli", mask: "Segmentasi", overlay: "Overlay", confidence: "Confidence", entropy: "Entropy" })[state.layer];
  return `<h2>Telaah sebelum menetapkan kunjungan.</h2><p class="caption">Bandingkan RGB dan keluaran E7. Catatan petugas tidak mengubah skor model.</p>
  <div class="review-selectors"><label>Lokasi yang ditinjau<select id="review-location">${state.results.map(row =>
    `<option value="${e(row.id)}" ${row.id === selected.id ? "selected" : ""}>${e(row.name)}</option>`).join("")}</select></label>
    <label>Tampilan citra<select id="layer">${(["rgb", "mask", "overlay", "confidence", "entropy"] as ImageKey[]).map(key => `<option value="${key}" ${state.layer === key ? "selected" : ""}>${({ rgb: "Citra asli", mask: "Segmentasi", overlay: "Overlay", confidence: "Confidence", entropy: "Entropy" })[key]}</option>`).join("")}</select></label></div>
  <div class="review-grid"><section><div class="comparison"><figure><figcaption>Referensi · ${e(selected.name)}</figcaption>
    <img src="${selected.images.rgb}" alt="Citra asli ${e(selected.name)}"></figure>
    <figure><figcaption>${layerName} · ${e(selected.name)}</figcaption><img class="result-image" src="${selected.images[state.layer]}" alt="${layerName} ${e(selected.name)}"></figure></div>
    <div class="metrics"><div><small>Area terbangun</small><strong>${percent(selected.built_up_fraction)}</strong></div>
    <div><small>Confidence mentah</small><strong>${percent(selected.mean_confidence)}</strong></div>
    <div><small>Entropy prediktif</small><strong>${number(selected.mean_entropy, 4)}</strong></div></div>
    <p class="caption">${selected.width} × ${selected.height} piksel asli · ${selected.tiles} tile · inference ${number(selected.elapsed_seconds, 1)} detik.
    Pratinjau RGB dapat diperkecil; mask dan hasil analisis tetap pada grid asli.</p>
    <p class="caption">${state.layer === "entropy" ? "Terang 0 → amber 1. Ketidakpastian model, bukan masalah sosial." :
      state.layer === "confidence" ? "Terang 0 → hijau 1. Confidence mentah, bukan jaminan prediksi benar." : "Proporsi piksel bukan luas fisik; tidak ada georeferensi yang dibuat-buat."}</p>
    <details><summary>Unduh hasil lokasi · PNG</summary><div class="downloads">${(["mask", "overlay", "confidence", "entropy"] as ImageKey[]).map(key =>
      `<a class="button" download="${filename(selected.name)}_${key}.png" href="${selected.images[key]}">${key === "mask" ? "Mask kelas asli" : key}</a>`).join("")}</div>
      <p class="caption">Mask menyimpan ID 0–7, kelas dan SHA model; PNG tidak mempertahankan georeferensi TIFF.</p></details>
    <button class="primary" data-step="2">Lanjut ke rencana pemeriksaan</button></section>
    <aside class="card"><h3>Komposisi wilayah</h3><div class="composition" aria-hidden="true">${selected.fractions.map((f, i) => `<span style="width:${f * 100}%;background:${COLORS[i]}"></span>`).join("")}</div>
    ${CLASSES.map((label, i) => `<div class="class-row"><i style="background:${COLORS[i]}" aria-hidden="true"></i><span>${label}</span><b>${percent(selected.fractions[i])}</b></div>`).join("")}
    <p class="caption">Persentase seluruh piksel RGB. Confidence dan entropy belum dikalibrasi.</p>
    <hr><h3>Telaah petugas</h3><label>Status telaah<select id="review-status">${REVIEW_STATES.map(status => `<option ${selected.review_status === status ? "selected" : ""}>${status}</option>`).join("")}</select></label>
    <label>Catatan pemeriksaan<textarea id="review-note" maxlength="2000" placeholder="Contoh: cek batas jalan; perlu citra lebih baru.">${e(selected.review_note)}</textarea></label>
    <p class="caption">Catatan sesi ini bukan bukti kunjungan atau validasi lapangan.</p></aside></div>`;
}
function planning() {
  const n = state.results.length, k = quota(n, state.budgetKind === "percentage" ? state.capacity : Math.min(state.count, n), state.budgetKind);
  const rows = rank(state.results, state.mode, k);
  const reviewed = rows.filter(row => row.review_status === "Sudah ditelaah").length;
  const money = (v: number) => "Rp " + number(v, 0);
  return `<h2>Susun rencana pemeriksaan</h2><div class="workspace-grid"><aside class="card"><fieldset ${state.busy || state.loading ? "disabled" : ""}>
    <legend>Dasar pemeriksaan</legend><label>Tujuan skrining<select id="mode"><option value="built" ${state.mode === "built" ? "selected" : ""}>Area terbangun</option><option value="quality" ${state.mode === "quality" ? "selected" : ""}>Kendali mutu prediksi</option></select></label>
    <p class="caption">${state.mode === "built" ? "Mengurutkan bangunan + jalan + perkerasan tertinggi. Bukan ukuran bahaya atau kebutuhan survei." : "Mengurutkan prediksi paling tidak pasti. Bukan mencari wilayah dengan masalah paling parah."}</p>
    <label>Jenis kapasitas<select id="budget-kind"><option value="percentage" ${state.budgetKind === "percentage" ? "selected" : ""}>Persentase</option><option value="count" ${state.budgetKind === "count" ? "selected" : ""}>Jumlah lokasi</option></select></label>
    ${state.budgetKind === "percentage" ? `<label for="capacity">Kapasitas pemeriksaan: <b id="capacity-value">${state.capacity}%</b></label><input type="range" id="capacity" min="0" max="100" step="1" value="${state.capacity}">` :
      `<label>Jumlah lokasi<input id="count" type="number" min="0" max="${n}" step="1" value="${Math.min(state.count, n)}"></label>`}
    <div class="quota"><strong>${k}</strong> pemeriksaan dari ${n} wilayah</div>
    <p class="caption">Jalur kendali mutu mengalokasikan telaah prediksi; tidak semua telaah memerlukan kunjungan lapangan.</p></fieldset></aside>
    <section>${n ? `<div class="summary"><div><small>wilayah dianalisis</small><strong>${n}</strong></div><div><small>masuk kuota</small><strong>${k}</strong></div><div><small>ditelaah petugas</small><strong>${reviewed}/${n}</strong></div></div>
    <h3>Hasil prioritas</h3>${n === 1 ? `<div class="notice">Hanya satu citra: indikator tersedia, tetapi peringkat relatif memerlukan lokasi pembanding.</div>` : ""}
    <p class="caption">${state.mode === "built" ? "Urutan proporsi terbangun tertinggi." : "Urutan entropy prediktif tertinggi."} Mengubah tujuan/kapasitas tidak mengulang inference.</p>
    <div class="ranking">${rows.map(row => `<article class="rank-row"><span class="rank-no">${String(row.rank).padStart(2, "0")}</span>
      <div><button class="text-button" data-location="${e(row.id)}">${e(row.name)}</button>
      <span class="badge ${row.selected && n > 1 ? "priority" : ""}">${row.status}</span>
      <p>${state.mode === "built" ? `Area terbangun ${percent(row.built_up_fraction)} (bangunan + jalan + perkerasan).` : `Entropy prediktif ${number(row.mean_entropy, 4)} (skala 0–1).`}
      ${row.selected ? "Masuk" : "Di luar"} kuota ${k} dari ${n} wilayah.</p>
      <small>Telaah: ${e(row.review_status)}</small></div><strong>${state.mode === "built" ? percent(row.score) : number(row.score, 4)}</strong></article>`).join("")}</div>
    <p class="caption">Draf algoritmik, bukan keputusan otomatis atau rute perjalanan. Belum Diprioritaskan bukan berarti aman atau tidak memerlukan survei.</p>
    <div class="downloads"><button data-action="csv">Unduh daftar prioritas · CSV</button><button data-action="worksheet">Unduh lembar pra-survei</button></div>
    <details><summary>Simulasi biaya dan jam-orang</summary><p class="caption">Skenario input pengguna, bukan penghematan lapangan yang sudah terbukti. Asumsi biaya/jam per lokasi tetap dan cakupan pemeriksaan terjaga.</p>
      ${state.mode === "quality" ? `<div class="notice">Gunakan biaya kunjungan hanya jika verifikasi memang perlu dilakukan di lokasi. Telaah prediksi dapat dilakukan tanpa kunjungan.</div>` : ""}
      <div class="form-grid">${[["cost", "Biaya per lokasi (Rp)"], ["hours", "Jam-orang per lokasi"], ["screeningCost", "Biaya skrining total (Rp)"], ["screeningHours", "Jam-orang skrining total"]].map(([key, label]) =>
        `<label>${label}<input type="number" min="0" step="any" data-simulation="${key}" value="${state[key as "cost" | "hours" | "screeningCost" | "screeningHours"]}"></label>`).join("")}</div>
      <p>Biaya: <b>${money(n * state.cost)} → ${money(k * state.cost + state.screeningCost)}</b>.<br>Jam-orang: <b>${number(n * state.hours)} → ${number(k * state.hours + state.screeningHours)}</b>.</p>
      <p class="caption">C₀ = Nc; C₁ = Kc + Cₛ. H₀ = Nh; H₁ = Kh + Hₛ. Selisih negatif berarti biaya/jam justru bertambah.</p></details>` :
      `<div class="empty"><strong>Rencana dimulai dari hasil pengamatan.</strong><p>Analisis dan telaah citra terlebih dahulu.</p><button data-step="0">Ke Persiapan</button></div>`}</section></div>`;
}
function guide() {
  return `<section class="paper"><div class="eyebrow">Landasan penelitian</div><h2>Performa model → informasi wilayah → keputusan pra-survei.</h2>
    <p>NYAWANG menghubungkan pemetaan tutupan lahan, ketelitian indikator, dan pemeriksaan dengan sumber daya terbatas. Bukan hanya viewer segmentasi dan bukan klasifikasi kelayakan hunian.</p></section>
    <div class="guide-grid"><section><h3>Cara menggunakan</h3><ol><li>Pilih contoh privat yang terpasang atau unggah citra berizin.</li><li>Mulai analisis E7, lalu telaah citra asli dan hasil model.</li><li>Tambahkan catatan. Pilih jalur skrining dan kapasitas pemeriksaan.</li><li>Tinjau alasan urutan, lalu unduh CSV, PNG atau lembar pra-survei.</li></ol></section>
    <section><h3>Mengapa area terbangun diprioritaskan?</h3><p>Hanya jika pekerjaan menargetkan lingkungan terbangun. Banyak bangunan tidak otomatis berarti berbahaya, miskin, kumuh, atau lebih membutuhkan survei.</p><p>Untuk memeriksa prediksi yang tidak pasti, gunakan Kendali mutu prediksi. Skornya tidak dicampur.</p></section></div>
    <h3>Bukti penelitian, bukan hasil sesi ini</h3><div class="summary"><div><small>mIoU uji eksploratif</small><strong>61,11%</strong><small>528 citra · E7</small></div><div><small>MAE indikator terbangun</small><strong>1,96 pp</strong><small>Prediksi vs referensi</small></div><div><small>mIoU validasi</small><strong>65,28%</strong><small>Dasar pemilihan E7</small></div></div>
    <div class="notice">Hasil OEM bersifat eksploratif, bukan validasi kebutuhan survei lapangan atau generalisasi Indonesia. Contoh penelitian bukan holdout independen. Proporsi piksel bukan luas fisik; confidence dan entropy mentah belum dikalibrasi.</div>
    <details><summary>Model, deployment, dan privasi</summary><p>DINOv3 ViT-S/16 · E7 full fine-tuning asli, epoch 11. Tile 512×512 tanpa overlap, padding tepi dan crop kembali ke grid asli. Tidak ada training ulang atau download backbone pengganti.</p>
    <p>Target Vercel memakai API stateless. Hasil dan catatan tersimpan di memori browser saja, bukan database/server cache lintas pengguna. Refresh menutup sesi kerja. Server dapat mengambil checkpoint/contoh milik administrator dari penyimpanan privat saat diperlukan.</p>
    <p>Hak tiap citra regional OpenEarthMap perlu diperiksa sebelum publikasi. Repo publik tidak menyertakan checkpoint atau foto contoh.</p>
    <code class="sha">${SHA}</code><p>SHA diverifikasi sebelum weights_only=True dan strict=True.</p></details>`;
}
function render() {
  app.innerHTML = `<main class="shell"><header class="top"><a class="brand" href="/" aria-label="NYAWANG beranda">${mark}<span><b>NYAWANG</b><small>Mengamati lebih dulu. Memeriksa lebih terarah.</small></span></a>
    <div class="institution"><b>BAA — Institut Teknologi Bandung</b><small>CAC 2026</small></div></header>
    <section class="hero ${state.step ? "compact" : ""}"><div><div class="eyebrow">Pra-survei perkotaan / SDG 11</div><h1>Dari citra, ke rencana<br><em>pemeriksaan.</em></h1><p>Pahami komposisi wilayah, telaah ketidakpastian, lalu alokasikan pemeriksaan sebelum tim berangkat ke lapangan.</p></div>
    <aside><b>Informasi awal. Keputusan tetap pada petugas.</b><p>Segmentasi dan dua jalur skrining dari penelitian NYAWANG, dalam alur yang dapat ditelusuri.</p><small>DINOv3 · E7 asli · CPU · target Vercel</small></aside></section>
    <nav aria-label="Alur pra-survei">${steps.map((step, i) => `<button data-step="${i}" ${state.step === i ? 'aria-current="page"' : ""}>${i < 3 ? `0${i + 1} · ` : ""}${step}</button>`).join("")}
      <button class="clear" data-action="clear">${state.busy || state.loading ? "Hentikan dan hapus sesi" : "Hapus citra dan hasil sesi"}</button></nav>
    <div class="connection" role="status" aria-live="polite">${state.busy || state.loading ? '<span class="spinner" aria-hidden="true"></span>' : '<span class="status-dot" aria-hidden="true"></span>'}${e(state.status)}</div>
    ${state.error ? `<div class="error" role="alert">${e(state.error)}</div>` : ""}
    ${state.health?.access_code_required ? `<form id="access-form" class="access-form"><label>Kode akses demo<input id="access-code" type="password" autocomplete="off" value="${e(state.accessCode)}"></label><button type="submit" ${state.busy || state.loading ? "disabled" : ""}>Hubungkan</button><small>Kode hanya di memori browser, bukan di URL atau penyimpanan permanen.</small></form>` : ""}
    <div id="workspace" tabindex="-1" aria-busy="${state.busy}">${[preparation, review, planning, guide][state.step]()}</div>
    <footer>NYAWANG · BAA — Institut Teknologi Bandung<br>Pendukung skrining awal, bukan pengganti verifikasi lapangan.</footer></main>`;
}
async function analyze() {
  if (state.busy || state.loading || !state.health?.model_configured || !state.items.length) return;
  const generation = ++state.generation;
  controller = new AbortController();
  state.busy = true; state.error = ""; state.results = [];
  try {
    if (state.source === "uploads") {
      if (!state.permission) throw new Error("Konfirmasi izin penggunaan citra terlebih dahulu.");
      let pixels = 0;
      for (let i = 0; i < state.items.length; i++) {
        state.status = `Memvalidasi citra asli ${i + 1}/${state.items.length}…`; render();
        const item = state.items[i];
        const inspected = await (await request("/api/inspect", {
          method: "POST", headers: { "Content-Type": "application/octet-stream", "X-Nyawang-Image-Permission": "yes" },
          body: item.file!, signal: controller.signal,
        })).json();
        if (generation !== state.generation) return;
        pixels += inspected.width * inspected.height;
        if (pixels > 8_388_608) throw new Error("Total citra melebihi 8.388.608 piksel. Kurangi berkas; tidak ada resize otomatis.");
        if (item.preview.startsWith("blob:")) URL.revokeObjectURL(item.preview);
        item.preview = inspected.preview;
      }
    } else if (state.items.reduce((n, item) => n + item.sample!.width * item.sample!.height, 0) > 8_388_608) {
      throw new Error("Total contoh melebihi batas piksel deployment.");
    }
    const results: Analysis[] = [];
    for (let i = 0; i < state.items.length; i++) {
      state.status = `Memproses E7 asli · wilayah ${i + 1}/${state.items.length} · ${i} hasil selesai. Cold start dapat memerlukan waktu.`; render();
      const item = state.items[i];
      const response = item.sample ? await request("/api/predict?sample_id=" + encodeURIComponent(item.sample.id), {
        method: "POST", signal: controller.signal,
      }) : await request("/api/predict", { method: "POST", signal: controller.signal, body: item.file!,
        headers: { "Content-Type": "application/octet-stream", "X-Nyawang-Name": encodeURIComponent(item.name),
          "X-Nyawang-Image-Permission": "yes" } });
      const result = validateAnalysis(await response.json());
      if (generation !== state.generation) return;
      if (results.some(row => row.image_sha256 === result.image_sha256)) throw new Error("Citra identik terpilih lebih dari sekali.");
      results.push(result);
    }
    state.results = results; state.selected = results[0].id; state.step = 1; state.layer = "overlay";
    state.status = `${results.length} wilayah dianalisis · E7 asli terverifikasi · hasil hanya di memori sesi browser`;
  } catch (error) {
    if (generation !== state.generation) return;
    state.results = []; state.error = errorMessage(error); state.status = "Analisis tidak selesai. Input tetap dipertahankan.";
  } finally {
    if (generation === state.generation) { state.busy = false; controller = null; render(); }
  }
}
function download(content: string, mime: string, name: string) {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  // Revoke after the browser has consumed the click, not before the download starts.
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
app.addEventListener("click", event => {
  const button = (event.target as Element).closest<HTMLElement>("[data-step],[data-action],[data-location]");
  if (!button || button.hasAttribute("disabled")) return;
  if (button.dataset.step !== undefined) { state.step = Number(button.dataset.step); render(); }
  if (button.dataset.location) { state.selected = button.dataset.location; state.step = 1; render(); }
  if (button.dataset.action === "analyze") void analyze();
  if (button.dataset.action === "clear") {
    state.generation++; controller?.abort(); controller = null; state.busy = false; state.loading = false;
    releaseInputs(); state.items = []; invalidate(); state.permission = false; state.step = 0;
    state.status = "Citra, hasil, dan catatan sesi telah dihapus."; render();
  }
  if (["csv", "worksheet"].includes(button.dataset.action || "")) {
    const k = quota(state.results.length, state.budgetKind === "percentage" ? state.capacity : Math.min(state.count, state.results.length), state.budgetKind);
    const rows = rank(state.results, state.mode, k);
    if (button.dataset.action === "csv") download(csv(rows, state.mode, k), "text/csv;charset=utf-8", "NYAWANG_prioritas.csv");
    else download(worksheet(rows, state.mode, k), "text/html;charset=utf-8", "NYAWANG_lembar_pra_survei.html");
  }
});
app.addEventListener("input", event => {
  const input = event.target as HTMLInputElement | HTMLTextAreaElement;
  if (input.id === "review-note") state.results.find(row => row.id === state.selected)!.review_note = input.value.slice(0, 2000);
  if (input.id === "capacity") document.querySelector("#capacity-value")!.textContent = input.value + "%";
});
app.addEventListener("change", async event => {
  const input = event.target as HTMLInputElement | HTMLSelectElement;
  try {
    if (input.getAttribute("name") === "source") {
      releaseInputs(); state.items = []; invalidate(); state.permission = false; state.source = input.value;
      if (input.value === "samples") await connect(); else render();
    } else if (input.dataset.sample) {
      await chooseSample(input.dataset.sample, (input as HTMLInputElement).checked);
    } else if (input.id === "files") {
      const files = Array.from((input as HTMLInputElement).files || []);
      releaseInputs(); state.items = []; invalidate();
      if (files.length > 8 || files.some(file => file.size > 4 * 1024**2)) throw new Error("Maksimum 8 berkas dan 4 MiB per berkas pada target Vercel.");
      state.items = files.map((file, i) => ({ id: "file:" + i, name: file.name.slice(0, 80), file,
        preview: /\.(png|jpe?g)$/i.test(file.name) ? URL.createObjectURL(file) : "" }));
      render();
    } else if (input.id === "permission") { state.permission = (input as HTMLInputElement).checked; render(); }
    else if (input.id === "review-location") { state.selected = input.value; render(); }
    else if (input.id === "layer") { state.layer = input.value as ImageKey; render(); }
    else if (input.id === "review-status") { state.results.find(row => row.id === state.selected)!.review_status = input.value as ReviewStatus; }
    else if (input.id === "mode") { state.mode = input.value as Mode; render(); }
    else if (input.id === "budget-kind") { state.budgetKind = input.value as "percentage" | "count"; state.count = Math.ceil(state.results.length * .3); render(); }
    else if (input.id === "capacity") { state.capacity = Number(input.value); render(); document.querySelector<HTMLElement>("#capacity")?.focus(); }
    else if (input.id === "count") { state.count = Math.min(state.results.length, Math.max(0, Math.floor(Number(input.value)))); render(); }
    else if (input.dataset.simulation) {
      const key = input.dataset.simulation as "cost" | "hours" | "screeningCost" | "screeningHours";
      const value = Number(input.value);
      state[key] = Number.isFinite(value) ? Math.max(0, value) : 0; render();
    }
  } catch (error) { state.error = errorMessage(error); render(); }
});
app.addEventListener("submit", event => {
  if ((event.target as HTMLFormElement).id === "access-form") {
    event.preventDefault();
    state.accessCode = document.querySelector<HTMLInputElement>("#access-code")!.value;
    invalidate(); void connect();
  }
});
render();
void connect();
