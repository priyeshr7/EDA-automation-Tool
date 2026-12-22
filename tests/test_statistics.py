from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from eda_local.core.statistics import (
    fit_distributions, normality, percentiles, row_positions, summarize,
)


def test_nonfinite_and_mixed():
    data = pd.DataFrame({"x": [-2, 0, 2, 2, np.inf, -np.inf, np.nan],
                         "group": list("abbccbb")})
    result = summarize(data, False, (10., 90.))
    x = result.loc["x"]
    assert (x["Missing"], x["Count"], x["Unique"], x["Finite"]) == (1, 6, 5, 4)
    assert (x["Zero"], x["Negative"], x["Infinite"]) == (1, 1, 2)
    assert (x["Mean"], x["Median"], x["Mode"]) == (.5, 1, "2.0")
    assert x["Variance"] == pytest.approx(11/3)
    assert x["Standard deviation"] == pytest.approx(np.sqrt(11/3))
    assert x["CV (%)"] == pytest.approx(200*np.sqrt(11/3))
    assert (x["Minimum"], x["Maximum"], x["Range"]) == (-2, 2, 4)
    assert (x["Q1 (25%)"], x["Q2 (50%)"], x["Q3 (75%)"], x["IQR"]) == (-.5, 1, 2, 2.5)
    assert x["P10"] == pytest.approx(-1.4)
    assert x["Median absolute deviation"] == 1
    assert x["Skewness"] == pytest.approx(data.x[:4].skew())
    assert x["Excess kurtosis"] == pytest.approx(data.x[:4].kurt())
    assert result.loc["group", "Mode"] == "b"
    assert pd.isna(result.loc["group", "Mean"])


def test_row_and_constant():
    df = pd.DataFrame({"x": [-1., 2.], "y": [1., 2.], "label": ["A", "B"]}, index=[3, 7])
    table = summarize(df, True, ())
    assert table.at[3, "Count"] == 3 and table.at[3, "Finite"] == 2
    assert table.at[3, "Mean"] == 0 and pd.isna(table.at[3, "CV (%)"])
    assert table.at[7, "Standard deviation"] == 0
    assert pd.isna(table.at[7, "Skewness"])
    assert summarize(pd.DataFrame({"x": [np.nan]}), False, ()).at["x", "Finite"] == 0


def test_selectors():
    assert row_positions("3, 1-3, 5", 5) == [2, 0, 1, 4]
    assert percentiles("95, 2.5, 95") == (2.5, 95)
    for invalid in ["0", "1-6", "2-1", "a", ""]:
        with pytest.raises(ValueError):
            row_positions(invalid, 5)
    for invalid in ["inf", "nan", "101", "a,b", "-1"]:
        with pytest.raises(ValueError):
            percentiles(invalid)


def test_models_and_tests():
    assert not normality(np.ones(10))
    assert not fit_distributions(np.array([1, 2, 3]))
    x = np.random.default_rng(7).normal(size=6000)
    assert len(normality(x[:30])) == 2
    assert len(normality(x)) == 1
    fits = fit_distributions(x)
    assert [row["Model"] for row, _, _ in fits] == ["Normal", "Laplace"]
    assert len(fit_distributions(np.exp(x))) == 4


def test_statistics_flow():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=90).run()
    app.button[0].click().run()
    next(b for b in app.button if "statistics" in b.label).click().run()
    assert not app.exception
    assert app.title[0].value == "Statistics"
    app.radio[-1].set_value("Fit distributions").run()
    assert not app.exception and app.get("plotly_chart")
    app.radio[-1].set_value("Normality tests").run()
    assert not app.exception
    assert len(app.get("download_button")) == 2
    app.radio(key="stats_axis").set_value("Each row").run()
    assert not app.exception
    app.text_input[0].set_value("2, 4-5").run()
    assert not app.exception
    assert list(app.session_state.cached_statistics[1].index) == ["Row 2", "Row 4", "Row 5"]
    app.text_input[1].set_value("999").run()
    assert app.warning and not app.exception
