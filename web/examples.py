"""Verified, local OpenEarthMap inputs. Never downloads images at app runtime."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

from model import BASE_DIR, ImageValidationError, decode_image

SAMPLE_MODE = "Contoh OpenEarthMap"
UPLOAD_MODE = "Unggah citra"


def example_root() -> Path:
    return Path(os.environ.get("NYAWANG_SAMPLE_DIR", BASE_DIR / "assets/private_samples")).expanduser().resolve()


def sample_path(record: dict) -> Path:
    relative = PurePosixPath(record["relative_path"])
    if relative.is_absolute() or ".." in relative.parts or "\\" in record["relative_path"]:
        raise ImageValidationError("Path contoh tidak aman.")
    root = example_root()
    result = root.joinpath(*relative.parts).resolve()
    if not result.is_relative_to(root):
        raise ImageValidationError("Path contoh keluar dari folder data.")
    return result


def example_catalog() -> list[dict]:
    path = BASE_DIR / "assets/example_catalog.json"
    if not path.is_file():
        return []
    records = json.loads(path.read_text())
    if len({row["id"] for row in records}) != len(records):
        raise ImageValidationError("ID katalog contoh tidak unik.")
    return [{**row, "available": sample_path(row).is_file()} for row in records]


def load_examples(selected_ids: list[str]) -> tuple[list[dict], list[str]]:
    """Return actual RGB inputs and explicit per-file failures, never substitutes."""
    catalog = {row["id"]: row for row in example_catalog()}
    items, errors = [], []
    for sample_id in dict.fromkeys(selected_ids):
        record = catalog.get(sample_id)
        if record is None:
            errors.append(f"Contoh {sample_id} tidak ada dalam katalog.")
            continue
        path = sample_path(record)
        if not path.is_file():
            errors.append(f"{record['title']}: citra contoh belum terpasang di server.")
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != record["sha256"]:
            errors.append(f"{record['title']}: SHA-256 citra contoh tidak cocok; tidak digunakan.")
            continue
        try:
            rgb = decode_image(data)
            if rgb.shape[:2] != (record["height"], record["width"]):
                raise ImageValidationError("Dimensi citra contoh tidak cocok dengan katalog.")
        except ImageValidationError as error:
            errors.append(f"{record['title']}: {error}")
            continue
        items.append({
            "id": f"oem:{sample_id}:{digest}", "filename": path.name, "digest": digest,
            "rgb": rgb, "default_name": record["title"], "sample_id": sample_id,
            "source": "OpenEarthMap", "region": record["region"],
        })
    return items, errors
