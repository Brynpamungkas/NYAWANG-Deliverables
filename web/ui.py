"""NYAWANG's image-first visual system. All fonts and image previews stay local."""
import base64
from functools import lru_cache
import html
import io
from pathlib import Path

import numpy as np
from PIL import Image
import streamlit as st

BASE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def stylesheet() -> str:
    font = BASE / "assets/fonts/Inter-Latin.woff2"
    face = ""
    if font.is_file():
        encoded = base64.b64encode(font.read_bytes()).decode()
        face = f"@font-face{{font-family:Inter;src:url(data:font/woff2;base64,{encoded}) format('woff2');font-weight:100 900;font-display:swap;}}"
    return face + """
:root {
 --ny-primary:#087F70; --ny-dark:#103C36; --ny-bg:#F7F9F8; --ny-card:#FFFFFF;
 --ny-text:#172B26; --ny-muted:#526660; --ny-border:#DEE7E1; --ny-amber:#B45309;
 --ny-focus:#087F70; --ny-surface:#EDF3EF; --ny-radius:12px;
}
html,body,.stApp {font-family:Inter,Arial,sans-serif;background:var(--ny-bg);color:var(--ny-text);font-optical-sizing:auto;}
h1,h2,h3,p,label,button,input,textarea,select {font-family:Inter,Arial,sans-serif!important;}
[data-testid="stSelectbox"] [role],[data-testid="stMultiSelect"] [role] {font-family:Inter,Arial,sans-serif!important;}
.block-container {max-width:1480px;padding:1.5rem 3rem 2.5rem;}
header[data-testid="stHeader"] {background:transparent;}
h1 {font-size:1.85rem!important;font-weight:600!important;letter-spacing:-.025em!important;line-height:1.3!important;}
h2 {font-size:1.15rem!important;letter-spacing:-.015em!important;font-weight:600!important;}
h3 {font-size:1.05rem!important;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {color:var(--ny-muted)!important;opacity:1;font-size:.82rem;line-height:1.65;}
button,input,[role="combobox"] {min-height:44px;}
button {border-radius:8px!important;transition:background-color .15s,border-color .15s;touch-action:manipulation;}
button[kind="primary"] {background:var(--ny-primary);border-color:var(--ny-primary);color:white;font-weight:700;min-height:48px;}
button[kind="primary"]:hover {background:#066B5E;border-color:#066B5E;}
button:focus-visible,a:focus-visible,input:focus-visible,[role="combobox"]:focus-visible {
 outline:3px solid var(--ny-focus)!important;outline-offset:3px!important;
}
.st-key-controls {background:white;border:1px solid var(--ny-border);border-radius:16px;padding:1.25rem;}
.st-key-controls [data-testid="stVerticalBlock"] {gap:.8rem;}
.st-key-controls [data-testid="stRadio"] [role="radiogroup"] {gap:.65rem;}
.st-key-controls [data-testid="stRadio"] label {padding:.1rem 0;min-height:44px;align-items:center;}
.st-key-controls [data-testid="stFileUploader"] section {border:1px dashed #9BBDB1;background:#F7FAF8;border-radius:10px;}
.st-key-name_fields {padding-top:.25rem;}
.ny-top {display:flex;align-items:center;justify-content:space-between;gap:1rem;padding-bottom:1.2rem;border-bottom:1px solid var(--ny-border);margin-bottom:1.55rem;}
.ny-brand {display:flex;align-items:center;gap:.8rem;}
.ny-mark {display:flex;align-items:center;justify-content:center;width:40px;height:40px;color:var(--ny-primary);background:#E7F2EC;border-radius:10px;flex:none;}
.ny-wordmark {font-size:1.45rem;font-weight:700;letter-spacing:0;color:var(--ny-dark);line-height:1.2;}
.ny-subline {font-size:.75rem;color:var(--ny-muted);margin-top:.25rem;}
.ny-top-right {text-align:right;font-size:.78rem;color:var(--ny-muted);line-height:1.7;}
.ny-top-right strong {color:var(--ny-dark);font-weight:650;}
.ny-intro {display:flex;align-items:flex-end;justify-content:space-between;gap:1rem;margin-bottom:1.4rem;}
.ny-intro h1 {margin:0;padding:0;}
.ny-intro p {font-size:.9rem;color:var(--ny-muted);margin:.5rem 0 0;max-width:65ch;line-height:1.65;}
.ny-device {font-size:.75rem;color:var(--ny-dark);background:#EAF2ED;border:1px solid #D5E4DB;border-radius:6px;padding:.35rem .6rem;white-space:nowrap;font-weight:600;}
.ny-canvas {margin:0;border:1px solid #D6E0D9;border-radius:14px;overflow:hidden;background:#E7EEEA;}
.ny-canvas-head {display:flex;align-items:center;justify-content:space-between;gap:.8rem;padding:.7rem 1rem;background:white;border-bottom:1px solid var(--ny-border);font-size:.76rem;color:var(--ny-muted);}
.ny-canvas-head strong {color:var(--ny-dark);font-weight:650;}
.ny-canvas-image {display:block;width:100%;height:clamp(280px,35vw,460px);object-fit:contain;background:#E7EEEA;}
.ny-canvas-caption {display:flex;justify-content:space-between;gap:1rem;padding:.65rem 1rem;background:white;font-size:.73rem;color:var(--ny-muted);}
.ny-canvas-empty {min-height:340px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:.65rem;border:1px dashed #AFC4B8;border-radius:14px;background:#EEF4EF;padding:2rem;text-align:center;}
.ny-canvas-empty strong {font-size:1.1rem;color:var(--ny-dark);}
.ny-canvas-empty p {font-size:.88rem;color:var(--ny-muted);line-height:1.7;margin:0;max-width:38ch;}
.ny-quota {display:flex;align-items:baseline;gap:.4rem;background:var(--ny-surface);border:1px solid #DCE8DF;border-radius:10px;padding:.8rem 1rem;}
.ny-quota strong {color:var(--ny-primary);font-size:1.6rem;font-weight:750;font-variant-numeric:tabular-nums;line-height:1;}
.ny-quota span {font-size:.85rem;color:var(--ny-dark);}
.ny-legend {display:flex;flex-wrap:wrap;gap:.55rem 1rem;margin:.75rem 0;font-size:.76rem;}
.ny-legend span {display:flex;align-items:center;gap:.4rem;}
.ny-legend i {height:10px;width:10px;border-radius:2px;border:1px solid #0001;flex:none;}
.ny-metrics {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:.9rem 0 1.1rem;gap:1rem;}
.ny-metric {padding:.15rem 0 .15rem .85rem;border-left:2px solid #CADDD0;}
.ny-metric small {display:block;color:var(--ny-muted);font-size:.73rem;line-height:1.5;margin-bottom:.3rem;}
.ny-metric strong {display:block;color:var(--ny-dark);font-size:1.45rem;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.015em;}
.ny-rank-list {display:flex;flex-direction:column;gap:0;border:1px solid var(--ny-border);border-radius:12px;overflow:hidden;background:white;}
.ny-rank-row {display:grid;grid-template-columns:32px minmax(0,1fr) auto;align-items:start;gap:1rem;padding:1rem 1.1rem;border-bottom:1px solid var(--ny-border);}
.ny-rank-row:last-child {border-bottom:0;}
.ny-rank-number {font-size:.8rem;color:var(--ny-muted);font-weight:650;padding-top:.2rem;font-variant-numeric:tabular-nums;}
.ny-rank-name {color:var(--ny-dark);font-weight:700;font-size:.95rem;overflow-wrap:anywhere;}
.ny-rank-reason {font-size:.8rem;line-height:1.7;color:var(--ny-muted);margin:.45rem 0 0;max-width:72ch;}
.ny-rank-value {font-size:1.2rem;font-weight:700;color:var(--ny-dark);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
.ny-rank-value small {display:block;font-size:.7rem;color:var(--ny-muted);font-weight:500;margin-top:.3rem;}
.ny-badge {display:inline-block;font-size:.68rem;font-weight:650;line-height:1.4;padding:.2rem .4rem;border-radius:4px;margin:.35rem 0 .1rem;}
.ny-badge.priority {color:#92400E;background:#FFF3DE;border:1px solid #EFD8B0;}
.ny-badge.neutral {color:#465B51;background:#EDF2EF;border:1px solid #DAE4DD;}
.ny-data-note {font-size:.76rem;line-height:1.7;color:var(--ny-muted);margin:.6rem 0 0;}
.ny-source-label {font-size:.74rem;color:var(--ny-muted);margin:.4rem 0 .6rem;line-height:1.7;}
.ny-divider {border-top:1px solid var(--ny-border);margin:1.25rem 0;}
.ny-foot {font-size:.73rem;color:var(--ny-muted);border-top:1px solid var(--ny-border);padding-top:1.2rem;margin-top:1.6rem;line-height:1.8;}
[data-testid="stExpander"] {border-color:var(--ny-border)!important;border-radius:10px!important;}
.ny-hero {display:grid;grid-template-columns:1.6fr 1fr;gap:3rem;padding:2rem 0 2.3rem;align-items:end;}
.ny-eyebrow {font-size:.72rem;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--ny-primary);margin:0 0 1rem;}
.ny-hero h1 {font-size:clamp(2rem,3.6vw,3.2rem)!important;font-weight:500!important;letter-spacing:-.045em!important;line-height:1.12!important;margin:0;padding:0;color:var(--ny-dark);}
.ny-hero h1 em {font-style:normal;color:var(--ny-primary);}
.ny-hero p {max-width:53ch;font-size:.95rem;line-height:1.8;color:var(--ny-muted);margin:1rem 0 0;}
.ny-mission {border-left:1px solid var(--ny-border);padding-left:2rem;}
.ny-mission strong {display:block;color:var(--ny-dark);font-weight:600;font-size:.95rem;margin-bottom:.65rem;}
.ny-mission p {font-size:.83rem;line-height:1.8;margin:0;}
.ny-mission small {display:block;color:var(--ny-primary);font-size:.72rem;margin-top:1rem;letter-spacing:.03em;}
.ny-hero-compact {grid-template-columns:1fr;padding:.5rem 0 1.25rem;}
.ny-hero-compact h1 {font-size:1.9rem!important;letter-spacing:-.03em!important;}
.ny-hero-compact h1 br {display:none;}
.ny-hero-compact h1 em:before {content:" ";}
.ny-hero-compact p,.ny-hero-compact .ny-mission {display:none;}
.ny-hero-compact .ny-eyebrow {margin-bottom:.7rem;}
[data-testid="stTabs"] [role="tablist"] {gap:1.5rem;border-bottom:1px solid var(--ny-border);margin-bottom:1.8rem;}
[data-testid="stTabs"] [role="tab"] {min-height:52px;padding:0 .15rem;font-size:.88rem;}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {color:var(--ny-primary);font-weight:600;}
.ny-section-label {font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--ny-primary);margin:0 0 .6rem;font-weight:600;}
.ny-gallery {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;}
.ny-site {min-width:0;background:var(--ny-card);border:1px solid var(--ny-border);border-radius:10px;overflow:hidden;}
.ny-site img {width:100%;height:210px;object-fit:cover;display:block;}
.ny-site-body {padding:1rem;}
.ny-site-index {color:var(--ny-muted);font-size:.7rem;letter-spacing:.06em;}
.ny-site h3 {font-size:.9rem!important;font-weight:600;margin:.5rem 0!important;padding:0!important;color:var(--ny-dark);}
.ny-site p {font-size:.75rem;color:var(--ny-muted);line-height:1.7;margin:0;}
.ny-site-tag {display:inline-block;font-size:.68rem;color:var(--ny-primary);margin-top:.85rem;}
.ny-process {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.4rem;border-top:1px solid var(--ny-border);margin-top:1.8rem;padding-top:1.5rem;}
.ny-process strong {font-size:.83rem;font-weight:600;color:var(--ny-dark);}
.ny-process p {font-size:.78rem;line-height:1.75;color:var(--ny-muted);margin:.5rem 0;}
.ny-note {background:var(--ny-surface);border-left:3px solid var(--ny-primary);padding:1rem 1.1rem;margin:1rem 0;color:var(--ny-dark);font-size:.85rem;line-height:1.8;}
.ny-summary {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border:1px solid var(--ny-border);border-radius:10px;background:white;margin:0 0 1.4rem;}
.ny-summary div {padding:1.2rem 1.4rem;border-right:1px solid var(--ny-border);}
.ny-summary div:last-child {border:0;}
.ny-summary small {display:block;color:var(--ny-muted);font-size:.75rem;line-height:1.7;}
.ny-summary strong {display:block;color:var(--ny-dark);font-size:1.8rem;font-weight:500;letter-spacing:-.04em;font-variant-numeric:tabular-nums;margin:.4rem 0;}
.ny-composition {display:flex;height:14px;overflow:hidden;border-radius:3px;margin:.7rem 0 1.2rem;background:var(--ny-surface);}
.ny-class {display:grid;grid-template-columns:10px 1fr auto;gap:.5rem;align-items:center;margin:.7rem 0;font-size:.78rem;color:var(--ny-dark);}
.ny-class i {width:9px;height:9px;border:1px solid #0002;border-radius:2px;}
.ny-class strong {font-weight:500;font-variant-numeric:tabular-nums;}
.ny-reference-image {object-fit:contain!important;}
.ny-paper {background:var(--ny-dark);color:white;padding:1.8rem;border-radius:10px;margin:0 0 1.5rem;}
.ny-paper h2 {color:white!important;margin:0 0 .7rem;padding:0;}
.ny-paper p {color:#D5E6DE;font-size:.85rem;line-height:1.8;margin:0;max-width:80ch;}
.st-key-review_details,.st-key-plan_controls {border:1px solid var(--ny-border);border-radius:10px;background:white;padding:1.2rem;}
.st-key-controls {border-radius:10px;padding:1.3rem;background:#fff;}
.ny-rank-row:hover {background:#F4F8F5;}
[data-testid="stTextArea"] textarea {line-height:1.7;}
@media(max-width:767px) {
 .block-container {padding:1.15rem 1rem 2rem;}
 .ny-top {align-items:flex-start;gap:.7rem;padding-bottom:1rem;margin-bottom:1.25rem;}
 .ny-brand {gap:.55rem;} .ny-wordmark{font-size:1.2rem;} .ny-mark {width:34px;height:34px;border-radius:8px;}
 .ny-subline {font-size:.67rem;max-width:22ch;line-height:1.6;}
 .ny-top-right {font-size:.68rem;max-width:17ch;}
 .ny-intro {display:block;margin-bottom:1.2rem;}
 .ny-intro h1 {font-size:1.55rem!important;} .ny-intro p {font-size:.85rem;}
 .ny-device {display:inline-block;margin-top:.75rem;}
 .ny-canvas-image {height:300px;} .ny-canvas-head {font-size:.7rem;padding:.65rem .75rem;}
 .ny-canvas-caption {font-size:.68rem;padding:.6rem .75rem;flex-wrap:wrap;gap:.2rem;}
 .st-key-controls {padding:1rem;margin-top:.5rem;}
 .ny-metrics {gap:.6rem;} .ny-metric {padding-left:.55rem;}
 .ny-metric strong {font-size:1.15rem;} .ny-metric small{font-size:.68rem;}
 .ny-rank-row {grid-template-columns:24px minmax(0,1fr);gap:.6rem;padding:.9rem;}
 .ny-rank-value {grid-column:2;text-align:left;font-size:1.05rem;display:flex;gap:.5rem;align-items:baseline;}
 .ny-rank-value small {font-size:.7rem;margin:0;}
 .ny-rank-name {font-size:.9rem;} .ny-rank-reason {font-size:.77rem;}
}
@media(max-width:767px) {
 .ny-hero {grid-template-columns:1fr;gap:1rem;padding:.5rem 0 1.25rem;}
 .ny-hero h1 {font-size:1.9rem!important;}
 .ny-hero p {font-size:.88rem;line-height:1.7;margin-top:.8rem;}
 .ny-mission {padding-left:.8rem;}
 .ny-mission strong {font-size:.82rem;margin:0;}
 .ny-mission p,.ny-mission small {display:none;}
 .ny-hero-compact h1 {font-size:1.45rem!important;}
 .ny-hero-compact .ny-eyebrow {font-size:.65rem;}
 [data-testid="stTabs"] [role="tablist"] {gap:.8rem;margin-bottom:1.2rem;}
 [data-testid="stTabs"] [role="tab"] {font-size:.76rem;white-space:normal;min-width:0;flex:1;text-align:left;height:auto;min-height:64px;padding:.5rem 0;}
 .ny-gallery {grid-template-columns:1fr;gap:.8rem;}
 .ny-site {display:grid;grid-template-columns:110px minmax(0,1fr);}
 .ny-site img {height:100%;min-height:170px;}
 .ny-site-body {padding:.85rem;}
 .ny-process {grid-template-columns:1fr;gap:.7rem;margin-top:1.2rem;}
 .ny-process p {margin:.25rem 0;}
 .ny-summary div {padding:.8rem .65rem;}
 .ny-summary strong {font-size:1.4rem;}
 .ny-summary small {font-size:.7rem;}
 .ny-paper {padding:1.2rem;}
}
@media(prefers-reduced-motion:reduce) {* {animation:none!important;transition:none!important;scroll-behavior:auto!important;}}
"""


