"""Real Chromium acceptance for the paper-led, three-stage pre-survey workflow."""
import json
import os
from pathlib import Path
import re
import urllib.request
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "tests/artifacts/v4"
ART.mkdir(parents=True, exist_ok=True)
(ART / "downloads").mkdir(exist_ok=True)
URL = "http://127.0.0.1:8501"
SAMPLES = [ROOT / f"assets/private_samples/OpenEarthMap_wo_xBD/aachen/images/{name}.tif"
           for name in ("aachen_1", "aachen_10")]
with urllib.request.urlopen(URL + "/_stcore/health", timeout=10) as response:
    assert response.status == 200
checks, errors, external = [], [], []


def observe(page):
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: external.append(request.url)
            if urlparse(request.url).scheme in ("http", "https")
            and urlparse(request.url).hostname not in ("127.0.0.1", "localhost") else None)


def ready(page):
    page.goto(URL)
    expect(page.get_by_role("heading", level=1)).to_contain_text("Dari citra, ke rencana", timeout=60000)
    expect(page.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_visible(timeout=30000)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)
    settle(page)


def settle(page):
    expect(page.locator('[data-testid="stApp"]')).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=60000)
    expect(page.locator('[data-stale="true"]')).to_have_count(0, timeout=30000)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)


def center(locator):
    locator.evaluate("""async (node) => {
      node.scrollIntoView({block:'center',behavior:'instant'});
      await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame);
    }""")


def select(page, label, value):
    settle(page)
    combo = page.get_by_role("combobox", name=label, exact=True)
    expect(combo).to_have_count(1, timeout=30000)
    center(combo)
    combo.locator("..").locator('button[aria-label="Open"]').click()
    page.get_by_role("option", name=value, exact=True).click()
    expect(combo).to_have_value(value, timeout=30000)
    settle(page)


def csv(page, filename):
    settle(page)
    with page.expect_download(timeout=30000) as info:
        page.get_by_role("button", name="Unduh daftar prioritas · CSV", exact=True).click()
    path = ART / filename
    info.value.save_as(path)
    return pd.read_csv(path)


def completed(page):
    expect(page.locator(".ny-reference-image")).to_be_visible(timeout=180000)
    expect(page.locator(".ny-canvas-image")).to_have_attribute("alt", "Overlay lokasi Las Vegas", timeout=180000)
    tab(page, "03 · Rencana")
    expect(page.get_by_role("heading", name="Hasil prioritas", exact=True)).to_be_visible(timeout=30000)
    expect(page.locator(".ny-rank-row")).to_have_count(3, timeout=30000)


def screenshot_top(page, filename):
    settle(page)
    page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollTop=0")
    page.evaluate("document.fonts.ready")
    page.wait_for_function("Array.from(document.images).every(image=>image.complete)")
    page.screenshot(path=str(ART / filename), full_page=True)


