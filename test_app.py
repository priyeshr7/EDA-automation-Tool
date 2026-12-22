"""Smoke tests that propagate failures to pytest and the command line."""
import pandas as pd


def test_imports():
    from eda_local.app import main
    from eda_local.views import preprocessing, analysis, requirements
    assert all(callable(fn) for fn in (main, preprocessing.show, analysis.show, requirements.show))


def test_basic_functionality():
    from eda_local.core.data_processor import DataProcessor
    from eda_local.core.models import Dataset

    frame = pd.DataFrame({"x": [1, 2, None, 2], "label": ["A", "B", None, "B"]})
    assert Dataset("test", frame).get_summary()["shape"] == (4, 2)
    assert DataProcessor.detect_missing_values(frame)["total_missing"] == 2
    cleaned = DataProcessor.handle_missing_values(frame, "drop")
    assert len(cleaned) == 3
    assert DataProcessor.detect_duplicates(cleaned)["total_duplicates"] == 1
    assert len(DataProcessor.remove_duplicates(cleaned)) == 2


if __name__ == "__main__":
    test_imports()
    test_basic_functionality()
