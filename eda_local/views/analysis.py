"""Run only the analysis the user selects."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from eda_local.config.settings import CORRELATION_THRESHOLD
from eda_local.core.profile import correlations, missing_map, quality
from eda_local.core.session_manager import SessionStateManager as State


def show():
    st.title("Explore your data")
    dataset = State.get_dataset()
    if dataset is None:
        st.info("Open Preprocessing to choose a file or try the sample.")
        return
    df = dataset.data
    if "scan_rows" in dataset.metadata:
        st.warning(f"All results here use {len(df):,} sampled rows from {dataset.metadata['scan_rows']:,}. "
                   "Full-file counts and ranges are in Preprocessing.")
    if "cached_quality" not in st.session_state:
        st.session_state.cached_quality = quality(df)
    stats = st.session_state.cached_quality
    for box, name in zip(st.columns(4), list(stats)[:4]):
        box.metric(name, f"{stats[name]:,}")
    views = {"Overview": overview, "Correlation heatmap": heatmap, "Missing data": missing,
             "Distributions": distribution, "Scatter plot": scatter, "Compare groups": compare}
    selected = st.radio("What would you like to explore?", list(views), horizontal=True, key="analysis_view")
    views[selected](df)


def overview(df):
    stats = st.session_state.cached_quality
    if State.is_data_cleaned():
        if "cached_before" not in st.session_state:
            st.session_state.cached_before = quality(st.session_state.original_dataset.data)
        st.subheader("Before and after cleaning")
        st.dataframe(pd.DataFrame({"Original": st.session_state.cached_before, "Current": stats}))
    else:
        st.write(f"**{stats['Completeness %']}%** of cells are filled. "
                 f"**{stats['Unique rows %']}%** of rows remain after removing exact repeats.")
    if "cached_columns" not in st.session_state:
        table = pd.DataFrame({"Type": df.dtypes.astype(str), "Missing": df.isna().sum(),
                              "Distinct": df.nunique()})
        table["Missing %"] = (table.Missing / len(df) * 100).round(2)
        table["Check"] = np.select(
            [table.Distinct.eq(0), table.Distinct.eq(1), table.Missing.gt(0)],
            ["Empty", "One observed value", "Missing values"], default="")
        st.session_state.cached_columns = table.sort_values("Missing", ascending=False)
    table = st.session_state.cached_columns
    st.subheader("Column profile")
    st.dataframe(table, width="stretch")
    st.download_button("Download column profile", table.to_csv(), file_name="columns.csv")
    numeric = df.select_dtypes(include="number")
    if not numeric.empty:
        if "cached_summary" not in st.session_state:
            data = numeric.replace([np.inf, -np.inf], np.nan)
            summary = data.describe().T
            summary["Variance"] = data.var()
            summary["Range"] = summary["max"] - summary["min"]
            summary["IQR"] = summary["75%"] - summary["25%"]
            summary["Skewness"] = data.skew()
            summary["Excess kurtosis"] = data.kurt()
            st.session_state.cached_summary = summary
        st.subheader("Numeric summary")
        st.dataframe(st.session_state.cached_summary, width="stretch")


def heatmap(df):
    names = df.select_dtypes(include="number").columns.tolist()
    if len(names) < 2:
        st.info("Choose a dataset with at least two numeric columns.")
        return
    cols = st.multiselect("Numeric columns (up to 20)", names, default=names[:10], max_selections=20)
    if len(cols) < 2:
        st.info("Select at least two columns.")
        return
    method = st.radio("Measure", ["Pearson", "Spearman"], horizontal=True)
    st.caption("Pearson measures straight-line relationships. Spearman compares ranks. "
               "Blank cells have too few paired values or no variation. Correlation does not establish cause.")
    key = (tuple(cols), method)
    cached = st.session_state.cached_correlations
    if cached.get("key") != key:
        matrix, pairs = correlations(df, cols, method.lower())
        st.session_state.cached_correlations = {"key": key, "matrix": matrix, "pairs": pairs}
    cached = st.session_state.cached_correlations
    matrix, pairs = cached["matrix"], cached["pairs"]
    fig = px.imshow(matrix, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu_r",
                    title=f"{method} correlation", aspect="auto", height=max(400, len(cols) * 36))
    st.plotly_chart(fig)
    threshold = st.slider("Minimum strength in either direction", 0., 1., CORRELATION_THRESHOLD, .05)
    strong = pairs[pairs.Correlation.abs() >= threshold]
    if strong.empty:
        st.info("No pairs at this strength. Lower the threshold to see more.")
    else:
        st.dataframe(strong.round(4), hide_index=True)
    st.download_button("Download correlation matrix", matrix.to_csv(), file_name=f"{method}.csv")


def missing(df):
    names = df.columns[df.isna().any()].tolist()
    if not names:
        st.success("Every cell has a value.")
        return
    cols = st.multiselect("Columns with gaps", names, default=names[:12], max_selections=25)
    if not cols:
        return
    st.caption("Darker blocks contain more gaps. Row numbers start at 1 in the current table.")
    fig = px.imshow(missing_map(df, cols), aspect="auto", zmin=0, zmax=100,
                    labels={"y": "Row range", "color": "Missing %"}, color_continuous_scale="Purples")
    st.plotly_chart(fig)
    st.dataframe(df[cols].isna().sum().rename("Missing cells"))


def distribution(df):
    col = st.selectbox("Column", df.columns.tolist())
    values = df[col].dropna()
    if values.empty:
        st.info("This column is empty.")
        return
    if col not in df.select_dtypes(include="number"):
        counts = values.astype(str).value_counts()
        st.caption(f"Showing up to 20 of {len(counts):,} observed values.")
        st.dataframe(counts.head(20).rename("Count"))
        if st.radio("Chart", ["Bar", "Pie"], horizontal=True) == "Bar":
            st.plotly_chart(px.bar(x=counts.index[:20], y=counts.values[:20], labels={"x": col, "y": "Rows"}))
        else:
            top = counts.head(10)
            labels, sizes = list(top.index), list(top.values)
            if len(counts) > 10:
                labels.append("Remaining categories")
                sizes.append(counts.iloc[10:].sum())
            st.plotly_chart(px.pie(names=labels, values=sizes))
        return
    values = values[np.isfinite(values)].astype(float)
    if values.empty:
        st.info("No finite numbers to plot.")
        return
    st.write(f"Mean {values.mean():.4g} · Median {values.median():.4g} · Mode {values.mode().iloc[0]:.4g}")
    chart = st.radio("Chart", ["Histogram", "Box plot", "Normal Q-Q"], horizontal=True)
    if chart == "Histogram":
        counts, edges = np.histogram(values, bins=st.slider("Bins", 5, 100, 30))
        fig = go.Figure(go.Bar(x=(edges[:-1]+edges[1:])/2, y=counts, width=np.diff(edges)))
        fig.update_layout(xaxis_title=col, yaxis_title="Rows")
    elif chart == "Box plot":
        fig = px.box(y=plot_sample(values), labels={"y": col})
    else:
        from scipy.stats import norm
        if len(values) < 2 or values.nunique() < 2:
            st.info("Choose a column with at least two distinct numbers.")
            return
        probs = np.linspace(.01, .99, 100)
        x = norm.ppf(probs, loc=values.mean(), scale=values.std())
        fig = go.Figure(go.Scatter(x=x, y=values.quantile(probs), mode="markers", name="Observed"))
        fig.add_scatter(x=x, y=x, mode="lines", name="Normal reference")
        fig.update_layout(xaxis_title="Normal quantiles", yaxis_title="Observed quantiles")
        st.caption("Points close to the line suggest a roughly normal distribution.")
    st.plotly_chart(fig)


def plot_sample(data):
    if len(data) > 5000:
        st.caption("Plot shows 5,000 randomly selected observations. Statistics use all eligible rows in this view.")
        return data.sample(5000, random_state=42)
    return data


def scatter(df):
    names = df.select_dtypes(include="number").columns.tolist()
    if len(names) < 2:
        st.info("At least two numeric columns are needed.")
        return
    x = st.selectbox("Horizontal axis", names, key="scatter_x")
    y = st.selectbox("Vertical axis", names, index=1, key="scatter_y")
    if x == y:
        st.info("Select two different columns.")
        return
    data = df[[x, y]].replace([np.inf, -np.inf], np.nan).dropna()
    if data.empty:
        st.info("No paired finite values to plot.")
        return
    fig = px.scatter(plot_sample(data), x=x, y=y)
    if data[x].nunique() > 1:
        from scipy.stats import linregress
        fit = linregress(data[x].astype(float), data[y].astype(float))
        ends = np.array([data[x].min(), data[x].max()])
        fig.add_scatter(x=ends, y=fit.intercept + fit.slope * ends, mode="lines", name="OLS trend")
    st.plotly_chart(fig)
    if data[x].nunique() > 1 and data[y].nunique() > 1:
        st.metric("Correlation Coefficient", f"{data[x].corr(data[y]):.4f}")
    else:
        st.info("Correlation requires variation in both columns.")


def compare(df):
    names = df.select_dtypes(include="number").columns.tolist()
    if not names or len(df.columns) < 2:
        st.info("Choose a table with a numeric measure and a grouping column.")
        return
    value = st.selectbox("Measure", names)
    group = st.selectbox("Group by", [c for c in df.columns if c != value])
    if df[group].nunique() > 100:
        st.info("Choose a group with at most 100 distinct values.")
        return
    pairs = df[[group, value]].dropna()
    if pairs.empty:
        st.info("No complete rows to compare.")
        return
    summary = pairs.groupby(group, observed=True)[value].agg(["count", "mean", "median", "min", "max"])
    st.caption("Only rows with both values are included. Compare group sizes before interpreting averages.")
    st.dataframe(summary)
    st.plotly_chart(px.bar(x=summary.index.astype(str), y=summary["mean"],
                           labels={"x": group, "y": f"Mean of {value}"}))
