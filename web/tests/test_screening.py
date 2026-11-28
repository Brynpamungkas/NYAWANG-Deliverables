import io
import math

import numpy as np
import pandas as pd
from PIL import Image
import pytest

from screening import (
    BUILT_UP, QUALITY, NOT_SELECTED, SINGLE_STATUS, color_mask, csv_export,
    efficiency_simulation, heatmap, overlay_image, png_export, rank_locations, visit_count,
)


def locations():
    return [
        {"id": "z", "name": "Lokasi Z", "built_up_fraction": 0.8, "mean_entropy": 0.1, "mean_confidence": 0.9},
        {"id": "a", "name": "Lokasi A", "built_up_fraction": 0.2, "mean_entropy": 0.9, "mean_confidence": 0.3},
        {"id": "b", "name": "Lokasi B", "built_up_fraction": 0.8, "mean_entropy": 0.4, "mean_confidence": 0.7},
    ]


@pytest.mark.parametrize("n,q,k", [(528, 0.3, 159), (8, 0.3, 3), (100, 0.07, 7), (3, 0, 0), (3, 1, 3), (0, 0.3, 0)])
def test_mathematical_budget(n, q, k):
    assert visit_count(n, fraction=q) == k


@pytest.mark.parametrize("kwargs", [{}, {"fraction": -0.1}, {"fraction": 1.1}, {"fraction": math.nan},
                                   {"count": 4}, {"count": True}, {"count": 1.5},
                                   {"fraction": 0.3, "count": 1}])
def test_invalid_budget(kwargs):
    with pytest.raises(ValueError):
        visit_count(3, **kwargs)


def test_objectives_are_separate_and_ties_use_id():
    a = rank_locations(locations(), BUILT_UP, fraction=0.3)
    b = rank_locations(reversed(locations()), QUALITY, count=1)
    assert a.id.tolist() == ["b", "z", "a"]
    assert b.id.tolist() == ["a", "b", "z"]
    assert a.selected.sum() == b.selected.sum() == 1
    assert a.iloc[0].status == "Prioritas Survei"
    assert b.iloc[0].status == "Prioritas Verifikasi"
    assert a.iloc[1].status == NOT_SELECTED
    assert rank_locations(locations(), BUILT_UP, fraction=0).selected.sum() == 0


def test_names_do_not_change_tied_rank():
    rows = locations()
    rows[0]["name"], rows[2]["name"] = "AAA", "ZZZ"
    assert rank_locations(rows, BUILT_UP, count=1).id.tolist() == ["b", "z", "a"]


def test_single_is_indicators_not_absolute_priority():
    row = rank_locations(locations()[:1], BUILT_UP, fraction=0.3).iloc[0]
    assert row.status == SINGLE_STATUS
    assert "lokasi pembanding" in row.reason and "tidak ada penilaian" in row.reason


def test_invalid_indicators_and_duplicate_ids():
    rows = locations()
    rows[0]["mean_entropy"] = math.inf
    with pytest.raises(ValueError):
        rank_locations(rows, QUALITY, count=1)
    rows = locations()
    rows[0]["id"] = rows[1]["id"]
    with pytest.raises(ValueError):
        rank_locations(rows, QUALITY, count=1)


def test_csv_excel_formula_protection_and_numeric_values():
    rows = locations()
    rows[0]["name"] = "=HYPERLINK(\"https://bad.invalid\")"
    result = rank_locations(rows, BUILT_UP, count=1)
    exported = csv_export(result)
    parsed = pd.read_csv(io.BytesIO(exported))
    assert parsed.loc[parsed.id == "z", "name"].iloc[0].startswith("'=")
    assert parsed.selected.sum() == 1 and parsed.built_up_fraction.max() == 0.8


def test_png_keeps_class_ids_palette_dimensions_and_metadata():
    mask = np.arange(8, dtype=np.uint8).reshape(2, 4)
    with Image.open(io.BytesIO(png_export(mask, semantic=True))) as im:
        assert im.size == (4, 2) and im.mode == "P"
        np.testing.assert_array_equal(np.asarray(im), mask)
        np.testing.assert_array_equal(np.asarray(im.convert("RGB")), color_mask(mask))
        assert "checkpoint_sha256" in im.info and "class_ids" in im.info
    rgb = np.full((2, 4, 3), 128, np.uint8)
    assert overlay_image(rgb, mask).shape == rgb.shape
    for kind in ("entropy", "confidence"):
        assert heatmap(np.array([[0.0, 1.0]], dtype=np.float32), kind).shape == (1, 2, 3)


def test_paper_simulation_example_is_calculated_not_a_claim():
    result = efficiency_simulation(100, 30, 250000, 3, 1000000, 10)
    assert result["cost_without"] == 25000000 and result["cost_with"] == 8500000
    assert result["cost_difference"] == 16500000
    assert result["hours_without"] == 300 and result["hours_with"] == 100
    assert result["hours_difference"] == 200
    assert efficiency_simulation(2, 2, 100, 1, 10, 1)["cost_difference"] == -10
    with pytest.raises(ValueError):
        efficiency_simulation(1, 2, 100, 1, 0, 0)
