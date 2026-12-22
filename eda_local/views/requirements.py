"""In-app help for local users."""
import streamlit as st


def show():
    st.title("How to use EDA Local")
    st.markdown("""
    **1. Start with a table.** Open Preprocessing and try the sample sales data or choose a CSV,
    Excel workbook (first sheet) or flat JSON file. Work on a copy of trusted data.
    Check dates, IDs and numbers in the preview. Automatic parsing can drop leading zeros.

    **2. Explore.** Open Analysis. The overview flags gaps and columns with only one observed value.
    In Missing data, darker blocks show where gaps cluster. Use Distributions for unusually high
    or low values and Compare groups to compare a numeric measure across categories.

    **3. Check relationships.** In Correlation heatmap, select two or more numeric columns.
    Values near +1 move together and values near −1 move in opposite directions.
    A result based on just two pairs can look perfect by accident. Check the paired row count,
    then use Scatter plot to inspect the relationship. A trend alone does not prove cause.

    **4. Clean and compare.** Return to Preprocessing. Choose one cleaning step at a time.
    A repeated purchase may be legitimate. Check your duplicate keys before removing rows.
    A median can fill numeric gaps but changes the distribution. Outliers beyond 1.5 times
    the interquartile range may be real observations. Compare results in Analysis before exporting.

    **5. Save your work.** After an edit, download the cleaned table or summary.
    Reset restores the latest successful upload. Closing the session can lose changes.
    The original file on disk stays unchanged.
    """)
    with st.expander("Statistics for columns and rows"):
        st.write("Open Statistics from the sidebar. Select Each column for a summary down the table "
                 "or Each row to compare measurements in the same units. Enter row positions such as "
                 "1, 3-6. Change the percentile list and download the results. For continuous measurements, "
                 "try normality tests or compare fitted curves with the histogram.")
    with st.expander("Files too big for memory"):
        st.code('eda-local "/path/to/data-folder"', language="shell")
        st.write("Select a CSV or Parquet file and click Scan file. Counts, missing rates and numeric ranges "
                 "on Preprocessing cover the full file. You can also calculate Pearson correlation across all rows there. "
                 "Analysis uses up to 10,000 sampled rows. "
                 "Rare events may be absent. Cleaning is disabled in this mode.")
    with st.expander("Local operation"):
        st.write("The launcher uses a browser connected to this computer. Stop the server with Ctrl+C. "
                 "No account, cloud service or API key is required. Keep the server private.")
