# Deployment review and improvement plan

Reviewed commit `9e9cc63` on 22 December 2026. Scope includes the Streamlit entry point, all Python modules and tests, settings, dependencies, README and tracked files. Assumption for planning is a small personal deployment with a possible public portfolio link. No hosting platform or capacity target was specified.

**Implementation update, 22 December 2026.** The five critical findings from the review summary have been addressed locally. Uploads now load on change, replacements refresh the reset snapshot, imputation writes back to the frame, empty numeric inputs are handled and scatter plots use SciPy for OLS. A failed replacement retains the previous dataset with a warning. Duplicate analysis and its test fixture were also corrected. The full suite now reports **65 passed and 10 warnings**, including [Streamlit workflow tests](tests/test_workflows.py). The evidence and line numbers below describe the original baseline.

**Hold public uploads** until resource and data handling checks pass. Native page routing, hosting capacity and deployment readiness remain separate work.

## 1. Fix the user journey first

| Priority and location | Evidence and impact | Change and acceptance check |
|---|---|---|
| P0 · [Upload](pages/preprocessing.py#L54), [session](core/session_manager.py#L100) | Every preprocessing run reloads a populated uploader. Cleaning calls `st.rerun()`, which restores raw data and hides downloads. Clearing the uploader leaves data active. A second file retains the first file's reset snapshot within the same session. | Load only on explicit upload changes. Replace original, working data, history, flags and dependent results together after validation. Separate reset from new upload and provide Clear data. Keep navigation independent of uploader widget lifetime. Test the sequence below. |
| P0 · [Imputation](core/data_processor.py#L294), [handler](utils/missing_value_ui.py#L146) | Four failing tests on pandas 3.1.2. In-place fills on an intermediate Series leave nulls in the returned frame. The handler can log success even if nothing changed. | Assign the filled Series back to its column. Handle unsupported types and all-null columns explicitly. Record strategy, columns and actual affected counts. Assert the original is intact and no-op actions add no history. |
| P0 · [Outliers](pages/preprocessing.py#L307), [column info](core/models.py#L44), [overview](pages/analysis.py#L64) | Uploading a CSV with an entirely empty first numeric column crashed preprocessing at line 327, even without selecting Outliers. Dropping all rows or columns also leaves invalid denominators in summaries and reports. Reset is inside the numeric-only section. | Skip empty series, reject empty transformations before committing, and place reset outside the tabs. Verify all-null, one-row, text-only and all-duplicate inputs can be inspected and reset. |
| P0 · [Scatter](pages/analysis.py#L367), [dependencies](requirements.txt) | Selecting two distinct numeric columns raised `ModuleNotFoundError: statsmodels` in AppTest. Both controls start on the same column, hiding this on startup. | Ship plain scatter by default or declare and test statsmodels for OLS. Only fit with adequate finite paired observations and varying X. Test a fresh install with two distinct selections. |
| P0 · [Routing](app.py#L28), [analysis module](pages/analysis.py#L15) | The custom selector calls `show()`. Native Streamlit page scripts define functions only. AppTest switching directly to the analysis script yielded no title. | Pick one router. Smallest change is to move page modules out of the auto-discovered pages directory, update imports and retain the selector. Verify every visible destination renders with and without data. |

**Regression scenario.** Use Streamlit AppTest with this CSV.

```csv
x,y
1,2
1,2
3,4
```

1. Upload and click Remove Duplicates. Observed three rows and empty history. Require two rows, one operation and a downloadable two-row CSV.
2. Change a widget, visit Analysis and return. Require the same cleaned data and history. Reset should restore three rows and clear history.
3. Replace the file with different contents under the same filename. Reset must restore the second file. Try a failed replacement and ensure the UI explicitly identifies any retained dataset. Clear data and verify both snapshots and all exports disappear.
4. Repeat with a second independent session. Verify neither data nor generated files cross sessions.

## 2. Scope a safe first deployment

- **Start small.** Run a single Streamlit instance with HTTPS and host-managed access for personal use. Publish a sample-only version if public access is important. Session data is temporary. Explain processing on the host, what is kept, how to clear it and when to download. Verify host logging and retention before promising deletion.
- **Bound uploads before processing.** [Validation](core/data_processor.py#L143) checks extension, byte count and emptiness. The 200 MB setting does not bound parsed memory, working copies, charts or exports. Start with a provisional 10 MB CSV-only pilot, enforce the same cap in Streamlit and the host, and set row, column and cell budgets during parsing. Use bounded reads and reject excess with a clear message. For Excel, enforce expanded-size and sheet limits before full parsing. For JSON, restrict to flat scalar records or explicitly flatten nested values before uniqueness checks. Retain other formats privately until tested. See [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
- **Control exported spreadsheet content.** [Downloads](pages/preprocessing.py#L408) pass through uploaded strings and headers. Write untrusted text as literal XLSX cells and verify cell types on readback. Label raw CSV for programmatic use and explain spreadsheet interpretation risks. Keep any spreadsheet-oriented escaping separate from the working data and test the target reader. See [OWASP CSV guidance](https://community.owasp.org/attacks/CSV_Injection).
- **Operate within a budget.** Set host memory and concurrency limits, rate-limit public uploads, keep detailed exceptions out of the UI and avoid logging names, rows or raw parser errors. Track peak process memory, operation duration, rejected inputs and restarts. Run one and three simultaneous sessions with tall, wide, high-cardinality and duplicate-heavy files on the intended host. Provisional gate: peak memory below 70% of the instance limit, no restarts, ordinary widget changes under one second at p95. Reduce limits if these fail. No hosted load test has been run.
- **Release and recovery.** Lock Python and resolved dependencies after fixes. In CI install from scratch, run the whole suite and AppTest flow, then smoke-test `streamlit run app.py --server.headless true` on staging. Verify upload rejection, navigation, exports and restart behavior. Keep a known-good release available to redeploy. Disable uploads if capacity or isolation checks fail.

## 3. Optimize measured work

Local microbenchmark, median of three single calls, 20,000 rows by six integer columns. Each column is the row number modulo 10,000. These are operation times on this machine, excluding browser and network overhead.

| Operation | Time |
|---|---:|
| Full DataProcessor.detect_duplicates | 54.65 ms |
| DataFrame.duplicated().sum() | 1.54 ms |
| CSV serialization without index | 12.17 ms |
| XLSX to BytesIO via openpyxl without index | 717.54 ms |

1. **Generate one requested download at a time.** [Download section](pages/preprocessing.py#L371) constructs CSV, workbook, metadata and report whenever cleaned data renders. This cost becomes visible once persistence works. Prepare on request and invalidate on dataset changes. Assert zero workbook writes on ordinary reruns.
2. **Split counts from details.** [Duplicate UI](utils/duplicate_ui.py#L107) runs full detection for the overview, strategy and preview. [Detection](core/data_processor.py#L462) builds masks, copies duplicate rows, groups them and stores indices. Use counts for previews, fetch only requested groups, and include null keys consistently. [Advanced analysis](utils/duplicate_ui.py#L301) can issue 1,350 full calls for 20 selected columns when duplicates exist. Require explicit execution, cap combinations and use count-only calls. Verify parity for subset, null and keep-none cases.
3. **Compute only the active view.** Default [Streamlit tabs](https://docs.streamlit.io/develop/api-reference/layout/st.tabs) execute hidden content too. Gate heavy sections using a selector or tracked tabs. Share one missing-count vector between [analysis and handler](utils/missing_value_ui.py#L16), remove the unused strategy calculation at line 77 and avoid processing full preview copies for every widget change. Cache small results inside the session by dataset revision and options. Invalidate on upload, edit, reset and clear.
4. **Bound visuals.** [Analysis](pages/analysis.py#L321) computes all numeric pairs and annotates the matrix. Require a selected subset for wide data, vectorize upper-triangle filtering, aggregate histogram bins, limit categorical bars and label deterministic scatter samples. Compute reported statistics on the full eligible data. Read CSV from the byte stream and sample encoding detection before decoding the entire file twice.

## 4. Correctness and maintenance follow-up

- [Analysis](pages/analysis.py#L233) generates random theoretical quantiles on every render. Use deterministic normal quantiles and skip constant or undersized samples. At line 395, report zero as no linear correlation and undefined values as unavailable. Align the FAQ with pandas excess kurtosis, where normal is zero. Read the threshold from settings instead of hardcoding 0.7.
- [Conversion](pages/preprocessing.py#L252) checks only object dtype, uses errors='ignore' and swallows exceptions. Support string dtype explicitly, preview conversions and preserve identifiers with leading zeros at ingestion. Reject ambiguous conversions with a visible reason.
- Consolidate the four repeated Dataset reconstruction blocks in preprocessing into one tested transformation function. Separate upload bytes from in-memory size in [Dataset.get_summary](core/models.py#L31). Remove unused settings and state after confirming consumers. Audit unused direct dependencies such as seaborn and scikit-learn before trimming. Retain dependencies needed indirectly for styling or plots.
- Update README and [in-app help](pages/requirements.py#L141) with the tested runtime, actual exports, limits and privacy behavior. Remove host diagnostics from the public UI. README references a missing LICENSE. Confirm the intended license before adding it. Add ignore rules and untrack 28 bytecode files and .DS_Store in a separate cleanup change.

## Verification baseline

Local Python 3.13.5, pandas 3.1.2, Streamlit 1.69.0 and Plotly 7.2.0. Reproduce dependency resolution and run from repository root with the following command. Versions can drift until locked.

```sh
uv run --no-project --python 3.13 --with-requirements requirements.txt --with pytest python -B -m pytest -q -p no:cacheprovider
```

**51 passed, 7 failed, 8 warnings.** Four imputation failures are described above. Two failures in [duplicate tests](tests/test_duplicate_ui.py#L23) expect exact duplicates despite different values. Use identical rows for full-row tests and explicit subset keys for partial matches. The seventh expects a ValueError for invalid columns while detection returns an error dictionary. Standardize the contract and test UI error handling.

The root [smoke tests](test_app.py#L21) return booleans and [Excel test](test_download.py#L72) catches assertion errors. Let failures propagate and test production exporters instead of duplicating export logic. README's tests-only command misses both root files. AppTest startup passed, but the interactive failures above show why startup alone is insufficient. No production deployment, browser compatibility pass or dependency vulnerability audit was performed.
