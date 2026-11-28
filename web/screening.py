"""Two separate relative screening objectives; no absolute survey-need classifier."""
from __future__ import annotations

import io
import json
import math
import re
from typing import Iterable

import numpy as np
import pandas as pd
from PIL import Image, PngImagePlugin

from model import CLASS_NAMES, COLORS, EXPECTED_SHA256

BUILT_UP = "Area terbangun"
QUALITY = "Kendali mutu prediksi"
NOT_SELECTED = "Belum Diprioritaskan"
SINGLE_STATUS = "Indikator saja · satu lokasi"


def visit_count(n: int, *, fraction: float | None = None, count: int | None = None) -> int:
    if n < 0 or (fraction is None) == (count is None):
        raise ValueError("Pilih tepat satu jenis anggaran.")
    if count is not None:
        if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= n:
            raise ValueError("Jumlah kunjungan harus antara 0 dan jumlah lokasi.")
        return count
    if not math.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError("Persentase anggaran harus 0–100%.")
    # Stable mathematical ceil; avoid 100*0.07 becoming 7.000000000000001.
    from decimal import Decimal, ROUND_CEILING
    return int((Decimal(n) * Decimal(str(fraction))).to_integral_value(rounding=ROUND_CEILING))


def rank_locations(records: Iterable[dict], mode: str, *, fraction: float | None = None,
                   count: int | None = None) -> pd.DataFrame:
    if mode not in (BUILT_UP, QUALITY):
        raise ValueError("Tujuan skrining tidak dikenal.")
    rows = [dict(row) for row in records]
    k = visit_count(len(rows), fraction=fraction, count=count)
    if not rows:
        return pd.DataFrame()
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("ID lokasi harus unik.")
    field = "built_up_fraction" if mode == BUILT_UP else "mean_entropy"
    for row in rows:
        for key in ("built_up_fraction", "mean_entropy", "mean_confidence"):
            if not math.isfinite(row[key]) or not 0 <= row[key] <= 1:
                raise ValueError("Indikator harus finite dan berada pada 0–1.")
    rows.sort(key=lambda row: (-row[field], row["id"]))
    for index, row in enumerate(rows, 1):
        selected = index <= k
        row.update(rank=index, budget_k=k, selected=selected, mode=mode, score=row[field])
        selected_label = "Prioritas Survei" if mode == BUILT_UP else "Prioritas Verifikasi"
        row["status"] = selected_label if selected else NOT_SELECTED
        indicator = (f"Area terbangun {row['built_up_fraction'] * 100:.2f}% (bangunan + jalan + perkerasan)."
                     if mode == BUILT_UP else f"Entropy prediktif rata-rata {row['mean_entropy']:.4f} (skala 0–1).")
        if len(rows) == 1:
            row["status"] = SINGLE_STATUS
            row["reason"] = indicator + " Tambahkan lokasi pembanding; tidak ada penilaian kebutuhan survei absolut."
        else:
            quota = f"Masuk kuota {k} dari {len(rows)} lokasi." if selected else f"Di luar kuota {k} dari {len(rows)} lokasi."
            row["reason"] = indicator + " " + quota
    return pd.DataFrame(rows)


def csv_export(frame: pd.DataFrame) -> bytes:
    """Neutralize spreadsheet formulas in user-controlled text, preserve numeric data."""
    safe = frame.copy()
    for name in safe.select_dtypes(include=["object", "str"]).columns:
        safe[name] = safe[name].map(
            lambda value: "'" + value
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
            else value
        )
    return safe.to_csv(index=False).encode("utf-8-sig")


def color_mask(mask: np.ndarray) -> np.ndarray:
    if mask.ndim != 2 or mask.dtype != np.uint8 or mask.size == 0 or mask.max() >= 8:
        raise ValueError("Mask harus uint8 dengan ID kelas 0–7.")
    return COLORS[mask]


def overlay_image(rgb: np.ndarray, mask: np.ndarray, opacity: float = 0.45) -> np.ndarray:
    if rgb.shape[:2] != mask.shape or not 0 <= opacity <= 1:
        raise ValueError("Ukuran overlay tidak cocok atau opacity tidak valid.")
    return np.rint(rgb.astype(np.float32) * (1 - opacity) + color_mask(mask) * opacity).clip(0, 255).astype(np.uint8)


def heatmap(values: np.ndarray, kind: str) -> np.ndarray:
    if kind not in ("confidence", "entropy"):
        raise ValueError("Jenis peta tidak dikenal.")
    if not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
        raise ValueError("Nilai peta harus berada pada 0–1.")
    low = np.array([241, 245, 243], dtype=np.float32)
    high = np.array([8, 127, 112] if kind == "confidence" else [180, 83, 9], dtype=np.float32)
    return np.rint(low + values[:, :, None] * (high - low)).astype(np.uint8)


def png_export(array: np.ndarray, *, semantic: bool = False, kind: str = "") -> bytes:
    output = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    info.add_text("checkpoint_sha256", EXPECTED_SHA256)
    info.add_text("description", kind or "NYAWANG E7 inference, native-resolution pixels")
    if semantic:
        color_mask(array)  # validate IDs
        image = Image.fromarray(array).convert("P")
        image.putpalette(COLORS.ravel().tolist() + [0] * (768 - 24))
        info.add_text("class_ids", json.dumps(dict(enumerate(CLASS_NAMES))))
    else:
        image = Image.fromarray(array)
    image.save(output, format="PNG", pnginfo=info)
    return output.getvalue()


def safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:60] or "lokasi"


def efficiency_simulation(n: int, k: int, cost_per_site: float, hours_per_site: float,
                          screening_cost: float, screening_hours: float) -> dict:
    if not 0 <= k <= n or any(not math.isfinite(x) or x < 0 for x in
                             (cost_per_site, hours_per_site, screening_cost, screening_hours)):
        raise ValueError("Input simulasi harus non-negatif dan kuota tidak boleh melebihi jumlah lokasi.")
    before_cost, after_cost = n * cost_per_site, k * cost_per_site + screening_cost
    before_hours, after_hours = n * hours_per_site, k * hours_per_site + screening_hours
    return {"cost_without": before_cost, "cost_with": after_cost,
            "cost_difference": before_cost - after_cost, "hours_without": before_hours,
            "hours_with": after_hours, "hours_difference": before_hours - after_hours}
