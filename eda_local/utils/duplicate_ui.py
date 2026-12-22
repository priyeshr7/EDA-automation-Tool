"""
UI components for duplicate detection and removal
"""

import streamlit as st
import pandas as pd
from typing import Dict, List, Any, Optional
from eda_local.core.data_processor import DataProcessor


def show_duplicate_analysis(df: pd.DataFrame, subset: List[str] = None) -> None:
    """Display duplicate analysis in Streamlit."""

    st.subheader("🔍 Duplicate Analysis")

    duplicate_info = DataProcessor.detect_duplicates(df, subset)

    if 'error' in duplicate_info:
        st.error(f"Error in duplicate analysis: {duplicate_info['error']}")
        return

    if duplicate_info['total_duplicates'] == 0:
        st.success("✅ No duplicate rows found in the dataset!")
        return

    # Overall statistics
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Duplicates", duplicate_info['total_duplicates'])

    with col2:
        st.metric("Duplicate Percentage", f"{duplicate_info['duplicate_percentage']:.2f}%")

    with col3:
        st.metric("Unique Groups", len(duplicate_info['duplicate_groups']))

    # Show duplicate groups
    if duplicate_info['duplicate_groups']:
        st.subheader("Duplicate Groups")

        # Show summary of duplicate groups
        group_summary = []
        for group_key, group_info in duplicate_info['duplicate_groups'].items():
            group_summary.append({
                'Group': group_key[:50] + "..." if len(group_key) > 50 else group_key,
                'Count': group_info['count'],
                'First Index': group_info['first_occurrence']
            })

        if group_summary:
            summary_df = pd.DataFrame(group_summary)
            st.dataframe(summary_df, width="stretch")

        # Show actual duplicate rows (limited)
        if len(duplicate_info['duplicate_rows']) > 0:
            st.write("**Sample Duplicate Rows:**")
            sample_size = min(20, len(duplicate_info['duplicate_rows']))
            st.dataframe(
                duplicate_info['duplicate_rows'].head(sample_size),
                width="stretch"
            )

            if len(duplicate_info['duplicate_rows']) > sample_size:
                st.info(f"Showing {sample_size} of {len(duplicate_info['duplicate_rows'])} duplicate rows")

    # Column-wise analysis
    if duplicate_info['column_analysis']:
        st.subheader("Column-wise Duplicate Analysis")

        col_analysis_df = pd.DataFrame.from_dict(
            duplicate_info['column_analysis'],
            orient='index'
        )

        # Format the dataframe for better display
        col_analysis_df = col_analysis_df.round(2)
        st.dataframe(
            col_analysis_df.style.format({
                'duplicate_percentage': '{:.2f}%',
                'uniqueness_ratio': '{:.2f}%'
            }),
            width="stretch"
        )

    # Recommendations
    if duplicate_info['recommendations']:
        st.subheader("💡 Recommendations")
        for rec in duplicate_info['recommendations']:
            st.info(rec)


