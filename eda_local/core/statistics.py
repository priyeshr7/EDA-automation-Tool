"""Descriptive statistics for a single field or a row of selected fields."""
import re
import warnings

import numpy as np
import pandas as pd


def row_positions(text, size, limit=500):
    """Accept inclusive one-based ranges. Check bounds before expanding them."""
    result = {}
    for item in text.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", item)
        if not match:
            raise ValueError("Enter row numbers or ranges such as 1, 4-8, 12.")
        start, end = int(match[1]), int(match[2] or match[1])
        if not 1 <= start <= end <= size:
            raise ValueError(f"Use ascending row numbers between 1 and {size:,}.")
        if end - start + 1 > limit:
            raise ValueError(f"Select up to {limit} rows at a time.")
        result.update(dict.fromkeys(range(start - 1, end)))
        if len(result) > limit:
            raise ValueError(f"Select up to {limit} rows at a time.")
    return list(result)


def percentiles(text):
    if not text.strip():
        return ()
    try:
        values = sorted(set(float(s) for s in text.split(",")))
    except ValueError:
        raise ValueError("Separate percentile numbers with commas.") from None
    if len(values) > 20 or any(not 0 <= v <= 100 for v in values):
        raise ValueError("Enter up to 20 percentiles from 0 to 100.")
    return tuple(values)


def finite_values(series):
    values = series.to_numpy(dtype=float, na_value=np.nan)
    return values[np.isfinite(values)]


def describe(series, numeric, levels=()):
    counts = series.value_counts(sort=False).loc[lambda c: c > 0]
    highest = int(counts.max()) if len(counts) else 0
    modes = counts[counts == highest]
    if not highest:
        mode = "—"
    elif highest == 1 and len(modes) > 1:
        mode = "All distinct"
    else:
        mode = ", ".join(map(str, modes.index[:5]))
        if len(modes) > 5:
            mode += f" (+{len(modes) - 5} more)"
    result = {"Count": int(series.count()), "Missing": int(series.isna().sum()),
              "Unique": len(counts), "Mode": mode, "Mode frequency": highest}
    if numeric is None:
        return result
    x = finite_values(numeric)
    result.update({"Finite": len(x), "Zero": int((x == 0).sum()),
                   "Negative": int((x < 0).sum()), "Infinite": int(numeric.count() - len(x))})
    if not len(x):
        return result
    q1, median, q3, *custom = np.percentile(x, [25, 50, 75, *levels])
    mean = x.mean()
    std = x.std(ddof=1) if len(x) > 1 else np.nan
    data = pd.Series(x)
    result.update({
        "Mean": mean, "Median": median, "Minimum": x.min(), "Maximum": x.max(),
        "Standard deviation": std, "Variance": x.var(ddof=1) if len(x) > 1 else np.nan,
        "Range": np.ptp(x), "Q1 (25%)": q1, "Q2 (50%)": median, "Q3 (75%)": q3,
        "IQR": q3 - q1, "Skewness": data.skew() if std > 0 and len(x) >= 3 else np.nan,
        "Excess kurtosis": data.kurt() if std > 0 and len(x) >= 4 else np.nan,
        "CV (%)": 100 * std / abs(mean) if mean else np.nan,
        "Median absolute deviation": np.median(np.abs(x - median)),
    })
    for level, value in zip(levels, custom):
        result[f"P{str(level).removesuffix('.0')}"] = value
    return result


def numeric_columns(frame):
    return frame.select_dtypes(include="number").columns.tolist()


def summarize(frame, by_row, levels):
    numbers = numeric_columns(frame)
    if by_row:
        numeric = frame[numbers]
        return pd.DataFrame([
            describe(frame.iloc[i], numeric.iloc[i] if numbers else None, levels)
            for i in range(len(frame))
        ], index=frame.index)
    return pd.DataFrame.from_dict({
        col: describe(frame[col], frame[col] if col in numbers else None, levels)
        for col in frame
    }, orient="index")


def normality(x):
    """Use Shapiro within its p-value range and an omnibus test for larger samples."""
    from scipy import stats
    if len(x) < 3 or np.ptp(x) == 0:
        return []
    tests = []
    if len(x) <= 5000:
        tests.append(("Shapiro–Wilk", stats.shapiro))
    if len(x) >= 20:
        tests.append(("D’Agostino–Pearson", stats.normaltest))
    results = []
    for name, test in tests:
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            try:
                statistic, p = test(x)
            except RuntimeWarning:
                continue
        if np.isfinite(p):
            results.append({"Test": name, "Statistic": statistic, "p-value": p,
                            "At 5% significance": "Evidence against normality" if p < .05
                            else "Insufficient evidence against normality"})
    return results


def fit_distributions(x):
    """Compare continuous models by AIC on the same finite observations."""
    from scipy import stats
    if len(x) < 5 or np.ptp(x) == 0:
        return []
    candidates = [("Normal", stats.norm, {}), ("Laplace", stats.laplace, {})]
    if x.min() >= 0:
        candidates.append(("Exponential", stats.expon, {"floc": 0}))
    if x.min() > 0:
        candidates.append(("Lognormal", stats.lognorm, {"floc": 0}))
    results = []
    grid = np.linspace(x.min(), x.max(), 250)
    for name, model, fixed in candidates:
        with np.errstate(all="ignore"):
            try:
                params = model.fit(x, **fixed)
                likelihood = model.logpdf(x, *params).sum()
                density = model.pdf(grid, *params)
            except (ValueError, FloatingPointError, OverflowError, stats.FitError):
                continue
        if np.isfinite(likelihood) and np.isfinite(density).all():
            results.append(({"Model": name, "AIC": 2 * (len(params) - len(fixed) - likelihood),
                             "Location": params[-2], "Scale": params[-1],
                             "Shape": params[0] if len(params) > 2 else None}, grid, density))
    return sorted(results, key=lambda fit: fit[0]["AIC"])
