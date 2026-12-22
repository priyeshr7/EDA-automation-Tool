"""
Preprocessing page for EDA Automation Tool
Handles file upload, data cleaning, and preprocessing operations.
"""

import streamlit as st
from eda_local.core import exports
from eda_local.views.statistics import open_statistics
from eda_local.views.start import show_sources, show_scan
import pandas as pd
from eda_local.core.data_processor import DataProcessor
from eda_local.core.session_manager import SessionStateManager
from eda_local.core.models import Dataset
from eda_local.utils.missing_value_ui import show_missing_value_analysis, show_missing_value_handler
from eda_local.utils.duplicate_ui import show_duplicate_analysis, show_duplicate_handler, show_advanced_duplicate_analysis
from eda_local.config.settings import MAX_FILE_SIZE_MB, SUPPORTED_FILE_TYPES


def show():
    """Display the preprocessing page."""

    st.title("🔧 Data Preprocessing")
    st.markdown("Upload your dataset and perform data cleaning operations.")

    # File upload section
    show_sources()
    show_file_upload()
    dataset = SessionStateManager.get_dataset()
    if dataset:
        st.button("📊 Explore row and column statistics", on_click=open_statistics)
    if dataset and "scan_rows" in dataset.metadata:
        show_scan(dataset)
        return

    # Data preview section
    if SessionStateManager.is_data_loaded():
        show_data_preview()

        # Download section (if data has been cleaned)
        dataset = SessionStateManager.get_dataset()
        if dataset and dataset.is_cleaned():
            st.markdown("---")
            show_download_section(dataset)

        # Data cleaning options
        st.markdown("---")
        show_cleaning_options()
    else:
        st.info("👆 Please upload a dataset to begin preprocessing.")


def _upload_changed():
    """Only explicit uploader changes should replace or clear the working data."""
    uploaded_file = st.session_state.dataset_upload
    st.session_state.pop("upload_error", None)
    if uploaded_file is None:
        SessionStateManager.clear_dataset()
        return

    try:
        valid, message = DataProcessor.validate_file_upload(uploaded_file)
        if not valid:
            raise ValueError(message)
        dataset = DataProcessor.load_file(uploaded_file)
        SessionStateManager.set_dataset(dataset)
    except ValueError as exc:
        st.session_state.upload_error = str(exc)


def show_file_upload():
    """Display file upload interface."""
    st.subheader("📁 Upload Dataset")
    uploaded_file = st.file_uploader(
        "Choose a file",
        type=SUPPORTED_FILE_TYPES,
        key="dataset_upload",
        on_change=_upload_changed,
        help=f"Supported formats: {', '.join(SUPPORTED_FILE_TYPES)}. Max size: {MAX_FILE_SIZE_MB}MB"
    )
    dataset = SessionStateManager.get_dataset()
    if st.session_state.get("upload_error"):
        st.error(st.session_state.upload_error)
        if dataset:
            st.warning(f"Upload failed. Still using the previous dataset, {dataset.name}.")
    if dataset and "scan_rows" in dataset.metadata:
        st.button("Clear scan", on_click=SessionStateManager.clear_dataset)
        return
    if dataset:
        st.success(f"Active dataset — {dataset.name}")
        rows, columns, size = st.columns(3)
        rows.metric("Rows", dataset.data.shape[0])
        columns.metric("Columns", dataset.data.shape[1])
        size.metric("Size (MB)", f"{dataset.metadata.get('file_size_mb', 0):.2f}")
        st.button("🔄 Reset to Original Data", on_click=SessionStateManager.reset_dataset)
        # Navigation can remove the uploader widget while leaving the dataset active.
        if uploaded_file is None:
            st.button("Clear data", on_click=SessionStateManager.clear_dataset)


def show_data_preview():
    """Display data preview and basic information."""

    dataset = SessionStateManager.get_dataset()
    if not dataset:
        return

    st.subheader("👀 Data Preview")

    st.dataframe(dataset.data.head(20), width="stretch")
    st.caption("First 20 rows. Open Analysis for the column profile, summary statistics and heatmaps.")


def show_cleaning_options():
    """Display data cleaning options."""

    dataset = SessionStateManager.get_dataset()
    if not dataset:
        return

    st.subheader("🧹 Data Cleaning")

    # Show cleaning history
    if dataset.cleaning_history:
        with st.expander("📋 Cleaning History"):
            for operation in dataset.cleaning_history:
                st.text(operation)

    actions = {"Missing values": show_missing_values_section, "Duplicates": show_duplicates_section,
               "Data types": show_data_types_section, "Outliers": show_outliers_section}
    selected = st.radio("Choose a cleaning step", list(actions), horizontal=True, key="clean_step")
    actions[selected](dataset)


