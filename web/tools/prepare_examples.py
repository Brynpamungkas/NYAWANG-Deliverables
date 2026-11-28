"""Index installed original OEM examples, without downloading or creating imagery."""
import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
specifications = [
    ("vegas", "vegas_25", "Las Vegas"),
    ("aachen", "aachen_1", "Aachen · lahan pertanian"),
    ("shanghai", "shanghai_5", "Shanghai"),
    ("aachen", "aachen_10", "Aachen · vegetasi"),
]
records = []
for region, image_id, title in specifications:
    relative = f"OpenEarthMap_wo_xBD/{region}/images/{image_id}.tif"
    path = ROOT / "assets/private_samples" / relative
    if not path.is_file():
        raise FileNotFoundError(f"Original sample not installed: {relative}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with Image.open(path) as image:
        assert image.mode == "RGB"
        width, height = image.size
    records.append({
        "id": f"{region}/{image_id}", "title": title, "relative_path": relative,
        "sha256": digest, "width": width, "height": height, "region": region,
        "image_id": image_id, "source_dataset": "brynpamungkas/openearthmap",
        "source_name": "OpenEarthMap",
        "license_status": "Periksa lisensi sumber regional sebelum redistribusi; contoh hanya untuk penggunaan lokal.",
    })
(ROOT / "assets/example_catalog.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
print(f"Indexed {len(records)} original images; initial preview: {records[0]['title']}")
