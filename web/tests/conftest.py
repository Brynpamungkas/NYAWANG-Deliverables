import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def runner():
    from model import checkpoint_path, load_runner
    if not checkpoint_path().is_file():
        pytest.skip("Checkpoint asli belum dipasang; inference nyata terblokir.")
    return load_runner(device="cpu")


@pytest.fixture(scope="session")
def real_samples():
    paths = sorted((ROOT / "assets/private_samples").rglob("*.tif"))
    if not paths:
        pytest.skip("Citra RGB asli berizin lokal belum tersedia.")
    return paths


@pytest.fixture
def available_oem_examples():
    from examples import example_catalog
    catalog = example_catalog()
    if len([row for row in catalog if row["available"]]) < 4:
        pytest.skip("Empat citra contoh OEM asli belum dipasang; uji contoh default terblokir.")
    return catalog