def inject_styles():
    st.markdown(f"<style>{stylesheet()}</style>", unsafe_allow_html=True)


def header(device: str, *, compact=False):
    mark = """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M3 9V4a1 1 0 0 1 1-1h5M15 3h5a1 1 0 0 1 1 1v5M21 15v5a1 1 0 0 1-1 1h-5M9 21H4a1 1 0 0 1-1-1v-5"/><path d="m7 14 5-7 5 7-5 3-5-3Z"/></svg>"""
    st.markdown(f"""
<div class="ny-top"><div class="ny-brand"><span class="ny-mark">{mark}</span>
<div><div class="ny-wordmark">NYAWANG</div><div class="ny-subline">Mengamati lebih dulu. Memeriksa lebih terarah.</div></div></div>
<div class="ny-top-right"><strong>BAA — Institut Teknologi Bandung</strong><br>CAC 2026</div></div>
<section class="ny-hero{' ny-hero-compact' if compact else ''}"><div><div class="ny-eyebrow">Pra-survei perkotaan / SDG 11</div>
<h1>Dari citra, ke rencana<br><em>pemeriksaan.</em></h1>
<p>Pahami komposisi wilayah, telaah ketidakpastian, lalu alokasikan pemeriksaan sebelum tim berangkat ke lapangan.</p></div>
<div class="ny-mission"><strong>Informasi awal. Keputusan tetap pada petugas.</strong>
<p>Segmentasi tutupan lahan dan dua jalur skrining dari penelitian NYAWANG, dalam satu alur kerja yang dapat ditelusuri.</p>
<small>DINOv3 · E7 asli · {html.escape(device.upper())} · pemrosesan di server ini</small></div></section>
""", unsafe_allow_html=True)


