# EDA Local 0.1.0 · feature research and release notes

## Why these features

The priorities reflect recurring tasks across established EDA resources. These sources do not provide a measured ranking of user frequency.

| Task | Evidence | Current implementation |
|---|---|---|
| Understand a new table | [Sweetviz](https://pypi.org/project/sweetviz/) and [YData Profiling](https://docs.profiling.ydata.ai/latest/) emphasize quick profiling | Column types, gaps, distinct counts, constant flags, summary downloads |
| Inspect distribution and unusual observations | [NIST graphical techniques](https://www.itl.nist.gov/div898/handbook/eda/section3/eda33.htm) cover histograms, box plots, Q-Q and scatter plots | Select a variable, inspect its shape, compare groups and review IQR outliers |
| Check relationships | [Sweetviz](https://github.com/fbdesignpro/sweetviz#features) includes feature associations and comparisons | Pearson and Spearman heatmaps with pair counts, thresholds, trend lines and group summaries |
| Act on results | The original project already offered cleaning and exports | Reset, before/after indicators, conversion by column, deferred downloads using [Streamlit callbacks](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button) |

## Delivered stages

1. Installable Python wheel and local launcher. Moving views into a namespace removes the conflict with Streamlit's automatic pages.
2. Single active view, revision-scoped session results, on-demand workbook creation, direct duplicate masks, bounded preview and chart sizes. Removed unused direct plotting and machine-learning dependencies.
3. Batch CSV and Parquet scans with uniform random priorities. Each row has equal inclusion probability. The optional second pass merges centered sums per numeric pair. Per-pair counts are shown alongside the matrix.
4. Regression checks cover cleaning persistence, sample and scan workflows, both input engines, correlation parity with pandas, stale files and literal spreadsheet text.

## Local measurement

One synthetic CSV of 5,000,000 rows and four columns (116.24 MiB) contained an integer ID, a measure missing every tenth row, a five-level text field and twice the ID. A Python 3.13 run on macOS profiled it in 5.12 seconds and calculated the three-column full-file Pearson matrix in another 5.22 seconds. The process peak resident size was about 128 MiB. The scan counted 500,000 gaps and retained 10,000 rows. The ID and doubled ID correlation was 1.0. This measures the processing functions only, excluding browser, Streamlit and file creation time. It is one observation on narrow data, not a capacity guarantee.

## Future stages

1. Validate the first-use workflow with nontechnical users, especially how they interpret samples, missing values and identifiers. Test installation on Windows and Linux and add signed native installers if demand warrants them.
2. Add a portable HTML report, explicit type overrides at import and a reproducible recipe for cleaning. Validate exported values against a reloaded table.
3. Add categorical associations and two-dataset comparison with safeguards for sparse groups. Test high-cardinality columns and show group sizes.
4. Evaluate out-of-core transformations and writing new Parquet files. Require parity with in-memory results across chunk boundaries and interruption tests before enabling full-file edits.
