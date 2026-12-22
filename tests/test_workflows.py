"""Regression coverage for upload, cleaning and analysis across Streamlit reruns."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def app():
    entry = Path(__file__).resolve().parents[1] / "app.py"
    return AppTest.from_file(str(entry), default_timeout=90).run()


def upload(app, content):
    app.file_uploader[0].set_value(("sample.csv", content, "text/csv")).run()
    assert not app.exception


def click(app, label):
    if label == "Remove Duplicates":
        app.radio(key="clean_step").set_value("Duplicates").run()
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_clean_navigate_and_reset(app):
    upload(app, b"x,y\n1,2\n1,2\n3,4\n")
    click(app, "Remove Duplicates")
    assert len(app.session_state.dataset.data) == 2
    assert len(app.session_state.dataset.cleaning_history) == 1
    assert app.get("download_button")
    app.selectbox(key="navigation").select("📈 Analysis").run()
    assert not app.exception
    app.selectbox(key="navigation").select("🔧 Preprocessing").run()
    assert not app.exception
    assert len(app.session_state.dataset.data) == 2
    click(app, "🔄 Reset to Original Data")
    assert len(app.session_state.dataset.data) == 3
    assert not app.session_state.dataset.cleaning_history
    assert not app.session_state.data_cleaned
    assert not app.get("download_button")
    click(app, "Clear data")
    assert app.session_state.dataset is None
    assert app.session_state.original_dataset is None


def test_replacement_and_removal(app):
    upload(app, b"x,y\n1,2\n1,2\n3,4\n")
    click(app, "Remove Duplicates")
    upload(app, b"x,y\n")
    assert app.error and app.warning
    assert len(app.session_state.dataset.data) == 2
    app.session_state["cached_test"] = 123
    app.session_state["analysis_results"] = {"old": 1}
    upload(app, b"x,y\n7,8\n7,8\n")
    assert not app.error
    assert not app.session_state.data_cleaned
    assert not app.session_state.analysis_results
    assert "cached_test" not in app.session_state
    click(app, "Remove Duplicates")
    assert len(app.session_state.dataset.data) == 1
    click(app, "🔄 Reset to Original Data")
    assert app.session_state.dataset.data.x.tolist() == [7, 7]
    app.file_uploader[0].clear().run()
    assert not app.exception
    assert not app.session_state.data_loaded
    assert app.session_state.dataset is None
    assert app.session_state.original_dataset is None


def test_imputation_preserves_original(app):
    upload(app, b"x,y\n1,a\n,b\n3,c\n")
    app.selectbox(key="missing_strategy").select("mean").run()
    click(app, "Apply Missing Value Handling")
    assert app.session_state.dataset.data.x.tolist() == [1, 2, 3]
    assert app.session_state.original_dataset.data.x.isna().sum() == 1


def test_all_null_and_empty_transformations(app):
    upload(app, b"x,y\n,1\n,2\n")
    app.radio(key="clean_step").set_value("Outliers").run()
    assert any("no non-missing" in msg.value for msg in app.info)
    app.radio(key="clean_step").set_value("Missing values").run()
    click(app, "Apply Missing Value Handling")
    assert app.warning
    assert len(app.session_state.dataset.data) == 2
    app.selectbox(key="missing_strategy").select("mean").run()
    click(app, "Apply Missing Value Handling")
    assert not app.session_state.dataset.cleaning_history
    upload(app, b"x,y\n1,a\n1,a\n")
    app.radio(key="clean_step").set_value("Duplicates").run()
    app.selectbox(key="duplicate_keep_strategy").select(False).run()
    click(app, "Remove Duplicates")
    assert app.warning
    assert len(app.session_state.dataset.data) == 2


@pytest.mark.parametrize("rows, expected", [
    (b"1,2\n2,4\n3,6\n4,\n", "1.0000"),
    (b"1,2\n1,3\n", None),
    (b",2\n,3\n", None),
])
def test_scatter(app, rows, expected):
    upload(app, b"x,y\n" + rows)
    app.selectbox(key="navigation").select("📈 Analysis").run()
    app.radio(key="analysis_view").set_value("Scatter plot").run()
    app.selectbox(key="scatter_y").select("y").run()
    assert not app.exception
    correlations = [m.value for m in app.metric if m.label == "Correlation Coefficient"]
    assert correlations == ([expected] if expected else [])
