# EDA Local

Explore, clean and download tables in a local browser. No account, subscription, API key or hosted database is needed. The package includes a small sales dataset for trying the workflow.

## Install and launch

Use Python 3.11 or later. The tested setup is Python 3.13 on macOS. Install from GitHub while connected to the internet. EDA Local is not published on PyPI.

### 1. Get the project

Download [the project ZIP](https://github.com/priyeshr7/EDA-automation-Tool/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing `pyproject.toml`. If you have Git, you can instead run

```sh
git clone https://github.com/priyeshr7/EDA-automation-Tool.git
cd EDA-automation-Tool
```

### 2. Install in a private Python environment

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/eda-local
```

**Windows PowerShell** with Python 3.13

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\eda-local.exe
```

The dot in `pip install .` means the current project folder. Installation adds the `eda-local` command to the environment. On later visits run only the last line for your platform from the same folder. On macOS you can also double-click **Open EDA.command** in Finder after setup.

### 3. Open the workspace

The launcher opens [EDA Local in your browser](http://127.0.0.1:8501). If the browser stays closed, follow that link. Keep the terminal open while working. Save your downloads before pressing **Ctrl+C** in the terminal to stop the app.

- If port 8501 is busy, append `--port 8502` to the launch command and open [port 8502](http://127.0.0.1:8502).
- If you already have an activated virtual environment and Git, you can install directly with `python -m pip install "git+https://github.com/priyeshr7/EDA-automation-Tool.git@main"` and launch with `eda-local` or `python -m eda_local`.
- To update a Git checkout, run `git pull --ff-only`, repeat the installation line and relaunch. The Mac shortcut is included with the source folder.

The launcher binds to 127.0.0.1 and disables Streamlit usage statistics. Use a trusted personal computer. Other users on a shared host could also access a local server.

## Try the sample from start to finish

1. In **Preprocessing**, select **Try a sample dataset**. The sales table has eight rows, one missing revenue value and one repeated row.
2. Open **Analysis** in the sidebar. Choose **Correlation heatmap** and compare Units with Revenue. Switch between Pearson for linear relationships and Spearman for ranks.
3. Open **Statistics**, choose **Each column** and select Revenue. Check that Count is 7 and Missing is 1. Try percentiles `10, 50, 90` and select **Download all statistics**.
4. Return to **Preprocessing**. Choose **Duplicates**, keep the first occurrence and click **Remove Duplicates**. Then choose **Missing values**, select median filling and click **Apply Missing Value Handling**.
5. Open **Analysis → Overview** to compare the original and cleaned tables. You should see seven rows, zero missing cells and zero duplicate rows.
6. Return to **Preprocessing** and download the cleaned Excel workbook. To work with your own data, choose a CSV, Excel workbook or flat JSON file in the uploader.

After editing, download CSV, Excel, JSON metadata or a text summary. These files are built on demand. Use Excel to keep formula-like text literal. CSV preserves raw values, which spreadsheet software may interpret as formulas. Reset restores the latest successful upload. Removing an upload clears its session data. Results are temporary. Save downloads before closing the session.

## Statistics

Use **Explore row and column statistics** after loading a table or select **Statistics** in the sidebar. This view leaves the original table and cleaning history unchanged.

- **Each column** summarizes the selected fields over all current rows by default. To compare a subset, enter row positions such as `1, 5-10, 25` (up to 100,000 explicit positions).
- **Each row** compares the selected measurements within each specified row (up to 500). Pick comparable fields such as monthly sales in the same currency. Positions start at 1 after cleaning. The first 12 fields are preselected in column mode and up to 12 numeric fields in row mode. Choose up to 100 fields.
- **Show metrics** groups counts, center and spread, shape and percentiles. Enter up to 20 custom percentiles between 0 and 100. Export the complete table as CSV.
- **Advanced calculation** runs on one selected row or column. Shapiro–Wilk is used for 3–5,000 finite observations and D’Agostino–Pearson for 20 or more. Both require variation. See the SciPy documentation for [Shapiro–Wilk](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.shapiro.html) and [the omnibus normality test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.normaltest.html).
- **Fit distributions** compares normal and Laplace models, plus exponential for nonnegative values and lognormal for positive values (both with location fixed at zero). Review the fitted curves alongside the histogram. Lower AIC favors a model relative to the other candidates. A fit needs at least five observations with variation. Use continuous measurements, not category codes.

In large-file mode these calculations cover the labeled scan sample. A statistics export describes the current selection. Missing, infinite and text cells are excluded from numeric calculations. Count, distinct values and mode include all nonmissing cells.

## Choose the right mode

| | Standard workspace | Large-file scan |
|---|---|---|
| Input | CSV, first Excel sheet, flat JSON | UTF-8 CSV with header or flat Parquet on disk |
| Method | Full table in memory | Batches of up to 25,000 rows and 500,000 cells |
| Full-file results | All statistics and cleaning | Row count, missing counts and percentages, numeric ranges and optional Pearson matrix |
| Interactive analysis | Current working table | Repeatable random sample of up to 10,000 rows and 500,000 cells |
| Editing | Yes | Read-only |

For a file larger than available working memory, start with a file or directory argument. In the Mac shortcut use **Scan large file**. The folder option lists only its immediate CSV and Parquet files.

```sh
.venv/bin/eda-local "/path/to/sales.parquet"
.venv/bin/eda-local "/path/to/folder"
```

Select **Scan file**. For a full-data heatmap, pick 2–10 numeric columns in Preprocessing and click **Calculate across all rows**. This reads the file again. The pair counts exclude missing and infinite observations. The other Analysis views, including Spearman and duplicate counts, describe the sample. Rare groups may be absent. Scatter and box plots cap displayed points at 5,000. The interface labels sampling.

Standard uploads have a 200 MiB ceiling. Parsed tables, backups and exports may need several times the file size in memory. Prefer a scan when unsure. Scans accept up to 500 columns. A batch limit counts cells, not bytes. Long strings, compressed row groups and parser buffers still affect memory. CSV parsing infers types and common missing tokens. Check identifiers with leading zeros, dates and category codes before relying on results. Use trusted files. No source file is edited.

## Development

Run these commands inside an activated virtual environment from the project root. The optional wheel build requires `uv` and writes the package to `dist/`.

```sh
python -m pip install -e '.[test]'
python -m pytest -W error -q
python -m streamlit run app.py --server.address=127.0.0.1
uv build --wheel
```

The application, views, data processors and settings live under `eda_local/`. The root app.py is a development entry point. See [feature research and verification](ROADMAP.md) for the release scope and [the original review](DEPLOYMENT_REVIEW.md) for historical findings. Older review paths refer to the pre-package layout.
