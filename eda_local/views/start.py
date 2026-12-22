"""Optional local sources enabled by the launcher."""
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from eda_local.core.models import Dataset
from eda_local.core.scan import scan_file, full_correlation
from eda_local.core.session_manager import SessionStateManager as State


def demo():
    data = pd.DataFrame({
        "Region": ["East", "West", "East", "North", "West", "North", "East", "East"],
        "Units": [2, 3, 4, 3, 8, 6, 2, 25],
        "Revenue": [40, 60, 75, None, 145, 110, 40, 415],
        "Discount": [0, 0, 5, 10, 8, 10, 0, 15],
    })
    State.set_dataset(Dataset("Sample sales", data))
    st.session_state.pop("upload_error", None)


def show_sources():
    if State.is_data_loaded():
        return
    st.button("Try a sample dataset", on_click=demo)
    source = os.getenv("EDA_LOCAL_SOURCE")
    if not source:
        st.caption('Large CSV or Parquet? Start with eda-local "path/to/folder" to scan files in batches.')
        return
    path = Path(source)
    st.subheader("Scan a large file")
    st.caption("Read the entire file in batches. Explore a repeatable sample without editing the source.")
    try:
        choices = [path] if path.is_file() else sorted(
            p for p in path.iterdir() if not p.is_symlink() and p.is_file()
            and p.suffix.lower() in {".csv", ".parquet"}
        )
        if not choices:
            st.info("No CSV or Parquet files in this folder.")
            return
        chosen = st.selectbox("Local file", choices, format_func=lambda p: p.name)
        if st.button("Scan file", type="primary"):
            with st.spinner("Counting rows and profiling columns…"):
                data = scan_file(chosen)
            State.set_dataset(data)
            st.session_state.pop("upload_error", None)
            st.rerun()
    except (OSError, ValueError, TypeError, OverflowError, NotImplementedError) as exc:
        st.error(f"Could not scan this file. {exc}")


def show_scan(dataset):
    st.subheader(f"Full file · {dataset.metadata['scan_rows']:,} rows")
    st.dataframe(dataset.metadata["scan_summary"], width="stretch")
    st.download_button("Download full-file profile", dataset.metadata["scan_summary"].to_csv(),
                       file_name="profile.csv")
    st.caption("Ranges cover numeric columns. Blank ranges mean nonnumeric or entirely missing.")
    names = dataset.data.select_dtypes(include="number").columns.tolist()
    if len(names) >= 2:
        cols = st.multiselect("Full-file Pearson heatmap · choose 2 to 10 columns",
                              names, default=names[:5], max_selections=10)
        if st.button("Calculate across all rows", disabled=len(cols) < 2):
            try:
                with st.spinner("Reading selected columns from disk…"):
                    matrix, counts = full_correlation(dataset.metadata, cols)
                st.session_state.cached_full = (cols, matrix, counts)
            except (ValueError, OSError, TypeError, OverflowError) as exc:
                st.session_state.pop("cached_full", None)
                st.error(str(exc))
        cached = st.session_state.get("cached_full")
        if cached and cached[0] == cols:
            import plotly.express as px
            _, matrix, counts = cached
            st.plotly_chart(px.imshow(matrix, zmin=-1, zmax=1, text_auto=".2f",
                                      color_continuous_scale="RdBu_r", title="Full-file Pearson correlation"))
            st.caption("Paired finite rows used in each cell. Blank correlations have too few values or no variation.")
            st.dataframe(counts)
            st.download_button("Download full-file correlations", matrix.to_csv(), file_name="full_pearson.csv")
    st.write("Sample preview")
    st.dataframe(dataset.data.head(20), width="stretch")
    st.info("Open Analysis in the sidebar to explore the sample. Cleaning is disabled for scans.")