def show_missing_values_section(dataset: Dataset):
    """Show missing values handling section."""

    # Analysis
    if "cached_missing" not in st.session_state:
        st.session_state.cached_missing = DataProcessor.detect_missing_values(dataset.data, patterns=False)
    info = st.session_state.cached_missing
    show_missing_value_analysis(dataset.data, info)

    st.markdown("---")

    # Handler
    processed_df = show_missing_value_handler(dataset.data, info)

    if processed_df is not None:
        # Update dataset
        updated_dataset = Dataset(
            name=dataset.name,
            data=processed_df,
            metadata=dataset.metadata.copy(),
            cleaning_history=dataset.cleaning_history.copy(),
            quality_metrics=dataset.quality_metrics.copy()
        )

        SessionStateManager.update_dataset(updated_dataset, f"Handled missing values using {st.session_state.missing_strategy}")
        st.rerun()


def show_duplicates_section(dataset: Dataset):
    """Show duplicate handling section."""

    # Basic duplicate analysis
    if st.checkbox("Show duplicate groups and column details"):
        show_duplicate_analysis(dataset.data)

    st.markdown("---")

    # Duplicate handler
    processed_df = show_duplicate_handler(dataset.data)

    if processed_df is not None:
        # Update dataset
        updated_dataset = Dataset(
            name=dataset.name,
            data=processed_df,
            metadata=dataset.metadata.copy(),
            cleaning_history=dataset.cleaning_history.copy(),
            quality_metrics=dataset.quality_metrics.copy()
        )

        removed_count = len(dataset.data) - len(processed_df)
        SessionStateManager.update_dataset(updated_dataset, f"Removed {removed_count} duplicate rows")
        st.rerun()

    # Advanced analysis (optional)
    if st.checkbox("Show Advanced Duplicate Analysis", key="advanced_duplicates"):
        st.markdown("---")
        show_advanced_duplicate_analysis(dataset.data)


def show_data_types_section(dataset: Dataset):
    """Show data type conversion section."""

    st.write("**Data Types:**")

    dtypes_df = pd.DataFrame({
        'Column': dataset.data.columns,
        'Current Type': dataset.data.dtypes.astype(str),
        'Non-null Count': dataset.data.count(),
        'Sample Values': [str(dataset.data[col].dropna().iloc[:3].tolist()) for col in dataset.data.columns]
    })

    st.dataframe(dtypes_df, width="stretch")

    column = st.selectbox("Column to convert", dataset.data.columns.tolist())
    kind = st.radio("Convert to", ["Number", "Date", "Text"], horizontal=True)
    if st.button("Convert column", type="primary"):
        try:
            data = dataset.data.copy()
            if kind == "Number":
                data[column] = pd.to_numeric(data[column], errors="raise")
            elif kind == "Date":
                data[column] = pd.to_datetime(data[column].astype("string"), errors="raise")
            else:
                data[column] = data[column].astype("string")
        except (ValueError, TypeError, OverflowError) as exc:
            st.error(f"Column unchanged. {exc}")
            return
        if data[column].equals(dataset.data[column]):
            st.info("That column already has the selected type.")
            return
        from dataclasses import replace
        updated = replace(dataset, data=data, cleaning_history=dataset.cleaning_history.copy())
        SessionStateManager.update_dataset(updated, f"Converted {column} to {kind}")
        st.rerun()


def show_outliers_section(dataset: Dataset):
    """Show outlier detection section."""

    st.write("**Outlier Detection:**")

    numeric_cols = dataset.data.select_dtypes(include=['number']).columns.tolist()

    if not numeric_cols:
        st.info("No numeric columns found for outlier detection.")
        return

    # Column selection
    selected_col = st.selectbox("Select column for outlier detection:", numeric_cols)

    if selected_col:
        col_data = dataset.data[selected_col].dropna()

        if col_data.empty:
            st.info("This column has no non-missing values to check for outliers.")
            return

        # Calculate outliers using IQR method
        Q1 = col_data.quantile(0.25)
        Q3 = col_data.quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR

        outliers = col_data[(col_data < lower_bound) | (col_data > upper_bound)]

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Values", len(col_data))

        with col2:
            st.metric("Outliers", len(outliers))

        with col3:
            outlier_percentage = (len(outliers) / len(col_data)) * 100
            st.metric("Outlier %", f"{outlier_percentage:.2f}%")

        if len(outliers) > 0:
            st.warning(f"Found {len(outliers)} outliers in '{selected_col}'")

            # Show outlier values
            if st.checkbox("Show outlier values"):
                st.write("Outlier values:")
                st.write(outliers.tolist())

            # Remove outliers button
            if st.button("Remove Outliers", type="primary"):
                # Remove rows with outliers in selected column
                mask = (dataset.data[selected_col] >= lower_bound) & (dataset.data[selected_col] <= upper_bound)
                cleaned_data = dataset.data[mask | dataset.data[selected_col].isna()]

                updated_dataset = Dataset(
                    name=dataset.name,
                    data=cleaned_data,
                    metadata=dataset.metadata.copy(),
                    cleaning_history=dataset.cleaning_history.copy(),
                    quality_metrics=dataset.quality_metrics.copy()
                )

                removed_count = len(dataset.data) - len(cleaned_data)
                SessionStateManager.update_dataset(updated_dataset, f"Removed {removed_count} outlier rows from '{selected_col}'")
                st.success(f"✅ Removed {removed_count} rows with outliers!")
                st.rerun()
        else:
            st.success("✅ No outliers found!")