def show_duplicate_handler(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Show duplicate handling interface and return processed DataFrame.

    Args:
        df: DataFrame to process

    Returns:
        Processed DataFrame or None if no processing selected
    """

    st.subheader("🛠️ Remove Duplicates")

    # Column subset selection
    st.write("**Select columns for duplicate detection:**")

    use_all_columns = st.radio(
        "Detection method:",
        options=[True, False],
        format_func=lambda x: "All columns" if x else "Specific columns",
        key="duplicate_detection_method"
    )

    selected_columns = None
    if not use_all_columns:
        selected_columns = st.multiselect(
            "Choose columns:",
            options=list(df.columns),
            default=list(df.columns),
            help="Select columns to consider when identifying duplicates",
            key="duplicate_columns"
        )

        if not selected_columns:
            st.warning("Please select at least one column for duplicate detection.")
            return None

    options = {"first": "Keep first occurrence", "last": "Keep last occurrence",
               False: "Remove every copy of repeated rows"}
    selected_keep = st.selectbox("Which duplicates to keep:", list(options),
                                 format_func=options.get, key="duplicate_keep_strategy")
    removed = int(df.duplicated(subset=selected_columns, keep=selected_keep).sum())
    st.info(f"{removed:,} rows would be removed. {len(df) - removed:,} would remain.")

    if st.button("Remove Duplicates", type="primary"):
        try:
            processed_df = DataProcessor.remove_duplicates(
                df,
                subset=selected_columns,
                keep=selected_keep
            )

            # Show results
            original_count = len(df)
            new_count = len(processed_df)
            removed_count = original_count - new_count

            if processed_df.empty:
                st.warning("This would remove all rows or columns. Choose a different option.")
                return None
            if removed_count == 0:
                st.info("No values changed. Try a different strategy or column selection.")
                return None

            st.success(f"✅ Duplicates removed successfully!")
            st.info(f"Removed {removed_count} duplicate rows ({(removed_count/original_count*100):.2f}%)")

            return processed_df

        except Exception as e:
            st.error(f"Error removing duplicates: {str(e)}")
            return None

    return None


def show_advanced_duplicate_analysis(df: pd.DataFrame) -> None:
    """Show advanced duplicate analysis with detailed insights."""

    st.subheader("🔬 Advanced Duplicate Analysis")

    # Column selection for analysis
    selected_cols = st.multiselect(
        "Select columns for detailed analysis:",
        options=list(df.columns),
        default=list(df.columns)[:5] if len(df.columns) > 5 else list(df.columns),
        key="advanced_duplicate_cols", max_selections=6
    )

    if not selected_cols:
        st.warning("Please select at least one column for analysis.")
        return

    # Analyze duplicates for selected columns
    duplicate_info = DataProcessor.detect_duplicates(df, selected_cols)

    if duplicate_info['total_duplicates'] == 0:
        st.success("No duplicates found for selected columns.")
        return

    # Detailed duplicate groups analysis
    st.write("**Detailed Duplicate Groups:**")

    if duplicate_info['duplicate_groups']:
        # Create expandable sections for each duplicate group
        for i, (group_key, group_info) in enumerate(duplicate_info['duplicate_groups'].items()):
            if i >= 10:  # Limit to first 10 groups
                st.info(f"Showing first 10 of {len(duplicate_info['duplicate_groups'])} duplicate groups")
                break

            with st.expander(f"Group {i+1}: {group_key[:100]}... ({group_info['count']} rows)"):
                # Get the actual rows for this group
                group_indices = group_info['indices']
                group_rows = df.loc[group_indices]

                st.write(f"**Indices:** {group_indices}")
                st.write(f"**First occurrence:** {group_info['first_occurrence']}")

                # Show the duplicate rows
                st.dataframe(group_rows, width="stretch")

                # Show differences between rows (if any)
                if len(group_rows) > 1:
                    st.write("**Differences between duplicate rows:**")

                    # Check which columns have different values
                    diff_cols = []
                    for col in df.columns:
                        if col not in selected_cols:  # Only check non-key columns
                            unique_vals = group_rows[col].nunique()
                            if unique_vals > 1:
                                diff_cols.append(col)

                    if diff_cols:
                        st.write(f"Columns with differences: {', '.join(diff_cols)}")
                        diff_df = group_rows[diff_cols]
                        st.dataframe(diff_df, width="stretch")
                    else:
                        st.info("All rows are identical")

    # Duplicate patterns analysis
    st.write("**Duplicate Patterns:**")

    # Analyze which combinations of columns have the most duplicates
    pattern_analysis = []

    for i in range(1, min(4, len(selected_cols) + 1)):  # Check combinations up to 3 columns
        from itertools import combinations

        for col_combo in combinations(selected_cols, i):
            count = int(df.duplicated(subset=list(col_combo)).sum())
            if count > 0:
                pattern_analysis.append({
                    'Columns': ', '.join(col_combo),
                    'Duplicate Count': count,
                    'Duplicate %': 100 * count / len(df)
                })

    if pattern_analysis:
        pattern_df = pd.DataFrame(pattern_analysis)
        pattern_df = pattern_df.sort_values('Duplicate Count', ascending=False)
        st.dataframe(
            pattern_df.style.format({'Duplicate %': '{:.2f}%'}),
            width="stretch"
        )
    else:
        st.info("No duplicate patterns found for selected columns.")
