import pandas as pd

from review import REVIEW_STATES, review_frame, worksheet_html
from screening import BUILT_UP, csv_export, rank_locations


def ranked():
    return rank_locations([
        {"id": "a", "name": "<script>alert(1)</script>", "built_up_fraction": .7,
         "mean_entropy": .2, "mean_confidence": .9, "checkpoint_sha256": "verified"},
        {"id": "b", "name": "Other", "built_up_fraction": .1,
         "mean_entropy": .8, "mean_confidence": .4, "checkpoint_sha256": "verified"},
    ], BUILT_UP, fraction=.3)


def test_review_annotations_do_not_change_ranking_or_quota():
    original = ranked()
    frame = review_frame(original, {"a": {"status": REVIEW_STATES[1], "note": "Check road"}})
    pd.testing.assert_frame_equal(frame[original.columns], original)
    assert frame.review_note.tolist() == ["Check road", ""]
    assert frame.review_status.tolist() == [REVIEW_STATES[1], REVIEW_STATES[0]]


def test_portable_sheet_escapes_all_user_text_and_has_method_caveats():
    frame = review_frame(ranked(), {"a": {"status": REVIEW_STATES[1], "note": '<img src=x onerror="alert(1)">'}})
    sheet = worksheet_html(frame, "<today>").decode()
    assert "<script>" not in sheet and "<img" not in sheet
    assert "&lt;script&gt;" in sheet and "&lt;img" in sheet and "&lt;today&gt;" in sheet
    assert "bukan keputusan kebutuhan survei absolut" in sheet
    assert "verified" in sheet and "belum dikalibrasi" in sheet
    assert "http://" not in sheet and "https://" not in sheet


def test_review_notes_are_formula_safe_in_csv():
    frame = review_frame(ranked(), {"a": {"status": REVIEW_STATES[1], "note": "=HYPERLINK(\"malicious\")"}})
    assert "'=HYPERLINK" in csv_export(frame).decode("utf-8-sig")
