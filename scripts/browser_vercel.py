"""Actual-browser acceptance for the Vercel target against real local E7 inference."""
import io
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "test-artifacts/vercel"
ART.mkdir(parents=True, exist_ok=True)
(ART / "downloads").mkdir(exist_ok=True)
URL = os.environ.get("NYAWANG_TEST_URL", "http://127.0.0.1:8000")
SAMPLE_ROOT = os.environ.get("NYAWANG_TEST_SAMPLE_DIR")
if not SAMPLE_ROOT:
    raise RuntimeError("Set NYAWANG_TEST_SAMPLE_DIR to owner-authorized local OEM imagery.")
SAMPLES = [Path(SAMPLE_ROOT) / f"OpenEarthMap_wo_xBD/aachen/images/aachen_{i}.tif" for i in (1, 10)]
assert all(path.is_file() for path in SAMPLES)
checks, errors, external, predictions = [], [], [], []


def ready(page):
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: external.append(req.url)
            if urlsplit(req.url).scheme in ("http", "https") and urlsplit(req.url).netloc != urlsplit(URL).netloc else None)
    page.on("request", lambda req: predictions.append(req.url) if "/api/predict" in req.url else None)
    page.goto(URL)
    expect(page.get_by_role("heading", level=1)).to_contain_text("Dari citra, ke rencana")
    expect(page.locator(".connection")).to_contain_text("E7 dikonfigurasi", timeout=60000)
    expect(page.locator(".error")).to_have_count(0)


def shot(page, name):
    page.evaluate("document.fonts.ready")
    page.wait_for_function("Array.from(document.images).every(i=>i.complete)")
    page.screenshot(path=str(ART / name), full_page=True)


def plan(page):
    page.get_by_role("button", name="03 · Rencana", exact=True).click()
    expect(page.get_by_role("heading", name="Hasil prioritas", exact=True)).to_be_visible()


