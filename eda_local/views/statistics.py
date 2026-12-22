"""Interactive column and row statistics."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from eda_local.core import statistics as stats
from eda_local.core.session_manager import SessionStateManager


def open_statistics():
    st.session_state.navigation = "📊 Statistics"


def show():
    st.title("Statistics")
    dataset = SessionStateManager.get_dataset()
    if dataset is None:
        st.info("Choose a file or try the sample in Preprocessing first.")
        return
    data = dataset.data
    sampled = "scan_rows" in dataset.metadata
    if sampled:
        st.warning(f"These statistics and row numbers describe the {len(data):,} sampled rows "
                   f"from {dataset.metadata['scan_rows']:,} source rows.")
    axis = st.radio("Calculate statistics for", ["Each column", "Each row"],
                    horizontal=True, key="stats_axis")
    by_row = axis == "Each row"
    options = data.columns.tolist()
    defaults = stats.numeric_columns(data) if by_row else options
    cols = st.multiselect("Columns to include", options, default=(defaults or options)[:12],
                          max_selections=100, key=f"stats_columns_{axis}")
    if not cols:
        st.info("Select at least one column.")
        return
    if by_row:
        st.caption("Choose comparable measurements in the same units. Row 1 is the first current row.")
    left, right = st.columns(2)
    row_text = left.text_input("Row numbers or ranges", value="1" if by_row else "",
                               placeholder="Blank for all rows, or 1, 4-8, 12",
                               key=f"stats_rows_{axis}")
    level_text = right.text_input("Custom percentiles", value="5, 10, 90, 95, 99", key="stats_levels")
    try:
        levels = stats.percentiles(level_text)
        positions = stats.row_positions(row_text, len(data), 500 if by_row else min(len(data), 100000)) \
            if row_text.strip() or by_row else None
    except ValueError as exc:
        st.warning(str(exc))
        return
    selected = data if positions is None else data.iloc[positions]
    frame = selected[cols]
    if by_row:
        frame = frame.set_axis([f"Row {i+1}" for i in positions])
    key = (axis, tuple(cols), row_text, levels)
    cache = st.session_state.get("cached_statistics")
    if cache is None or cache[0] != key:
        table = stats.summarize(frame, by_row, levels)
        table.index.name = "Row" if by_row else "Column"
        st.session_state.cached_statistics = (key, table)
    else:
        table = cache[1]
    st.subheader("Descriptive statistics")
    st.caption(f"{len(frame):,} rows × {len(cols)} columns · Count, unique and mode use all nonmissing "
               "cells. Numeric measures exclude text, missing values and infinities.")
    if by_row:
        with st.expander("Check selected rows"):
            st.dataframe(frame.head(50), width="stretch")
    groups = {
        "Counts": ["Count", "Missing", "Unique", "Mode", "Mode frequency", "Finite", "Zero", "Negative", "Infinite"],
        "Center and spread": ["Mean", "Median", "Minimum", "Maximum", "Standard deviation", "Variance",
                              "Range", "IQR", "CV (%)", "Median absolute deviation"],
        "Shape and percentiles": ["Skewness", "Excess kurtosis", "Q1 (25%)", "Q2 (50%)", "Q3 (75%)",
                                  *[c for c in table if c.startswith("P")]],
    }
    group = st.radio("Show metrics", ["All", *groups], horizontal=True)
    visible = table if group == "All" else table[[c for c in groups[group] if c in table]]
    if visible.empty:
        st.info("Select a numeric column with finite observations to see these measures.")
    elif len(visible) == 1:
        st.dataframe(visible.T.map(lambda v: "—" if pd.isna(v) else str(v)),
                     width="stretch", height=460)
    else:
        st.dataframe(visible, width="stretch")
    suffix = "sample" if sampled else "selection"
    st.download_button("Download all statistics", table.to_csv(), file_name=f"statistics_{suffix}.csv",
                       mime="text/csv", on_click="ignore")
    with st.expander("How to read these measures"):
        st.write("Standard deviation and variance use the sample denominator n − 1. "
                 "Q1, Q2 and Q3 are the 25th, 50th and 75th percentiles. IQR is Q3 minus Q1. "
                 "Percentiles use linear interpolation. Median absolute deviation is unscaled.")
        st.write("CV is 100 × sample standard deviation divided by the absolute mean. "
                 "It is undefined at zero and unstable near zero. Excess kurtosis uses zero as the normal reference. "
                 "A blank indicates an undefined result. Up to five tied modes are shown.")
    names = stats.numeric_columns(frame)
    if not names:
        st.info("Select numeric columns to run normality tests or fit continuous distributions.")
        return
    st.subheader("Normality tests and distribution fitting")
    target = st.selectbox("Inspect a row" if by_row else "Inspect a column",
                          list(frame.index) if by_row else names, key=f"stats_target_{axis}")
    action = st.radio("Advanced calculation", ["None", "Normality tests", "Fit distributions"],
                      horizontal=True)
    if action == "None":
        return
    x = stats.finite_values(frame.loc[target, names] if by_row else frame[target])
    st.caption(f"{len(x):,} finite values. Use independent, comparable observations. "
               "Repeated or unrelated measurements can make these results misleading.")
    if action == "Normality tests":
        tests = stats.normality(x)
        if not tests:
            st.info("Tests need at least three finite observations with measurable variation.")
            return
        result = pd.DataFrame(tests)
        st.dataframe(result, hide_index=True)
        st.caption("Shapiro–Wilk runs for 3–5,000 observations. D’Agostino–Pearson runs from 20. "
                   "A p-value below 0.05 suggests a departure from normality. A larger value does not prove normality.")
    else:
        fits = stats.fit_distributions(x)
        if not fits:
            st.info("Fitting needs at least five finite observations with measurable variation.")
            return
        result = pd.DataFrame([row for row, _, _ in fits])
        st.caption("Lower AIC indicates a better relative fit among the candidates. It does not prove a good fit. "
                   "Exponential requires nonnegative data and lognormal requires positive data.")
        st.dataframe(result, hide_index=True)
        density, edges = np.histogram(x, bins=30, density=True)
        fig = go.Figure(go.Bar(x=(edges[1:] + edges[:-1])/2, y=density, width=np.diff(edges),
                               name="Observed", opacity=.45))
        for row, grid, curve in fits:
            fig.add_scatter(x=grid, y=curve, name=row["Model"], mode="lines")
        fig.update_layout(xaxis_title=str(target), yaxis_title="Density")
        st.plotly_chart(fig)
    result.insert(0, "Selection", str(target))
    result.insert(1, "Finite observations", len(x))
    st.download_button("Download advanced results", result.to_csv(index=False),
                       file_name=f"advanced_{suffix}.csv", mime="text/csv", on_click="ignore")
