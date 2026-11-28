"""Same-origin stateless API; only immutable E7 weights are shared across requests."""
import base64
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import hmac
import io
import json
import math
import os
from pathlib import Path
import sys
import threading
from urllib.parse import unquote, urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from . import artifacts

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))
os.environ.setdefault("NYAWANG_CPU_THREADS", "1")
_inference_slot = threading.BoundedSemaphore(1)


@lru_cache(maxsize=1)
def core():
    # Lazy import: health/static UI work even before model/deployment configuration.
    import model
    import screening
    return model, screening


@lru_cache(maxsize=1)
def runner():
    return core()[0].load_runner(artifacts.checkpoint(), device="cpu")


def check_access(request: Request):
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403, "Permintaan lintas origin tidak diizinkan.")
    required = os.environ.get("NYAWANG_ACCESS_CODE", "")
    if required and not hmac.compare_digest(request.headers.get("x-nyawang-access-code", ""), required):
        raise HTTPException(401, "Kode akses tidak cocok.")


def preview(rgb) -> bytes:
    image = Image.fromarray(rgb)
    image.thumbnail((1200, 1200))
    stream = io.BytesIO()
    image.save(stream, "JPEG", quality=90)
    return stream.getvalue()


def data_url(data: bytes, mime="image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode()


async def read_upload(request: Request) -> bytes:
    if request.headers.get("x-nyawang-image-permission") != "yes":
        raise HTTPException(403, "Konfirmasi izin penggunaan citra diperlukan.")
    if request.headers.get("content-type", "").split(";")[0] != "application/octet-stream":
        raise HTTPException(415, "Kirim berkas RGB asli sebagai application/octet-stream.")
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > artifacts.MAX_INPUT_BYTES:
        raise HTTPException(413, "Maksimum 4 MiB per permintaan pada target Vercel.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > artifacts.MAX_INPUT_BYTES:
            raise HTTPException(413, "Maksimum 4 MiB per permintaan pada target Vercel.")
    return bytes(data)


def predict(data: bytes, name: str, sample_id: str | None):
    if not _inference_slot.acquire(blocking=False):
        raise HTTPException(429, "Model sedang memproses permintaan lain. Coba kembali sesaat lagi.",
                            headers={"Retry-After": "5"})
    try:
        model, screening = core()
        rgb = model.decode_image(data)
        result = runner().predict(rgb)
        return {
            "id": ("oem:" + sample_id) if sample_id else "upload:" + hashlib.sha256(data).hexdigest(),
            "name": name[:80], "source": "OpenEarthMap" if sample_id else "Citra unggahan Anda",
            "image_sha256": hashlib.sha256(data).hexdigest(),
            "checkpoint_sha256": artifacts.EXPECTED_SHA256,
            "width": rgb.shape[1], "height": rgb.shape[0],
            "tiles": result.tiles, "elapsed_seconds": result.elapsed_seconds,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "fractions": result.fractions.tolist(),
            "built_up_fraction": result.built_up_fraction,
            "mean_confidence": float(result.confidence.mean(dtype="float64")),
            "mean_entropy": float(result.entropy.mean(dtype="float64")),
            "images": {
                "rgb": data_url(preview(rgb), "image/jpeg"),
                "mask": data_url(screening.png_export(result.mask, semantic=True, kind="mask")),
                "overlay": data_url(screening.png_export(screening.overlay_image(rgb, result.mask), kind="overlay")),
                "confidence": data_url(screening.png_export(screening.heatmap(result.confidence, "confidence"), kind="confidence")),
                "entropy": data_url(screening.png_export(screening.heatmap(result.entropy, "entropy"), kind="entropy")),
            },
        }
    finally:
        _inference_slot.release()


def create_app():
    app = FastAPI(title="NYAWANG E7 API", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def privacy_headers(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, private"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(artifacts.ArtifactError)
    async def artifact_error(request, error):
        return JSONResponse({"detail": str(error)}, status_code=503,
                            headers={"Cache-Control": "no-store, private"})

    @app.get("/api/health")
    def health():
        return {
            "status": "ok", "model_configured": artifacts.configured_checkpoint(),
            "model_verified_on_inference": True,
            "access_code_required": bool(os.environ.get("NYAWANG_ACCESS_CODE")),
            "checkpoint_sha256": artifacts.EXPECTED_SHA256,
            "limits": {"file_bytes": artifacts.MAX_INPUT_BYTES, "files": 8,
                       "total_pixels": 8_388_608, "image_pixels": artifacts.MAX_PIXELS},
            "persistence": "client-memory-only", "training": False,
        }

    @app.get("/api/catalog")
    def list_examples(request: Request):
        check_access(request)
        return [{"id": row["id"], "title": row["title"], "width": row["width"], "height": row["height"],
                 "available": artifacts.sample_available(row), "source": "OpenEarthMap"}
                for row in artifacts.catalog()]

    @app.get("/api/example")
    async def example(request: Request, sample_id: str):
        check_access(request)
        def read():
            row, data = artifacts.sample_bytes(sample_id)
            return preview(core()[0].decode_image(data))
        try:
            data = await run_in_threadpool(read)
        except artifacts.ArtifactError:
            raise
        except Exception:
            raise HTTPException(422, "Citra contoh tidak dapat dibaca.") from None
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store, private"})

    @app.post("/api/predict")
    async def inference(request: Request, sample_id: str | None = None):
        check_access(request)
        if not artifacts.configured_checkpoint():
            raise HTTPException(503, "Model E7 belum dipasang. Administrator perlu mengatur NYAWANG_CHECKPOINT_URL.")
        if sample_id:
            row, data = await run_in_threadpool(artifacts.sample_bytes, sample_id)
            name = row["title"]
        else:
            data = await read_upload(request)
            name = "".join(c for c in unquote(request.headers.get("x-nyawang-name", "Citra unggahan"))
                           if c.isprintable()).strip()[:80] or "Citra unggahan"
        try:
            payload = await run_in_threadpool(predict, data, name, sample_id)
        except (HTTPException, artifacts.ArtifactError):
            raise
        except Exception as error:
            model = core()[0]
            if isinstance(error, model.ImageValidationError):
                raise HTTPException(422, str(error)) from None
            if isinstance(error, model.CheckpointError):
                raise HTTPException(503, "Verifikasi/pemuatan checkpoint E7 gagal. Periksa SHA dan konfigurasi server.") from None
            raise HTTPException(500, "Inference gagal. Tidak ada hasil parsial atau prediksi pengganti.") from None
        text = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        # Streaming avoids Vercel's 4.5 MB non-streamed response limit for native-grid PNGs.
        def chunks():
            for offset in range(0, len(text), 32768):
                yield text[offset:offset + 32768].encode("utf-8")
        return StreamingResponse(chunks(), media_type="application/json",
                                 headers={"Cache-Control": "no-store, private", "X-Accel-Buffering": "no"})

    @app.post("/api/inspect")
    async def inspect_image(request: Request):
        check_access(request)
        data = await read_upload(request)
        def inspect():
            rgb = core()[0].decode_image(data)
            return {"width": rgb.shape[1], "height": rgb.shape[0],
                    "image_sha256": hashlib.sha256(data).hexdigest(),
                    "preview": data_url(preview(rgb), "image/jpeg")}
        try:
            return await run_in_threadpool(inspect)
        except Exception as error:
            if isinstance(error, core()[0].ImageValidationError):
                raise HTTPException(422, str(error)) from None
            raise HTTPException(422, "Berkas tidak dapat divalidasi sebagai RGB.") from None

    if not os.environ.get("VERCEL"):
        public = ROOT / "public"
        app.mount("/assets", StaticFiles(directory=public / "assets", check_dir=False), name="assets")

        @app.get("/", include_in_schema=False)
        def frontend():
            if not (public / "index.html").is_file():
                return JSONResponse({"detail": "Jalankan npm ci && npm run build untuk membangun frontend."}, status_code=503)
            return FileResponse(public / "index.html")
    return app
