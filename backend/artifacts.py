"""Operator-configured private artifact access. No client-controlled remote URLs."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import threading
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b"
MAX_INPUT_BYTES = 4 * 1024**2
MAX_PIXELS = 4_194_304
_download_lock = threading.Lock()


class ArtifactError(Exception):
    pass


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ArtifactError("Pengalihan artefak harus tetap HTTPS.")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urlsplit(req.full_url).netloc != urlsplit(newurl).netloc:
            redirected.remove_header("Authorization")
        return redirected


def download(url: str, bearer: str, limit: int) -> bytes:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ArtifactError("URL artefak harus HTTPS tanpa kredensial di URL.")
    headers = {"Accept": "application/octet-stream", "User-Agent": "NYAWANG-artifact-loader/1"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    try:
        with build_opener(SafeRedirect()).open(Request(url, headers=headers), timeout=45) as response:
            if int(response.headers.get("Content-Length", "0")) > limit:
                raise ArtifactError("Artefak melampaui batas ukuran.")
            data = response.read(limit + 1)
        if len(data) > limit:
            raise ArtifactError("Artefak melampaui batas ukuran.")
        return data
    except ArtifactError:
        raise
    except Exception:
        # Never disclose a credential-bearing URL, response, or token to the client/log.
        raise ArtifactError("Artefak privat tidak dapat diambil. Periksa konfigurasi dan masa berlaku akses.") from None


def configured_checkpoint() -> bool:
    local = os.environ.get("NYAWANG_CHECKPOINT")
    return bool((local and Path(local).is_file()) or os.environ.get("NYAWANG_CHECKPOINT_URL"))


def checkpoint() -> Path:
    local = os.environ.get("NYAWANG_CHECKPOINT")
    if local:
        if not Path(local).is_file():
            raise ArtifactError("Checkpoint lokal belum dipasang.")
        return Path(local)
    url = os.environ.get("NYAWANG_CHECKPOINT_URL", "")
    if not url:
        raise ArtifactError("Model E7 belum dipasang. Administrator perlu mengatur NYAWANG_CHECKPOINT_URL.")
    folder = Path(tempfile.gettempdir()) / "nyawang-e7"
    target = folder / f"{EXPECTED_SHA256}.pt"
    with _download_lock:
        if target.is_file():
            # model.load_runner verifies the actual bytes again before loading.
            return target
        data = download(url, os.environ.get("NYAWANG_CHECKPOINT_BEARER", ""), 128 * 1024**2)
        if hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
            raise ArtifactError("SHA-256 checkpoint tidak cocok. Tidak ada model pengganti.")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
            staged = Path(stream.name)
            try:
                stream.write(data)
                stream.flush()
                os.fchmod(stream.fileno(), 0o600)
                staged.replace(target)
            finally:
                staged.unlink(missing_ok=True)
    return target


def catalog() -> list[dict]:
    return json.loads((ROOT / "web/assets/example_catalog.json").read_text())


def local_sample_path(row: dict) -> Path:
    relative = PurePosixPath(row["relative_path"])
    if relative.is_absolute() or ".." in relative.parts or "\\" in str(relative):
        raise ArtifactError("Path katalog tidak aman.")
    root = Path(os.environ.get("NYAWANG_SAMPLE_DIR", ROOT / "web/assets/private_samples")).resolve()
    path = root.joinpath(*relative.parts).resolve()
    if not path.is_relative_to(root):
        raise ArtifactError("Path katalog keluar dari direktori contoh.")
    return path


def sample_available(row: dict) -> bool:
    return local_sample_path(row).is_file() or bool(os.environ.get("NYAWANG_SAMPLE_BASE_URL"))


def sample_bytes(sample_id: str) -> tuple[dict, bytes]:
    row = next((row for row in catalog() if row["id"] == sample_id), None)
    if row is None:
        raise ArtifactError("ID contoh tidak ada di katalog.")
    path = local_sample_path(row)
    if path.is_file():
        if path.stat().st_size > MAX_INPUT_BYTES:
            raise ArtifactError("Ukuran contoh melampaui batas deployment.")
        data = path.read_bytes()
    else:
        base = os.environ.get("NYAWANG_SAMPLE_BASE_URL", "").rstrip("/")
        if not base:
            raise ArtifactError("Contoh belum dipasang. Gunakan unggahan berizin atau hubungi administrator.")
        relative = "/".join(quote(part, safe="") for part in PurePosixPath(row["relative_path"]).parts)
        data = download(base + "/" + relative, os.environ.get("NYAWANG_SAMPLE_BEARER", ""), MAX_INPUT_BYTES)
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ArtifactError("SHA-256 citra contoh tidak cocok; analisis dibatalkan.")
    return row, data