def csv(page, name):
    with page.expect_download(timeout=30000) as info:
        page.get_by_role("button", name="Unduh daftar prioritas · CSV", exact=True).click()
    path = ART / name
    info.value.save_as(path)
    return pd.read_csv(path)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("NYAWANG_BROWSER_EXECUTABLE"),
                                downloads_path=str(ART / "downloads"),
                                headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
    try:
        context = browser.new_context(viewport={"width": 1440, "height": 1080}, accept_downloads=True)
        page = context.new_page()
        ready(page)
        expect(page.locator(".gallery .site")).to_have_count(3)
        expect(page.locator(".result-image")).to_have_count(0)
        shot(page, "desktop_prepare.png")
        checks.append("real_examples_and_no_initial_fake_predictions")
        page.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        expect(page.locator(".result-image")).to_have_attribute("alt", "Overlay Las Vegas", timeout=180000)
        assert len(predictions) == 3
        shot(page, "desktop_review.png")
        page.get_by_role("combobox", name="Tampilan citra", exact=True).select_option("entropy")
        expect(page.locator(".result-image")).to_have_attribute("alt", "Entropy Las Vegas")
        page.get_by_role("combobox", name="Tampilan citra", exact=True).select_option("mask")
        page.get_by_role("combobox", name="Tampilan citra", exact=True).select_option("overlay")
        checks.extend(["three_real_e7_inferences", "real_entropy_mask_and_overlay_layers"])

        page.get_by_role("combobox", name="Status telaah", exact=True).select_option("Sudah ditelaah")
        page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True).fill("<script>catatan, bukan kode</script>")
        page.get_by_role("combobox", name="Lokasi yang ditinjau", exact=True).select_option(label="Shanghai")
        expect(page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True)).to_have_value("")
        page.get_by_role("combobox", name="Lokasi yang ditinjau", exact=True).select_option(label="Las Vegas")
        expect(page.get_by_role("textbox", name="Catatan pemeriksaan", exact=True)).to_have_value("<script>catatan, bukan kode</script>")
        page.get_by_role("button", name="Lanjut ke rencana pemeriksaan", exact=True).click()
        initial = csv(page, "rank_built.csv")
        assert len(initial) == 3 and initial.selected.sum() == 1
        assert initial.built_up_fraction.is_monotonic_decreasing
        assert set(initial.width) == {650, 1000}
        assert initial[initial.name == "Las Vegas"].review_status.iloc[0] == "Sudah ditelaah"
        assert set(initial.checkpoint_sha256) == {"292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b"}
        with page.expect_download() as info:
            page.get_by_role("button", name="Unduh lembar pra-survei", exact=True).click()
        info.value.save_as(ART / "worksheet.html")
        assert "&lt;script&gt;" in (ART / "worksheet.html").read_text()
        assert "<script>" not in (ART / "worksheet.html").read_text()
        shot(page, "desktop_plan.png")
        checks.extend(["native_dimensions_and_verified_checkpoint_in_csv", "staff_notes_survive_location_and_stage_switch",
                       "printable_worksheet_escapes_user_input"])
        before = len(predictions)
        page.get_by_role("combobox", name="Tujuan skrining", exact=True).select_option("quality")
        qa = csv(page, "rank_quality.csv")
        assert qa.mean_entropy.is_monotonic_decreasing
        assert qa.status.iloc[0] == "Prioritas Verifikasi"
        page.get_by_role("slider").press("End")
        assert csv(page, "rank_all.csv").selected.sum() == 3
        page.get_by_role("slider").press("Home")
        assert csv(page, "rank_zero.csv").selected.sum() == 0
        page.get_by_role("combobox", name="Jenis kapasitas", exact=True).select_option("count")
        page.get_by_label("Jumlah lokasi", exact=True).fill("2")
        page.get_by_label("Jumlah lokasi", exact=True).press("Tab")
        assert csv(page, "rank_count.csv").selected.sum() == 2
        assert len(predictions) == before
        checks.append("both_rankings_zero_full_and_exact_count_without_new_inference")
        for width, height in ((375, 812), (390, 844), (844, 390)):
            page.set_viewport_size({"width": width, "height": height})
            page.emulate_media(reduced_motion="reduce")
            for i, name in enumerate(("01 · Persiapan", "02 · Telaah citra", "03 · Rencana", "Panduan")):
                page.get_by_role("button", name=name, exact=True).click()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (width, name)
                if width == 375:
                    shot(page, f"mobile_{i}.png")
        page.set_viewport_size({"width": 375, "height": 812})
        page.evaluate("document.documentElement.style.fontSize='200%'")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        page.evaluate("document.documentElement.style.fontSize=''")
        checks.append("mobile_375_390_landscape_and_large_text_without_document_overflow")

        page.get_by_role("button", name="02 · Telaah citra", exact=True).click()
        page.get_by_text("Unduh hasil lokasi · PNG", exact=True).click()
        with page.expect_download() as info:
            page.get_by_role("link", name="Mask kelas asli", exact=True).click()
        mask = ART / "mask.png"
        info.value.save_as(mask)
        with Image.open(mask) as image:
            assert image.mode == "P" and image.size == (650, 650) and "class_ids" in image.info
        checks.append("semantic_native_mask_download")

        own_context = browser.new_context(viewport={"width": 1440, "height": 1080}, accept_downloads=True)
        own = own_context.new_page()
        ready(own)
        own.get_by_label("Unggah citra", exact=True).check()
        own.locator('input[type="file"]').set_input_files([str(path) for path in SAMPLES])
        expect(own.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_disabled()
        own.get_by_label("Saya memiliki izin menggunakan citra ini untuk analisis.", exact=True).check()
        own.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        expect(own.locator(".result-image")).to_have_count(1, timeout=180000)
        plan(own)
        own_rows = csv(own, "uploads.csv")
        assert len(own_rows) == 2 and set(own_rows.source) == {"Citra unggahan Anda"} and set(own_rows.width) == {1000}
        checks.append("independent_client_sessions_and_real_permission_gated_tiff_uploads")
        own.get_by_role("button", name="Hapus citra dan hasil sesi", exact=True).click()
        expect(own.locator(".result-image")).to_have_count(0)
        expect(own.get_by_role("button", name="Analisis Prioritas Survei", exact=True)).to_be_disabled()
        assert own.evaluate("localStorage.length===0 && sessionStorage.length===0")
        checks.append("clear_removes_inputs_results_notes_without_browser_storage")
        own.get_by_label("Unggah citra", exact=True).check()
        own.locator('input[type="file"]').set_input_files({"name": "rusak.png", "mimeType": "image/png", "buffer": b"broken"})
        own.get_by_label("Saya memiliki izin menggunakan citra ini untuk analisis.", exact=True).check()
        own.get_by_role("button", name="Analisis Prioritas Survei", exact=True).click()
        expect(own.locator(".error")).to_contain_text("rusak", timeout=60000)
        expect(own.locator(".gallery")).to_contain_text("rusak.png")
        expect(own.locator(".result-image")).to_have_count(0)
        checks.append("corrupt_input_rejected_without_dummy_results_or_lost_inputs")
        assert not errors, errors
        assert not external, external
        checks.extend(["no_javascript_exceptions", "no_external_font_or_user_image_requests"])
        report = {"scope": "Local built Vercel target; not a Vercel cloud deployment.",
                  "checks": checks, "browser_errors": errors, "external_requests": external,
                  "real_e7": True, "training": False, "passed": len(checks)}
        (ART / "report.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2))
    except Exception:
        if "page" in locals():
            page.screenshot(path=str(ART / "failure.png"), full_page=True)
        raise
    finally:
        browser.close()