def image_canvas(array: np.ndarray, *, title: str, layer: str, source: str, native_size: tuple[int, int], reference=False):
    image = Image.fromarray(array)
    image.thumbnail((1200, 800), Image.Resampling.NEAREST if layer == "Segmentasi" else Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    image.save(stream, format="PNG" if layer == "Segmentasi" else "JPEG", **({} if layer == "Segmentasi" else {"quality": 88}))
    mime = "image/png" if layer == "Segmentasi" else "image/jpeg"
    encoded = base64.b64encode(stream.getvalue()).decode()
    width, height = native_size
    st.markdown(f"""
<figure class="ny-canvas"><div class="ny-canvas-head"><strong>{html.escape(title)}</strong><span>{html.escape(layer)}</span></div>
<img class="{'ny-reference-image' if reference else 'ny-canvas-image'}" style="display:block;width:100%;height:360px;object-fit:contain" width="{width}" height="{height}" alt="{html.escape(layer)} lokasi {html.escape(title)}"
src="data:{mime};base64,{encoded}">
<figcaption class="ny-canvas-caption"><span>{html.escape(source)}</span><span>{width:,} × {height:,} piksel asli</span></figcaption></figure>
""", unsafe_allow_html=True)


def empty_canvas():
    st.markdown("""<div class="ny-canvas-empty"><strong>Pilih lokasi yang ingin diperiksa.</strong>
<p>Gunakan contoh OpenEarthMap di panel pemeriksaan atau unggah citra RGB Anda sendiri.</p></div>""", unsafe_allow_html=True)


def metrics(built_up: float, confidence: float, entropy: float):
    values = [("Area terbangun", f"{built_up*100:.2f}%"), ("Confidence mentah", f"{confidence*100:.2f}%"),
              ("Entropy prediktif", f"{entropy:.4f}")]
    html_values = "".join(f"<div class='ny-metric'><small>{name}</small><strong>{value.replace('.', ',')}</strong></div>"
                          for name, value in values)
    st.markdown(f"<div class='ny-metrics'>{html_values}</div>", unsafe_allow_html=True)


def ranking_list(frame):
    articles = []
    for row in frame.to_dict("records"):
        priority = row["selected"] and len(frame) > 1
        badge = "priority" if priority else "neutral"
        value = f"{row['score']*100:.2f}%" if row["mode"] == "Area terbangun" else f"{row['score']:.4f}"
        label = "area terbangun" if row["mode"] == "Area terbangun" else "entropy"
        articles.append(f"""
<article class="ny-rank-row" role="listitem"><span class="ny-rank-number">{row['rank']:02d}</span>
<div><div class="ny-rank-name">{html.escape(row['name'])}</div>
<span class="ny-badge {badge}">{html.escape(row['status'])}</span>
<p class="ny-rank-reason">{html.escape(row['reason'])}</p></div>
<div class="ny-rank-value">{value.replace('.', ',')}<small>{label}</small></div></article>""")
    st.markdown("<div class='ny-rank-list' role='list' aria-label='Peringkat prioritas lokasi'>" + "".join(articles) + "</div>",
                unsafe_allow_html=True)


def input_gallery(items, names, analyzed=False):
    cards = []
    for index, item in enumerate(items, 1):
        image = Image.fromarray(item["rgb"])
        image.thumbnail((420, 420))
        stream = io.BytesIO()
        image.save(stream, "JPEG", quality=85)
        encoded = base64.b64encode(stream.getvalue()).decode()
        height, width = item["rgb"].shape[:2]
        title = html.escape(names[item["id"]])
        state = "RGB asli · hasil tersedia" if analyzed else "RGB asli · belum dianalisis"
        cards.append(f"""<article class="ny-site">
<img src="data:image/jpeg;base64,{encoded}" alt="Citra asli lokasi {title}" width="420" height="420">
<div class="ny-site-body"><span class="ny-site-index">WILAYAH {index:02d}</span><h3>{title}</h3>
<p>{width} × {height} piksel<br>{html.escape(item['source'])}</p>
<span class="ny-site-tag">{state}</span></div></article>""")
    if cards:
        st.markdown('<div class="ny-gallery">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    else:
        empty_canvas()
    st.markdown("""<div class="ny-process">
<div><strong>01 / Petakan tutupan lahan</strong><p>Delapan kelas dari citra resolusi asli, bukan satu label untuk seluruh wilayah.</p></div>
<div><strong>02 / Telaah hasilnya</strong><p>Bandingkan RGB dan segmentasi. Lihat komposisi serta ketidakpastian prediksi.</p></div>
<div><strong>03 / Susun pemeriksaan</strong><p>Pilih jalur skrining, sesuaikan kapasitas, dan catat hasil peninjauan petugas.</p></div>
</div>""", unsafe_allow_html=True)


def composition(fractions, labels, colors):
    segments, rows = [], []
    for fraction, label, color in zip(fractions, labels, colors):
        rgb = f"rgb({int(color[0])},{int(color[1])},{int(color[2])})"
        percent = float(fraction) * 100
        segments.append(f'<span style="width:{percent}%;background:{rgb}" title="{html.escape(label)}: {percent:.2f}%"></span>')
        rows.append(f'<div class="ny-class"><i style="background:{rgb}" aria-hidden="true"></i><span>{html.escape(label)}</span><strong>{percent:.2f}%</strong></div>')
    st.markdown('<div class="ny-composition" aria-hidden="true">' + "".join(segments) + "</div>" + "".join(rows),
                unsafe_allow_html=True)


def plan_summary(n, k, reviewed):
    values = [(str(n), "wilayah dianalisis", "Satu citra = satu unit skrining"),
              (str(k), "masuk kuota pemeriksaan", "Sesuai jalur skrining yang dipilih"),
              (f"{reviewed}/{n}", "sudah ditelaah petugas", "Catatan sesi, bukan validasi lapangan")]
    st.markdown('<div class="ny-summary">' + "".join(
        f"<div><small>{label}</small><strong>{value}</strong><small>{detail}</small></div>"
        for value, label, detail in values) + "</div>", unsafe_allow_html=True)
