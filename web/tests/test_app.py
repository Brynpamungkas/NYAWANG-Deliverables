from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest


def test_initial_streamlit_page_without_inference(available_oem_examples):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    assert not app.exception
    assert app.button[0].label == "Analisis Prioritas Survei"
    from model import checkpoint_path
    assert app.button[0].disabled == (not checkpoint_path().is_file())
    assert app.radio[0].value == "Contoh OpenEarthMap"
    assert len(app.multiselect[0].value) == 3
    assert len(app.get("file_uploader")) == 0
    assert app.slider[0].value == 30
    assert "analysis" not in app.session_state


def test_missing_model_is_explained_not_replaced(monkeypatch, tmp_path):
    monkeypatch.setenv("NYAWANG_CHECKPOINT", str(tmp_path / "absent.pt"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    assert not app.exception
    assert any("Tidak ada prediksi" in error.value for error in app.error)
    assert app.button[0].disabled


def test_source_switch_and_empty_examples(available_oem_examples):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    app.multiselect[0].set_value([]).run()
    assert app.button[0].disabled and "analysis" not in app.session_state
    app.radio[0].set_value("Unggah citra").run()
    assert len(app.get("file_uploader")) == 1
    assert app.button[0].disabled and not app.exception


def test_examples_unavailable_has_upload_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path / "missing_samples"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    assert not app.exception
    assert app.button[0].disabled
    assert any("Contoh belum terpasang" in element.value for element in app.info)
    app.radio[0].set_value("Unggah citra").run()
    assert len(app.get("file_uploader")) == 1 and not app.exception


@pytest.mark.integration
def test_default_examples_run_real_inference_without_upload(runner, available_oem_examples):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    app.button[0].click().run(timeout=90)
    assert not app.exception
    assert app.session_state["workspace"] == "02 · Telaah"
    analysis = app.session_state["analysis"]
    assert len(analysis["results"]) == 3
    assert all(key.startswith("oem:") for key in analysis["results"])
    key = next(iter(analysis["results"]))
    result = analysis["results"][key]
    assert result.mask.shape == (650, 650)
    assert abs(result.fractions.sum() - 1) < 1e-12
    mode = next(element for element in app.selectbox if element.label == "Tujuan skrining")
    mode.set_value("Kendali mutu prediksi").run(timeout=40)
    assert not app.exception
    assert app.session_state["analysis"]["results"][key] is result
    status = next(element for element in app.selectbox if element.label == "Status telaah")
    status.set_value("Sudah ditelaah").run(timeout=40)
    app.text_area[0].set_value("Periksa jalan pada citra terbaru.").run(timeout=40)
    assert app.session_state["_field_reviews"][key]["note"] == "Periksa jalan pada citra terbaru."
    assert app.session_state["_field_reviews"][key]["status"] == "Sudah ditelaah"
    location = next(element for element in app.selectbox if element.label == "Lihat hasil lokasi")
    location.set_value(list(analysis["results"])[-1]).run(timeout=40)
    assert app.text_area[0].value == ""
    location = next(element for element in app.selectbox if element.label == "Lihat hasil lokasi")
    location.set_value(key).run(timeout=40)
    assert app.text_area[0].value == "Periksa jalan pada citra terbaru."
    assert app.session_state["analysis"]["results"][key] is result
    app.radio[0].set_value("Unggah citra").run(timeout=40)
    assert "analysis" not in app.session_state and "_field_reviews" not in app.session_state


def test_usage_guide_explains_purpose_instead_of_absolute_need(monkeypatch, tmp_path):
    monkeypatch.setenv("NYAWANG_SAMPLE_DIR", str(tmp_path / "no_examples"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=40)
    assert not app.exception
    assert any(element.label == "Cara pakai dan arti prioritas" for element in app.expander)
    text = "\n".join(element.value for element in app.markdown)
    assert "10 lokasi × 30% = 3 kunjungan" in text
    assert "Banyak bangunan tidak otomatis" in text
    assert "Kendali mutu prediksi" in text and "data pendukung" in text


def test_active_font_is_local_inter_woff2():
    from ui import stylesheet
    styles = stylesheet()
    assert "font-family:Inter" in styles
    assert "data:font/woff2;base64," in styles
    assert "fonts.googleapis.com" not in styles and "font-family:Manrope" not in styles
