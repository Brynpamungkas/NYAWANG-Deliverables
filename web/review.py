"""Session-review exports. Human observations never modify the paper's ranking."""
from html import escape

import pandas as pd

REVIEW_STATES = ("Belum ditelaah", "Sudah ditelaah", "Perlu data tambahan")


def review_frame(ranked: pd.DataFrame, reviews: dict) -> pd.DataFrame:
    frame = ranked.copy()
    frame["review_status"] = [reviews.get(key, {}).get("status", REVIEW_STATES[0]) for key in frame.id]
    frame["review_note"] = [reviews.get(key, {}).get("note", "") for key in frame.id]
    return frame


def worksheet_html(frame: pd.DataFrame, completed_at: str) -> bytes:
    """Portable, printable report, no remote assets or executable user content."""
    rows = []
    for row in frame.to_dict("records"):
        fields = [row["rank"], row["name"], row["status"],
                  f"{row['built_up_fraction'] * 100:.2f}%", f"{row['mean_entropy']:.4f}",
                  row["review_status"], row["review_note"]]
        rows.append("<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in fields) + "</tr>")
    mode = escape(str(frame["mode"].iloc[0]))
    sha = escape(str(frame["checkpoint_sha256"].iloc[0]))
    count = int(frame["budget_k"].iloc[0])
    body = f"""<!doctype html><html lang="id"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NYAWANG — Lembar pra-survei</title>
<style>body{{font:15px/1.6 Arial,sans-serif;color:#172B26;max-width:1100px;margin:40px auto;padding:0 24px}}
h1{{color:#103C36}}table{{border-collapse:collapse;width:100%;font-size:12px}}
th,td{{border:1px solid #DEE7E1;padding:10px;text-align:left;vertical-align:top;overflow-wrap:anywhere}}
th{{background:#EDF3EF}}.note{{background:#EDF3EF;padding:16px}}small{{overflow-wrap:anywhere}}
td:last-child{{white-space:pre-wrap}}@media print{{body{{margin:0;padding:0}}thead{{display:table-header-group}}tr{{break-inside:avoid}}}}</style>
<h1>NYAWANG / Lembar pra-survei</h1>
<p>Jalur: <strong>{mode}</strong> · Kuota: {count} dari {len(frame)} wilayah<br>
Analisis: {escape(completed_at)} · BAA — Institut Teknologi Bandung</p>
<p class="note">Draf untuk peninjauan petugas, bukan keputusan kebutuhan survei absolut.
Urutan mengikuti satu jalur skrining dari paper. Status telaah dan catatan berasal dari pengguna,
bukan verifikasi lapangan. Di luar kuota bukan berarti aman atau tidak perlu diperiksa.</p>
<table><thead><tr><th>No.</th><th>Wilayah</th><th>Status algoritmik</th><th>Terbangun</th>
<th>Entropy</th><th>Telaah petugas</th><th>Catatan</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p>Built-up = bangunan + jalan + perkerasan. Entropy adalah diagnostik mentah, belum dikalibrasi.
Satu citra = satu unit skrining; proporsi piksel bukan luas fisik.</p>
<small>Checkpoint E7 / SHA-256: {sha}<br>Tidak ada retraining atau skor campuran.
Hasil OEM bersifat eksploratif; kebutuhan lapangan memerlukan data pendukung dan penilaian petugas.
Catatan hanya tersimpan di memori sesi aplikasi; unduhan disimpan pada perangkat pengguna.</small>
</html>"""
    return body.encode("utf-8")
