"""Analysis helpers shared by the browser and reports."""
import numpy as np
import pandas as pd


def quality(df):
    missing = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())
    return {"Rows": len(df), "Columns": len(df.columns), "Missing cells": missing,
            "Duplicate rows": duplicates, "Completeness %": round(100 * (1 - missing / df.size), 2),
            "Unique rows %": round(100 * (1 - duplicates / len(df)), 2)}


def correlations(df, columns, method):
    values = df[columns].replace([np.inf, -np.inf], np.nan)
    matrix = values.corr(method=method, min_periods=2)
    valid = values.notna().astype("int64")
    counts = valid.T @ valid
    i, j = np.triu_indices(len(columns), k=1)
    pairs = pd.DataFrame({"First": matrix.index.take(i), "Second": matrix.index.take(j),
                          "Correlation": matrix.to_numpy()[i, j], "Paired rows": counts.to_numpy()[i, j]})
    return matrix, pairs.dropna().sort_values("Correlation", key=abs, ascending=False)


def missing_map(df, columns, blocks=80):
    """Percent missing in consecutive, nearly equal groups of rows."""
    n = len(df)
    groups = np.arange(n) * min(n, blocks) // n
    rates = df[columns].isna().groupby(groups).mean() * 100
    starts = np.flatnonzero(np.r_[True, np.diff(groups) != 0])
    rates.index = [f"{i+1}–{j}" for i, j in zip(starts, [*starts[1:], n])]
    return rates
