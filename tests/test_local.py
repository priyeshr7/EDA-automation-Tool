from pathlib import Path
from io import BytesIO
import json

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from eda_local.core.exports import excel, metadata
from eda_local.core.models import Dataset
from eda_local.core.profile import correlations, missing_map
from eda_local.core.scan import scan_file


@pytest.mark.parametrize("ext", ["csv", "parquet"])
def test_scan(tmp_path, ext):
    path = tmp_path / ("data." + ext)
    data = pd.DataFrame({"number": range(501), "group": ["A", "B", None] * 167})
    if ext == "csv":
        data.to_csv(path, index=False)
    else:
        data.to_parquet(path, index=False)
    result = scan_file(path, 25, 17)
    assert result.metadata["scan_rows"] == 501
    summary = result.metadata["scan_summary"]
    assert summary.at["group", "Missing"] == 167
    assert summary.at["number", "Maximum"] == 500
    assert len(result.data) == 25
    pd.testing.assert_frame_equal(result.data, scan_file(path, 25, 43).data)


def test_scan_late_text_and_wide(tmp_path):
    path = tmp_path / "mixed.csv"
    path.write_text("x,y\n1,a\n2,b\nunknown,c\n")
    result = scan_file(path, batch_size=2)
    assert result.data.x.tolist() == ["1", "2", "unknown"]
    path.write_text(",".join(f"v{i}" for i in range(501)) + "\n")
    with pytest.raises(ValueError, match="500"):
        scan_file(path)


def test_correlations_and_gaps():
    df = pd.DataFrame({"x": [1, 2, 3, np.nan], "y": [9, 4, 1, 0], "z": [1]*4})
    matrix, pairs = correlations(df, list(df), "spearman")
    assert matrix.at["x", "y"] == pytest.approx(-1)
    assert pairs["Paired rows"].tolist() == [3]
    assert missing_map(df, ["x"], 2).x.tolist() == [0, 50]


def test_literal_excel_and_metadata():
    data = Dataset("example", pd.DataFrame({"name": ["=1+2", "text"]}))
    data.add_cleaning_operation("Handled missing values")
    book = load_workbook(BytesIO(excel(data)))
    assert book["Cleaned Data"]["A2"].data_type == "s"
    assert book["Cleaning History"]["B2"].value == "Handled missing values"
    assert json.loads(metadata(data))["data_quality_metrics"]["completeness"] == 100


def app():
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=90).run()


def check_views(a):
    a.selectbox(key="navigation").select("📈 Analysis").run()
    assert not a.exception
    for name in a.radio(key="analysis_view").options:
        a.radio(key="analysis_view").set_value(name).run()
        assert not a.exception, name
        if name in ["Correlation heatmap", "Missing data"]:
            assert a.get("plotly_chart")


def test_sample_and_views():
    a = app()
    a.button[0].click().run()
    assert a.session_state.dataset.name == "Sample sales"
    check_views(a)
    a.selectbox(key="navigation").select("📋 Requirements").run()
    assert not a.exception


def test_scan_in_app(tmp_path, monkeypatch):
    p = tmp_path / "data.csv"
    p.write_text("x,y,s\n1,1,a\n3,4,b\n,7,b\n")
    monkeypatch.setenv("EDA_LOCAL_SOURCE", str(tmp_path))
    a = app()
    next(b for b in a.button if b.label == "Scan file").click().run()
    assert not a.exception
    assert a.session_state.dataset.metadata["scan_rows"] == 3
    assert not a.radio
    next(b for b in a.button if b.label == "Calculate across all rows").click().run()
    assert not a.exception
    assert a.session_state.cached_full[2].at["x", "y"] == 2
    assert a.get("plotly_chart")
    check_views(a)
    assert a.warning


@pytest.mark.parametrize("ext", ["csv", "parquet"])
def test_full_correlations(tmp_path, ext):
    from eda_local.core.scan import full_correlation

    path = tmp_path / ("data." + ext)
    df = pd.DataFrame({"x": [1., np.nan, 2., 4., 5., 99.], "y": [2., 1., 5., np.nan, 6., 0.],
                       "z": [3.]*6, "w": [np.inf, -2., 1., 3., 5., np.nan]})
    if ext == "csv":
        df.to_csv(path, index=False)
    else:
        df.to_parquet(path, index=False)
    meta = scan_file(path, sample_size=2).metadata
    cols = ["y", "x", "z", "w"]
    result, counts = full_correlation(meta, cols, batch_size=2)
    pd.testing.assert_frame_equal(result, df[cols].replace(np.inf, np.nan).corr())
    assert counts.at["x", "y"] == 4
    path.write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        full_correlation(meta, cols)