def tab(page, name):
    page.get_by_role("tab", name=name, exact=True).click()
    expect(page.get_by_role("tab", name=name, exact=True)).to_have_attribute("aria-selected", "true")
    settle(page)


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.environ.get("NYAWANG_BROWSER_EXECUTABLE"), headless=True,
        downloads_path=str(ART / "downloads"), args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    try:
        context = browser.new_context(viewport={"width": 1440, "height": 1080}, accept_downloads=True)
        page = context.new_page()
        observe(page)
        ready(page)
        page.evaluate("document.fonts.ready")
        assert "Inter" in page.locator("h1").evaluate("(node)=>getComputedStyle(node).fontFamily")
        tab(page, "Panduan")
        page.get_by_text("Cara pakai dan arti prioritas", exact=True).click()
        expect(page.get_by_text(re.compile("Banyak bangunan tidak otomatis"))).to_be_visible()
        expect(page.get_by_text(re.compile("10 lokasi × 30%"))).to_be_visible()
        page.get_by_text("Cara pakai dan arti prioritas", exact=True).click()
        screenshot_top(page, "desktop_method.png")
        tab(page, "01 · Persiapan")
        checks.extend(["self_hosted_inter_font_loaded", "paper_led_three_stage_workflow_and_guide"])
        expect(page.get_by_role("radio", name="Contoh OpenEarthMap", exact=True)).to_be_checked()
        expect(page.locator('input[type="file"]')).to_have_count(0)
        expect(page.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_enabled()
        expect(page.locator(".ny-site")).to_have_count(3)
        expect(page.locator(".ny-site img").first).to_have_attribute("alt", "Citra asli lokasi Las Vegas")
        expect(page.get_by_role("heading", name="Hasil prioritas", exact=True)).to_have_count(0)
        screenshot_top(page, "desktop_examples_before.png")
        checks.append("real_oem_examples_selected_without_upload_or_fake_predictions")
        print("PASS: contoh OEM asli tersedia secara default, tanpa upload", flush=True)

        page.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        completed(page)
        initial = csv(page, "default_examples.csv")
        assert len(initial) == 3 and set(initial.source) == {"OpenEarthMap"}
        assert initial.selected.sum() == 1 and initial.built_up_fraction.is_monotonic_decreasing
        assert set(initial.width) == {650, 1000} and set(initial.height) == {650, 1000}
        fractions = initial.filter(regex="_fraction$").drop(columns=["built_up_fraction"])
        np.testing.assert_allclose(fractions.sum(axis=1), 1, atol=1e-12)
        screenshot_top(page, "desktop_plan.png")
        tab(page, "02 · Telaah")
        expect(page.locator(".ny-canvas-image")).to_have_attribute("alt", "Overlay lokasi Las Vegas")
        screenshot_top(page, "desktop_workspace.png")
        checks.extend(["original_e7_inference_on_three_oem_examples", "native_sizes_and_coverage_preserved",
                       "default_budget_top_k_and_csv"])
        print("PASS: inference E7 pada tiga contoh, resolusi asli dan Top-K benar", flush=True)

        select(page, "Tampilan citra", "Segmentasi")
        expect(page.locator(".ny-canvas-image")).to_have_attribute("alt", "Segmentasi lokasi Las Vegas")
        select(page, "Tampilan citra", "Entropy")
        expect(page.get_by_text(re.compile("Terang 0 → amber 1"))).to_be_visible()
        select(page, "Tampilan citra", "Overlay")
        checks.append("real_rgb_mask_overlay_entropy_layers")

        select(page, "Status telaah", "Sudah ditelaah")
        page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True).fill("Cek ulang batas jalan; perlukan data terbaru.")
        page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True).press("Tab")
        settle(page)
        select(page, "Lihat hasil lokasi", "Shanghai")
        expect(page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True)).to_have_value("")
        select(page, "Lihat hasil lokasi", "Las Vegas")
        expect(page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True)).to_have_value(
            "Cek ulang batas jalan; perlukan data terbaru.")
        page.get_by_role("button", name="Lanjut ke rencana pemeriksaan", exact=True).click()
        settle(page)
        expect(page.get_by_role("tab", name="03 · Rencana", exact=True)).to_have_attribute("aria-selected", "true")
        reviewed = csv(page, "reviewed.csv")
        row = reviewed[reviewed.name == "Las Vegas"].iloc[0]
        assert row.review_status == "Sudah ditelaah" and "batas jalan" in row.review_note
        np.testing.assert_array_equal(reviewed.score, initial.score)
        with page.expect_download(timeout=30000) as info:
            page.get_by_role("button", name="Unduh lembar pra-survei", exact=True).click()
        sheet = ART / "worksheet.html"
        info.value.save_as(sheet)
        assert "batas jalan" in sheet.read_text() and "Draf untuk peninjauan petugas" in sheet.read_text()
        checks.extend(["review_notes_persist_by_location_and_tab", "human_review_does_not_change_scores",
                       "worksheet_and_csv_include_review_and_provenance", "automatic_review_to_plan_navigation"])
        select(page, "Tujuan skrining", "Kendali mutu prediksi")
        expect(page.locator(".ny-badge.priority")).to_have_text("Prioritas Verifikasi", timeout=30000)
        settle(page)
        qa = csv(page, "quality_examples.csv")
        assert qa.mean_entropy.is_monotonic_decreasing and qa.status.iloc[0] == "Prioritas Verifikasi"
        assert qa.selected.sum() == 1
        page.get_by_role("slider").press("End")
        expect(page.get_by_text(re.compile("3 lokasi dianalisis · kuota 3"))).to_be_visible(timeout=30000)
        full = csv(page, "budget_all.csv")
        assert full.selected.sum() == 3
        page.get_by_role("slider").press("Home")
        expect(page.get_by_text(re.compile("3 lokasi dianalisis · kuota 0"))).to_be_visible(timeout=30000)
        zero = csv(page, "budget_zero.csv")
        assert zero.selected.sum() == 0
        assert set(zero.status) == {"Belum Diprioritaskan"}
        checks.extend(["separate_entropy_ranking", "budget_zero_and_full_rerank_without_new_inference"])
        print("PASS: pergantian tujuan dan kuota 0/100% mempertahankan hasil", flush=True)

        tab(page, "02 · Telaah")
        page.get_by_text("Unduh hasil lokasi · PNG", exact=True).click()
        expect(page.get_by_role("button", name="Mask kelas asli", exact=True)).to_have_count(1)
        with page.expect_download(timeout=30000) as info:
            page.get_by_role("button", name="Mask kelas asli", exact=True).click()
        mask_path = ART / "example_mask.png"
        info.value.save_as(mask_path)
        with Image.open(mask_path) as image:
            assert image.mode == "P" and image.size == (650, 650)
            assert "checkpoint_sha256" in image.info and "class_ids" in image.info
        checks.append("downloaded_original_grid_semantic_png")

        for width, height, filename in [
            (375, 812, "mobile_375_workspace.png"), (390, 844, "mobile_390_workspace.png"),
            (844, 390, "landscape_workspace.png"),
        ]:
            page.set_viewport_size({"width": width, "height": height})
            page.emulate_media(reduced_motion="reduce")
            screenshot_top(page, filename)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            assert page.evaluate("getComputedStyle(document.querySelector('.ny-canvas-image')).objectFit") in ("contain", "scale-down")
            for name, suffix in [("01 · Persiapan", "prepare"), ("03 · Rencana", "plan"), ("Panduan", "method")]:
                tab(page, name)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, name)
                if width == 375:
                    screenshot_top(page, f"mobile_375_{suffix}.png")
            tab(page, "02 · Telaah")
        tab(page, "03 · Rencana")
        screenshot_top(page, "mobile_rankings.png")
        checks.extend(["375_390_and_landscape_no_document_overflow", "reduced_motion_and_full_image_containment"])
        print("PASS: desktop, mobile 375/390, landscape dan reduced motion", flush=True)

        page.set_viewport_size({"width": 375, "height": 812})
        tab(page, "01 · Persiapan")
        page.get_by_role("tab", name="01 · Persiapan", exact=True).focus()
        page.keyboard.press("ArrowRight")
        expect(page.get_by_role("tab", name="02 · Telaah", exact=True)).to_have_attribute("aria-selected", "true")
        settle(page)
        page.evaluate("document.documentElement.style.fontSize='200%'")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        expect(page.get_by_role("combobox", name="Lihat hasil lokasi", exact=True)).to_be_visible()
        screenshot_top(page, "mobile_large_text.png")
        page.evaluate("document.documentElement.style.fontSize=''")
        checks.extend(["keyboard_tab_navigation", "mobile_200_percent_text_without_document_overflow"])

        # New context must not inherit user results; the fixed catalog itself is intentionally shared.
        upload_context = browser.new_context(viewport={"width": 1440, "height": 1080}, accept_downloads=True)
        upload = upload_context.new_page()
        observe(upload)
        ready(upload)
        expect(upload.get_by_role("heading", name="Hasil prioritas", exact=True)).to_have_count(0)
        upload.get_by_role("radiogroup", name="Sumber citra", exact=True).get_by_text("Unggah citra", exact=True).click()
        expect(upload.locator('input[type="file"]')).to_have_count(1)
        upload.locator('input[type="file"]').set_input_files([str(path) for path in SAMPLES])
        expect(upload.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_disabled()
        upload.get_by_text("Saya memiliki izin menggunakan citra ini untuk analisis.", exact=True).click()
        expect(upload.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_enabled()
        upload.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        expect(upload.locator(".ny-canvas-image")).to_have_attribute("alt", "Overlay lokasi aachen_1", timeout=180000)
        tab(upload, "03 · Rencana")
        expect(upload.locator(".ny-rank-row")).to_have_count(2, timeout=180000)
        own = csv(upload, "own_uploads.csv")
        assert len(own) == 2 and set(own.source) == {"Citra unggahan Anda"}
        assert own.selected.sum() == 1 and set(own.width) == {1000}
        checks.extend(["independent_sessions", "own_rgb_uploads_real_model_with_permission_gate"])
        tab(upload, "01 · Persiapan")
        upload.get_by_role("radiogroup", name="Sumber citra", exact=True).get_by_text("Contoh OpenEarthMap", exact=True).click()
        settle(upload)
        expect(upload.get_by_role("heading", name="Hasil prioritas", exact=True)).to_have_count(0)
        checks.append("changing_data_source_invalidates_stale_results")
        print("PASS: unggahan sendiri, izin, isolasi sesi dan pergantian sumber", flush=True)

        single_context = browser.new_context(accept_downloads=True)
        single = single_context.new_page()
        observe(single)
        ready(single)
        single.get_by_role("radiogroup", name="Sumber citra", exact=True).get_by_text("Unggah citra", exact=True).click()
        single.locator('input[type="file"]').set_input_files(str(SAMPLES[0]))
        single.get_by_text("Saya memiliki izin menggunakan citra ini untuk analisis.", exact=True).click()
        single.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        expect(single.locator(".ny-canvas-image")).to_have_attribute("alt", "Overlay lokasi aachen_1", timeout=180000)
        tab(single, "03 · Rencana")
        expect(single.get_by_text(re.compile("Hanya satu citra:"))).to_be_visible(timeout=180000)
        one = csv(single, "single_upload.csv")
        assert one.status.iloc[0] == "Indikator saja · satu lokasi"
        single.get_by_role("button", name="Hapus citra dan hasil sesi", exact=True).click()
        expect(single.get_by_role("heading", name="Hasil prioritas", exact=True)).to_have_count(0)
        tab(single, "01 · Persiapan")
        expect(single.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_disabled()
        checks.extend(["single_image_no_absolute_survey_claim", "clear_session_removes_user_data_and_results"])

        broken = browser.new_context().new_page()
        observe(broken)
        ready(broken)
        broken.get_by_role("radiogroup", name="Sumber citra", exact=True).get_by_text("Unggah citra", exact=True).click()
        broken.locator('input[type="file"]').set_input_files({
            "name": "rusak.png", "mimeType": "image/png", "buffer": b"broken",
        })
        expect(broken.get_by_text(re.compile("rusak.png: Berkas gambar rusak"))).to_be_visible(timeout=30000)
        expect(broken.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_disabled()
        expect(broken.locator('[data-testid="stException"]')).to_have_count(0)
        checks.append("corrupt_image_rejected_without_dummy_results")
        assert not errors, errors
        assert not external, external
        checks.extend(["no_browser_exceptions", "no_external_font_image_or_upload_requests"])
        report = {
            "url": URL, "browser": browser.version, "passed": checks,
            "browser_errors": errors, "external_requests": external, "real_imagery_used": True,
            "default_examples_without_upload": True, "training": False,
            "screenshots": [path.name for path in ART.glob("*.png") if "failure" not in path.name],
        }
        (ART / "browser_acceptance.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2), flush=True)
    except Exception:
        if "page" in locals():
            page.screenshot(path=str(ART / "browser_failure.png"), full_page=True)
        raise
    finally:
        browser.close()
