export type Mode = "built" | "quality";
export type ReviewStatus = "Belum ditelaah" | "Sudah ditelaah" | "Perlu data tambahan";
export type ImageKey = "rgb" | "mask" | "overlay" | "confidence" | "entropy";
export type Analysis = {
  id: string; name: string; source: string; image_sha256: string; checkpoint_sha256: string;
  width: number; height: number; tiles: number; elapsed_seconds: number; completed_at: string;
  fractions: number[]; built_up_fraction: number; mean_confidence: number; mean_entropy: number;
  images: Record<ImageKey, string>; review_status: ReviewStatus; review_note: string;
};
export type Ranked = Analysis & { rank: number; selected: boolean; score: number; status: string };
export const SHA = "292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b";
export const CLASSES = ["Lahan terbuka", "Rumput", "Perkerasan", "Jalan", "Pohon", "Air", "Lahan pertanian", "Bangunan"];
export const CLASS_KEYS = ["bareland", "grass", "pavement", "road", "tree", "water", "cropland", "building"];
export const COLORS = ["#b4966e", "#9fc467", "#bfb8ae", "#6e6e6e", "#257a46", "#3592cc", "#e2bc4e", "#d1524b"];
export const REVIEW_STATES: ReviewStatus[] = ["Belum ditelaah", "Sudah ditelaah", "Perlu data tambahan"];
export const escape = (value: unknown) => String(value).replace(/[&<>"']/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
export const number = (n: number, places = 2) => n.toLocaleString("id-ID", { minimumFractionDigits: places, maximumFractionDigits: places });
export const percent = (n: number) => number(n * 100) + "%";
export const filename = (name: string) => name.replace(/[^A-Za-z0-9_-]+/g, "_").slice(0, 60) || "lokasi";
export function quota(n: number, capacity: number, kind: "percentage" | "count"): number {
  if (!Number.isInteger(n) || n < 0 || !Number.isInteger(capacity) || capacity < 0 ||
      capacity > (kind === "percentage" ? 100 : n)) throw new Error("Kapasitas di luar batas.");
  return kind === "percentage" ? Math.ceil(n * capacity / 100) : capacity;
}
export function rank(rows: Analysis[], mode: Mode, k: number): Ranked[] {
  if (k < 0 || k > rows.length || !Number.isInteger(k)) throw new Error("Kuota tidak valid.");
  if (new Set(rows.map(r => r.id)).size !== rows.length) throw new Error("ID lokasi harus unik.");
  const key = mode === "built" ? "built_up_fraction" : "mean_entropy";
  return [...rows].sort((a, b) => b[key] - a[key] || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
    .map((row, i) => ({ ...row, rank: i + 1, selected: i < k, score: row[key],
      status: rows.length === 1 ? "Indikator saja · satu lokasi" :
        i >= k ? "Belum Diprioritaskan" : mode === "built" ? "Prioritas Survei" : "Prioritas Verifikasi" }));
}
export function validateAnalysis(value: Analysis): Analysis {
  if (value.checkpoint_sha256 !== SHA || value.fractions.length !== 8 ||
      !value.fractions.every(v => Number.isFinite(v) && v >= 0 && v <= 1) ||
      Math.abs(value.fractions.reduce((a, b) => a + b, 0) - 1) > 1e-6 ||
      ![value.built_up_fraction, value.mean_confidence, value.mean_entropy].every(v => Number.isFinite(v) && v >= 0 && v <= 1) ||
      !Number.isInteger(value.width) || !Number.isInteger(value.height) || value.width < 1 || value.height < 1 ||
      Math.abs(value.built_up_fraction - value.fractions[2] - value.fractions[3] - value.fractions[7]) > 1e-6 ||
      !["rgb", "mask", "overlay", "confidence", "entropy"].every(k =>
        /^data:image\/(png|jpeg);base64,[A-Za-z0-9+/=]+$/.test(value.images[k as ImageKey])))
    throw new Error("Respons bukan hasil E7 lengkap yang valid. Tidak ada hasil pengganti.");
  return { ...value, review_status: "Belum ditelaah", review_note: "" };
}
function cell(value: string | number | boolean): string {
  let text = typeof value === "string" && /^[\s]*[=+\-@]/.test(value) ? "'" + value : String(value);
  return '"' + text.replace(/"/g, '""') + '"';
}
export function csv(rows: Ranked[], mode: Mode, k: number): string {
  const columns = ["rank", "name", "id", "status", "selected", "mode", "budget_k", "score",
    "built_up_fraction", "mean_confidence", "mean_entropy", "width", "height",
    ...CLASS_KEYS.map(k => k + "_fraction"), "source", "image_sha256", "checkpoint_sha256",
    "review_status", "review_note"];
  return "\uFEFF" + [columns.map(cell).join(","), ...rows.map(r => [
    r.rank, r.name, r.id, r.status, r.selected, mode === "built" ? "Area terbangun" : "Kendali mutu prediksi", k,
    r.score, r.built_up_fraction, r.mean_confidence, r.mean_entropy, r.width, r.height,
    ...r.fractions, r.source, r.image_sha256, r.checkpoint_sha256, r.review_status, r.review_note,
  ].map(cell).join(","))].join("\r\n");
}
export function worksheet(rows: Ranked[], mode: Mode, k: number): string {
  return `<!doctype html><html lang="id"><meta charset="utf-8"><title>NYAWANG / Lembar pra-survei</title>
<style>body{font:15px/1.6 Arial,sans-serif;color:#172b26;margin:40px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #dee7e1;padding:10px;text-align:left;vertical-align:top}td:last-child{white-space:pre-wrap}small{overflow-wrap:anywhere}@media print{body{margin:0}tr{break-inside:avoid}}</style>
<h1>NYAWANG / Lembar pra-survei</h1><p>BAA — Institut Teknologi Bandung<br>Jalur: ${mode === "built" ? "Area terbangun" : "Kendali mutu prediksi"} · kuota ${k}/${rows.length}</p>
<p>Draf relatif untuk peninjauan petugas, bukan keputusan kebutuhan survei absolut.
Status telaah bukan bukti kunjungan lapangan. Di luar kuota bukan berarti aman atau tidak perlu diperiksa.</p>
<table><thead><tr><th>No.</th><th>Wilayah</th><th>Status algoritmik</th><th>Terbangun</th><th>Entropy</th><th>Telaah</th><th>Catatan</th></tr></thead><tbody>
${rows.map(r => `<tr>${[r.rank, r.name, r.status, percent(r.built_up_fraction), number(r.mean_entropy, 4),
    r.review_status, r.review_note].map(v => `<td>${escape(v)}</td>`).join("")}</tr>`).join("")}</tbody></table>
<p>Bangunan + jalan + perkerasan adalah proksi komposisi, bukan penilaian masalah sosial.
Confidence dan entropy belum dikalibrasi. Proporsi piksel bukan luas fisik.</p>
<small>E7 / SHA-256: ${SHA}</small></html>`;
}
