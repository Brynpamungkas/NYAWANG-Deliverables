"""Prepare genuine E7 imagery and real web screenshots for the local demo video."""
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2] / "web"
sys.path.insert(0, str(ROOT))
from examples import example_catalog, load_examples
from model import CLASS_LABELS, COLORS, EXPECTED_SHA256, checkpoint_path, load_runner
from screening import color_mask, heatmap, overlay_image

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
ASSETS.mkdir(exist_ok=True)


def settle(page):
    expect(page.locator('[data-testid="stApp"]')).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=180000)
    expect(page.locator('[data-stale="true"]')).to_have_count(0, timeout=30000)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)


def main():
    catalog = example_catalog()
    items, errors = load_examples([row["id"] for row in catalog[:3]])
    assert len(items) == 3 and not errors, errors
    runner = load_runner(checkpoint_path())
    evidence = []
    for index, item in enumerate(items):
        rgb = item["rgb"]
        Image.fromarray(rgb).save(ASSETS / f"rgb_{index}.jpg", quality=97)
        result = runner.predict(rgb)
        if index == 0:
            Image.fromarray(color_mask(result.mask)).save(ASSETS / "segmentation.png")
            Image.fromarray(overlay_image(rgb, result.mask)).save(ASSETS / "overlay.png")
            Image.fromarray(heatmap(result.entropy, "entropy")).save(ASSETS / "entropy.png")
        evidence.append({
            "sample": item["sample_id"], "source": item["source"], "image_sha256": item["digest"],
            "shape": list(rgb.shape), "built_up_fraction": result.built_up_fraction,
            "mean_entropy": float(result.entropy.mean(dtype=np.float64)),
            "fractions": [float(value) for value in result.fractions],
        })
    (ASSETS / "provenance.json").write_text(json.dumps({
        "model_sha256": EXPECTED_SHA256, "training": False, "real_inference": True,
        "samples": evidence, "class_labels": CLASS_LABELS, "colors": COLORS.tolist(),
    }, indent=2))
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("NYAWANG_BROWSER_EXECUTABLE"), headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1600}, device_scale_factor=1)
            requests = []
            page.on("request", lambda req: requests.append(req.url)
                    if req.url.startswith("http") and not req.url.startswith("http://127.0.0.1:8501") else None)
            page.goto("http://127.0.0.1:8501")
            expect(page.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_enabled(timeout=60000)
            settle(page)
            page.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
            expect(page.locator(".ny-reference-image")).to_be_visible(timeout=180000)
            settle(page)
            page.evaluate("document.fonts.ready")
            page.wait_for_function("Array.from(document.images).every(i=>i.complete)")
            page.screenshot(path=str(ASSETS / "review_full.png"))
            with Image.open(ASSETS / "review_full.png") as image:
                image.crop((40, 330, 1400, 1280)).save(ASSETS / "web_review.png")
            page.get_by_role("button", name="Lanjut ke rencana pemeriksaan", exact=True).click()
            expect(page.get_by_role("tab", name="03 · Rencana", exact=True)).to_have_attribute(
                "aria-selected", "true", timeout=30000)
            settle(page)
            page.wait_for_function("""() => {
                const title = [...document.querySelectorAll('h2')].find(e=>e.textContent==='Hasil prioritas');
                if (!title) return false;
                for(let e=title; e; e=e.parentElement)
                    if(Number(getComputedStyle(e).opacity)<.99) return false;
                return document.getAnimations().every(a=>a.playState!=='running');
            }""")
            page.screenshot(path=str(ASSETS / "plan_full.png"))
            with Image.open(ASSETS / "plan_full.png") as image:
                image.crop((40, 330, 1400, 1110)).save(ASSETS / "web_plan.png")
            assert not requests, requests
        finally:
            browser.close()
    print("Prepared genuine OEM/E7 assets and current web screenshots.", flush=True)


if __name__ == "__main__":
    main()