def show_download_section(dataset: Dataset):
    """Display download options for cleaned dataset."""

    st.subheader("💾 Download Cleaned Dataset")

    # Show cleaning summary
    if dataset.cleaning_history:
        with st.expander("📋 View Cleaning Operations", expanded=False):
            st.write("**Operations performed:**")
            for i, operation in enumerate(dataset.cleaning_history, 1):
                st.text(f"{i}. {operation}")

    # Download statistics
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Current Rows", dataset.data.shape[0])

    with col2:
        original_shape = dataset.metadata.get('original_shape', (0, 0))
        rows_removed = original_shape[0] - dataset.data.shape[0]
        st.metric("Rows Removed", rows_removed)

    with col3:
        if original_shape[0] > 0:
            retention_rate = (dataset.data.shape[0] / original_shape[0]) * 100
            st.metric("Data Retention", f"{retention_rate:.1f}%")
        else:
            st.metric("Data Retention", "N/A")

    st.caption("Files are prepared when clicked. CSV preserves raw text. Use Excel for literal spreadsheet cells.")
    options = [
        ("CSV", "csv", "text/csv", lambda: dataset.data.to_csv(index=False)),
        ("Excel", "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         lambda: exports.excel(dataset)),
        ("Metadata", "json", "application/json", lambda: exports.metadata(dataset)),
        ("Summary", "txt", "text/plain", lambda: generate_summary_report(dataset)),
    ]
    for slot, (label, ext, mime, generate) in zip(st.columns(4), options):
        slot.download_button(label, generate, file_name=f"{dataset.name}_cleaned.{ext}",
                             mime=mime, on_click="ignore", width="stretch")


def generate_summary_report(dataset: Dataset) -> str:
    """Generate a text summary report of the dataset and cleaning operations."""

    from datetime import datetime

    report_lines = [
        "=" * 80,
        "DATA CLEANING SUMMARY REPORT",
        "=" * 80,
        "",
        f"Dataset Name: {dataset.name}",
        f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "=" * 80,
        "DATASET INFORMATION",
        "=" * 80,
        "",
        f"Original Shape: {dataset.metadata.get('original_shape', 'N/A')}",
        f"Current Shape: {dataset.data.shape}",
        f"Rows Removed: {dataset.metadata.get('original_shape', (0, 0))[0] - dataset.data.shape[0]}",
        f"Columns: {dataset.data.shape[1]}",
        "",
        "Column Names:",
        ", ".join(dataset.data.columns.tolist()),
        "",
        "=" * 80,
        "DATA QUALITY METRICS",
        "=" * 80,
        "",
        f"Total Cells: {dataset.data.shape[0] * dataset.data.shape[1]}",
        f"Missing Values: {dataset.data.isnull().sum().sum()}",
        f"Completeness: {((dataset.data.shape[0] * dataset.data.shape[1] - dataset.data.isnull().sum().sum()) / (dataset.data.shape[0] * dataset.data.shape[1]) * 100):.2f}%",
        f"Duplicate Rows: {dataset.data.duplicated().sum()}",
        "",
        "=" * 80,
        "CLEANING OPERATIONS PERFORMED",
        "=" * 80,
        ""
    ]

    if dataset.cleaning_history:
        for i, operation in enumerate(dataset.cleaning_history, 1):
            report_lines.append(f"{i}. {operation}")
    else:
        report_lines.append("No cleaning operations performed.")

    report_lines.extend([
        "",
        "=" * 80,
        "COLUMN STATISTICS",
        "=" * 80,
        ""
    ])

    # Add column statistics
    for col in dataset.data.columns:
        col_data = dataset.data[col]
        report_lines.append(f"\n{col}:")
        report_lines.append(f"  Data Type: {col_data.dtype}")
        report_lines.append(f"  Non-null Count: {col_data.count()}")
        report_lines.append(f"  Missing Count: {col_data.isnull().sum()}")
        report_lines.append(f"  Unique Values: {col_data.nunique()}")

        if pd.api.types.is_numeric_dtype(col_data):
            report_lines.append(f"  Mean: {col_data.mean():.2f}")
            report_lines.append(f"  Median: {col_data.median():.2f}")
            report_lines.append(f"  Std Dev: {col_data.std():.2f}")
            report_lines.append(f"  Min: {col_data.min():.2f}")
            report_lines.append(f"  Max: {col_data.max():.2f}")

    report_lines.extend([
        "",
        "=" * 80,
        "END OF REPORT",
        "=" * 80
    ])

    return "\n".join(report_lines)
