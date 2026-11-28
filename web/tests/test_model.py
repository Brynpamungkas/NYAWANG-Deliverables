import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
import torch

import model
from screening import BUILT_UP, QUALITY, csv_export, overlay_image, png_export, rank_locations


def test_missing_and_wrong_checkpoint_never_make_predictions(tmp_path, monkeypatch):
    with pytest.raises(model.CheckpointError, match="belum tersedia"):
        model.load_runner(tmp_path / "missing.pt")
    wrong = tmp_path / "wrong.pt"
    wrong.write_bytes(b"not a trained checkpoint")
    def forbidden(*args, **kwargs):
        pytest.fail("Unverified checkpoint must not be deserialized")
    monkeypatch.setattr(torch, "load", forbidden)
    with pytest.raises(model.CheckpointError, match="SHA-256"):
        model.load_runner(wrong)


@pytest.mark.integration
def test_original_checkpoint_integrity_and_full_strict_load(runner):
    assert runner.metadata["sha256"] == model.EXPECTED_SHA256
    assert model.file_sha256(model.checkpoint_path()) == model.EXPECTED_SHA256
    assert runner.metadata["strict"] and runner.metadata["weights_only"]
    assert runner.metadata["experiment"] == "E7_full" and runner.metadata["best_epoch"] == 11
    assert runner.net.layers == [3, 6, 9, 12]
    assert runner.net.backbone.config.num_register_tokens == 4
    assert sum(p.numel() for p in runner.net.parameters()) == 22707592
    assert all(not p.requires_grad for p in runner.net.parameters())


@pytest.mark.integration
def test_real_multi_image_inference_and_exports(runner, real_samples):
    artifacts = Path(__file__).parent / "artifacts"
    artifacts.mkdir(exist_ok=True)
    records, metrics = [], []
    for path in real_samples[:2]:
        rgb = model.decode_image(path.read_bytes())
        progress = []
        result = runner.predict(rgb, lambda done, total: progress.append((done, total)))
        assert result.mask.shape == rgb.shape[:2] == result.confidence.shape == result.entropy.shape
        assert result.mask.dtype == np.uint8 and result.mask.min() >= 0 and result.mask.max() < 8
        assert np.isfinite(result.confidence).all() and np.isfinite(result.entropy).all()
        assert 0 <= result.confidence.min() <= result.confidence.max() <= 1
        assert 0 <= result.entropy.min() <= result.entropy.max() <= 1
        assert np.isclose(result.fractions.sum(), 1, atol=1e-12) and len(result.fractions) == 8
        assert progress == [(i, result.tiles) for i in range(1, result.tiles + 1)]
        output = png_export(result.mask, semantic=True)
        with Image.open(io.BytesIO(output)) as image:
            assert image.size == (rgb.shape[1], rgb.shape[0])
            np.testing.assert_array_equal(np.asarray(image), result.mask)
        (artifacts / f"{path.stem}_mask.png").write_bytes(output)
        (artifacts / f"{path.stem}_overlay.png").write_bytes(png_export(overlay_image(rgb, result.mask)))
        row = {"id": path.stem, "name": path.stem, "built_up_fraction": result.built_up_fraction,
               "mean_entropy": float(result.entropy.mean()), "mean_confidence": float(result.confidence.mean())}
        records.append(row)
        metrics.append({"source": str(path), "native_shape": list(rgb.shape), "output_shape": list(result.mask.shape),
                        "class_percent_total": float(result.fractions.sum() * 100),
                        "confidence_range": [float(result.confidence.min()), float(result.confidence.max())],
                        "entropy_range": [float(result.entropy.min()), float(result.entropy.max())],
                        "seconds": result.elapsed_seconds, "tiles": result.tiles, **row})
    for mode in (BUILT_UP, QUALITY):
        ranked = rank_locations(records, mode, fraction=0.3)
        assert ranked.selected.sum() == 1
        assert ranked.score.is_monotonic_decreasing
        (artifacts / f"ranking_{mode.split()[0]}.csv").write_bytes(csv_export(ranked))
    (artifacts / "real_inference_report.json").write_text(json.dumps({
        "checkpoint_sha256": runner.metadata["sha256"], "device": runner.device,
        "real_images": len(metrics), "synthetic": False, "training": False, "results": metrics,
    }, indent=2))


@pytest.mark.integration
def test_padding_keeps_non_multiple_native_size(runner, real_samples):
    # A native, unresized crop of an actual image exercises both padded axes.
    rgb = model.decode_image(real_samples[0].read_bytes())[:519, :517]
    result = runner.predict(rgb)
    assert result.mask.shape == (519, 517) and result.tiles == 4
    assert np.isclose(result.fractions.sum(), 1)
