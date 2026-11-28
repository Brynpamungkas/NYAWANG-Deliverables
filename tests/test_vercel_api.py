"""No fake predictions: integration tests use the original model or explicitly skip."""
import hashlib
import io
import os
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import artifacts, server


@pytest.fixture
def client(monkeypatch, tmp_path):
    for key in ("NYAWANG_CHECKPOINT", "NYAWANG_CHECKPOINT_URL", "NYAWANG_ACCESS_CODE",
                "NYAWANG_SAMPLE_BASE_URL", "NYAWANG_SAMPLE_DIR"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path / "missing"))
    with TestClient(server.create_app()) as value:
        yield value


def test_health_and_catalog_do_not_need_a_model_or_invent_images(client):
    health = client.get("/api/health")
    assert health.status_code == 200 and not health.json()["model_configured"]
    assert health.json()["limits"]["file_bytes"] == 4 * 1024**2
    assert "NYAWANG_CHECKPOINT_URL" in client.post("/api/predict").json()["detail"]
    catalog = client.get("/api/catalog").json()
    assert len(catalog) == 4 and not any(row["available"] for row in catalog)
    assert client.get("/api/example?sample_id=not-an-id").status_code == 503
    assert health.headers["cache-control"] == "no-store, private"


def test_access_code_and_same_origin_guard(client, monkeypatch):
    monkeypatch.setenv("NYAWANG_ACCESS_CODE", "unit-test-code-not-a-real-secret")
    assert client.get("/api/catalog").status_code == 401
    assert client.get("/api/catalog", headers={"X-Nyawang-Access-Code": "unit-test-code-not-a-real-secret"}).status_code == 200
    assert client.get("/api/catalog", headers={"Origin": "https://unrelated.invalid"}).status_code == 403
    assert client.get("/api/health").json()["access_code_required"]


def test_upload_requires_permission_raw_format_and_bounded_body(client):
    assert client.post("/api/inspect", content=b"invalid").status_code == 403
    permitted = {"X-Nyawang-Image-Permission": "yes"}
    assert client.post("/api/inspect", content=b"invalid", headers=permitted).status_code == 415
    permitted["Content-Type"] = "application/octet-stream"
    assert client.post("/api/inspect", content=b"invalid", headers=permitted).status_code == 422
    permitted["Content-Length"] = str(artifacts.MAX_INPUT_BYTES + 1)
    assert client.post("/api/inspect", content=b"", headers=permitted).status_code == 413


def test_invalid_private_url_does_not_echo_credentials_or_fetch_http():
    with pytest.raises(artifacts.ArtifactError) as error:
        artifacts.download("http://example.invalid/secret-url", "private-value", 100)
    assert "secret-url" not in str(error.value) and "private-value" not in str(error.value)


def test_sample_integrity_and_path_safety(monkeypatch, tmp_path):
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path))
    row = artifacts.catalog()[0]
    path = artifacts.local_sample_path(row)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"not the original sample")
    with pytest.raises(artifacts.ArtifactError, match="SHA-256"):
        artifacts.sample_bytes(row["id"])
    with pytest.raises(artifacts.ArtifactError):
        artifacts.local_sample_path({"relative_path": "../outside.tif"})


def test_wrong_checkpoint_is_not_replaced(client, monkeypatch, tmp_path):
    path = tmp_path / "bad.pt"
    path.write_bytes(b"not a model")
    monkeypatch.setenv("NYAWANG_CHECKPOINT", str(path))
    from PIL import Image
    data = io.BytesIO()
    Image.new("RGB", (3, 3)).save(data, "PNG")
    server.runner.cache_clear()
    response = client.post("/api/predict", content=data.getvalue(), headers={
        "Content-Type": "application/octet-stream", "X-Nyawang-Image-Permission": "yes",
    })
    assert response.status_code == 503 and "images" not in response.json()
    server.runner.cache_clear()


def test_redirect_never_forwards_bearer_to_a_different_origin():
    from urllib.request import Request
    request = Request("https://private.invalid/model", headers={"Authorization": "Bearer unit-test-placeholder"})
    result = artifacts.SafeRedirect().redirect_request(
        request, None, 302, "redirect", {}, "https://storage.invalid/signed-download")
    assert result.get_header("Authorization") is None
    with pytest.raises(artifacts.ArtifactError):
        artifacts.SafeRedirect().redirect_request(request, None, 302, "redirect", {}, "http://storage.invalid/model")


def test_real_e7_native_maps_and_preflight():
    from PIL import Image
    import base64
    checkpoint = os.environ.get("NYAWANG_TEST_CHECKPOINT")
    sample_root = os.environ.get("NYAWANG_TEST_SAMPLE_DIR")
    if not checkpoint or not sample_root:
        pytest.skip("Set explicit owner-authorized NYAWANG_TEST_CHECKPOINT and NYAWANG_TEST_SAMPLE_DIR.")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("NYAWANG_CHECKPOINT", checkpoint)
        patch.setenv("NYAWANG_SAMPLE_DIR", sample_root)
        patch.delenv("NYAWANG_ACCESS_CODE", raising=False)
        server.runner.cache_clear()
        client = TestClient(server.create_app())
        sample = artifacts.catalog()[0]
        data = artifacts.local_sample_path(sample).read_bytes()
        headers = {"Content-Type": "application/octet-stream", "X-Nyawang-Image-Permission": "yes"}
        inspected = client.post("/api/inspect", content=data, headers=headers)
        assert inspected.status_code == 200 and inspected.json()["width"] == 650
        response = client.post("/api/predict?sample_id=" + sample["id"])
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store, private"
        body = response.json()
        assert body["checkpoint_sha256"] == artifacts.EXPECTED_SHA256
        assert body["image_sha256"] == hashlib.sha256(data).hexdigest()
        assert (body["width"], body["height"], body["tiles"]) == (650, 650, 4)
        assert abs(sum(body["fractions"]) - 1) < 1e-12
        for key in ("mask", "overlay", "confidence", "entropy"):
            image = Image.open(io.BytesIO(base64.b64decode(body["images"][key].split(",")[1])))
            assert image.size == (650, 650)
            if key == "mask":
                assert image.mode == "P" and image.info["checkpoint_sha256"] == artifacts.EXPECTED_SHA256
        server.runner.cache_clear()
