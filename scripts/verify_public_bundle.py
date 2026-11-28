"""Standard-library checks against accidental inclusion of private deliverables."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
for name in ("README.md", "deliverables.json", "web/app.py", "web/model.py",
             "web/assets/fonts/OFL-Inter.txt", "results/tables/evaluation_summary.csv",
             "notebooks/NYAWANG_BAA_Final_Research_Kaggle.ipynb",
             "app.py", "vercel.json", "package-lock.json", "requirements-vercel.lock"):
    assert (ROOT / name).is_file(), f"Missing: {name}"
if (ROOT / ".git").exists():
    files = [ROOT / path for path in subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, text=True).splitlines()]
else:
    files = [path for path in ROOT.rglob("*") if path.is_file()]
for path in files:
    relative = path.relative_to(ROOT)
    assert not any(part in {".venv", "private_samples", "renders", "__pycache__"} for part in relative.parts), relative
    assert path.suffix.lower() not in {
        ".pt", ".pth", ".safetensors", ".tif", ".tiff", ".jpg", ".jpeg",
        ".png", ".mp4", ".wav", ".pdf", ".zip",
    }, relative
    assert path.name != "secrets.toml" and not path.name.startswith(".env"), relative
    if path.suffix in {".py", ".md", ".json", ".ipynb", ".html", ".csv", ".toml"}:
        text = path.read_text()
        assert not re.search(r"gh[pousr]_[A-Za-z0-9_]{20,}", text), f"Token-like content: {relative}"
        assert ("-----BEGIN " + "PRIVATE KEY-----") not in text, relative
        assert not re.search(r"""data:image/[^;"'\s]+;base64,[A-Za-z0-9+/]{80,}""", text), f"Embedded image: {relative}"
notebook = json.loads((ROOT / "notebooks/NYAWANG_BAA_Final_Research_Kaggle.ipynb").read_text())
assert all(not cell.get("outputs") and not cell.get("attachments") for cell in notebook["cells"])
assert all("attachment:" not in "".join(cell.get("source", [])) for cell in notebook["cells"])
manifest = json.loads((ROOT / "deliverables.json").read_text())
assert all(not item["public_repository"] for item in manifest["separate_deliverables"])
print(f"PASS: {len(files)} public files; no forbidden artifacts, notebook outputs or recognized credential patterns.")
