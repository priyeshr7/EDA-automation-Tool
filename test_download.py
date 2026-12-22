"""Check the same export functions used by the interface."""
import json
from io import BytesIO, StringIO

import pandas as pd

from eda_local.core import exports
from eda_local.core.models import Dataset
from eda_local.views.preprocessing import generate_summary_report


def example():
    dataset = Dataset("test", pd.DataFrame({"x": [1, 2, 3], "label": ["A", "B", "C"]}))
    dataset.add_cleaning_operation("Removed duplicates")
    return dataset


def test_csv_export():
    frame = example().data
    pd.testing.assert_frame_equal(frame, pd.read_csv(StringIO(frame.to_csv(index=False))))


def test_excel_export():
    dataset = example()
    sheets = pd.read_excel(BytesIO(exports.excel(dataset)), sheet_name=None)
    pd.testing.assert_frame_equal(dataset.data, sheets["Cleaned Data"])
    assert sheets["Cleaning History"]["Operation"].tolist() == ["Removed duplicates"]


def test_metadata_export():
    report = json.loads(exports.metadata(example()))
    assert report["current_shape"] == [3, 2]
    assert len(report["cleaning_operations"]) == 1
    assert report["dataset_name"] == "test"


def test_summary_report():
    report = generate_summary_report(example())
    for text in ["DATA CLEANING SUMMARY REPORT", "test", "Removed duplicates", "label", "x"]:
        assert text in report
