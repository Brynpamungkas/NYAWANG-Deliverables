import json

import pytest

import examples
from model import ImageValidationError


def test_verified_original_examples_and_empty_selection(available_oem_examples):
    catalog = examples.example_catalog()
    assert len(catalog) == 4
    assert all(row["available"] for row in catalog)
    items, errors = examples.load_examples([row["id"] for row in catalog])
    assert not errors and len(items) == 4
    assert {tuple(row["rgb"].shape[:2]) for row in items} == {(650, 650), (1000, 1000)}
    assert all(item["source"] == "OpenEarthMap" for item in items)
    assert examples.load_examples([]) == ([], [])


def test_unknown_and_missing_samples_never_generate_replacements(monkeypatch, tmp_path):
    items, errors = examples.load_examples(["unknown"])
    assert not items and errors
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path))
    items, errors = examples.load_examples(["shanghai/shanghai_5"])
    assert not items and "belum terpasang" in errors[0]


def test_sample_path_traversal_rejected():
    for path in ("../secret.tif", "/etc/passwd", "data\\secret.tif"):
        with pytest.raises(ImageValidationError):
            examples.sample_path({"relative_path": path})


def test_tampered_sample_not_used(monkeypatch, tmp_path):
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path))
    catalog = examples.example_catalog()
    record = catalog[0]
    path = tmp_path / record["relative_path"]
    path.parent.mkdir(parents=True)
    path.write_bytes(b"not the original image")
    items, errors = examples.load_examples([record["id"]])
    assert not items and "SHA-256" in errors[0]


def test_contrast_for_main_text_controls_and_badges():
    def luminance(color):
        components = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in components]
        return sum(c * weight for c, weight in zip(linear, (.2126, .7152, .0722)))
    for foreground, background in [
        ("#FFFFFF", "#087F70"), ("#172B26", "#F7F9F8"),
        ("#526660", "#FFFFFF"), ("#92400E", "#FFF3DE"),
    ]:
        a, b = sorted([luminance(foreground), luminance(background)])
        assert (b + .05) / (a + .05) >= 4.5
