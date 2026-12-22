"""Single-pass file profiling. Only the current batch and a sample stay resident."""
from pathlib import Path

import numpy as np
import pandas as pd
from pyarrow import parquet

from eda_local.core.models import Dataset


def scan_file(path: Path, sample_size=10_000, batch_size=25_000) -> Dataset:
    """Count every row and null, track numeric ranges and retain uniform sample rows."""
    if min(sample_size, batch_size) < 1:
        raise ValueError("Choose positive batch and sample sizes.")
    signature = file_signature(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        # Stable text representation across batches. Infer numeric columns after scanning.
        columns = pd.read_csv(path, nrows=0).columns
    elif suffix == ".parquet":
        with parquet.ParquetFile(path) as source:
            columns = pd.Index(source.schema_arrow.names)
    else:
        raise ValueError("Choose a CSV or Parquet file.")
    if not 1 <= len(columns) <= 500 or not columns.is_unique:
        raise ValueError("Choose a file with 1–500 uniquely named columns.")
    batch_size = min(batch_size, 500_000 // len(columns))
    sample_size = min(sample_size, 500_000 // len(columns))

    def batches():
        if suffix == ".csv":
            with pd.read_csv(path, chunksize=batch_size, dtype="string") as reader:
                yield from reader
        else:
            with parquet.ParquetFile(path) as source:
                for batch in source.iter_batches(batch_size=batch_size):
                    yield batch.to_pandas(ignore_metadata=True)

    rng = np.random.default_rng(42)
    keys = np.empty(0)
    sample = None
    total = 0
    missing = pd.Series(0, index=columns, dtype="int64")
    numeric = set(columns)
    ranges = {}
    for frame in batches():
        if frame.empty:
            continue
        frame.index = pd.RangeIndex(total, total + len(frame))
        total += len(frame)
        missing += frame.isna().sum()
        for name in list(numeric):
            values = frame[name].dropna()
            if values.empty:
                continue
            if suffix == ".parquet" and not pd.api.types.is_numeric_dtype(values):
                numeric.remove(name)
                continue
            numbers = pd.to_numeric(values, errors="coerce")
            if numbers.isna().any():
                numeric.remove(name)
                continue
            lo, hi = numbers.min(), numbers.max()
            prev_lo, prev_hi = ranges.get(name, (lo, hi))
            ranges[name] = min(lo, prev_lo), max(hi, prev_hi)

        # Retaining the smallest independent random keys gives every row equal odds.
        priorities = rng.random(len(frame))
        if len(keys) == sample_size:
            keep = priorities < keys.max()
            frame, priorities = frame.loc[keep], priorities[keep]
        if len(priorities):
            keys = np.concatenate([keys, priorities])
            pool = frame if sample is None else pd.concat([sample, frame])
            idx = np.argpartition(keys, min(sample_size, len(keys)) - 1)[:sample_size]
            sample, keys = pool.iloc[idx].copy(), keys[idx]

    if file_signature(path) != signature:
        raise ValueError("The file changed during the scan. Try again.")
    if sample is None:
        raise ValueError("No rows found.")
    summary = pd.DataFrame({"Missing": missing, "Missing %": 100 * missing / total})
    for name in columns:
        if name in numeric and name in ranges:
            summary.loc[name, ["Minimum", "Maximum"]] = ranges[name]
            if suffix == ".csv":
                sample[name] = pd.to_numeric(sample[name], errors="coerce")
    sample = sample.sort_index().reset_index(drop=True)
    if suffix == ".parquet" and any(sample[col].map(lambda x: not pd.api.types.is_scalar(x)).any() for col in columns):
        raise ValueError("Nested Parquet values are unsupported. Choose a flat table.")
    return Dataset(name=path.stem, data=sample, metadata={
        "source_path": path, "signature": signature,
        "scan_rows": total, "scan_summary": summary, "original_shape": sample.shape,
        "file_size_mb": path.stat().st_size / 1024**2,
    })


def file_signature(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def full_correlation(metadata, columns, batch_size=25_000):
    """Combine centered sums of squares for each pair using only finite observations."""
    from itertools import combinations_with_replacement

    if not 2 <= len(columns) <= 10 or len(set(columns)) != len(columns):
        raise ValueError("Select between two and ten distinct numeric columns.")
    path = metadata["source_path"]
    signature = metadata["signature"]
    if file_signature(path) != signature:
        raise ValueError("The file changed. Clear the scan and open it again.")

    def selected_batches():
        if path.suffix.lower() == ".csv":
            with pd.read_csv(path, usecols=columns, chunksize=batch_size, dtype="string") as reader:
                for chunk in reader:
                    yield chunk[columns].apply(pd.to_numeric, errors="raise")
        else:
            with parquet.ParquetFile(path) as source:
                for batch in source.iter_batches(batch_size=batch_size, columns=columns):
                    yield batch.to_pandas(ignore_metadata=True)[columns]

    pairs = list(combinations_with_replacement(range(len(columns)), 2))
    counts = np.zeros((len(columns), len(columns)), dtype=np.int64)
    means = np.zeros((len(pairs), 2))
    sums = np.zeros((len(pairs), 2, 2))
    for frame in selected_batches():
        values = frame.to_numpy(dtype=float, na_value=np.nan)
        valid = np.isfinite(values)
        for k, (i, j) in enumerate(pairs):
            xy = values[valid[:, i] & valid[:, j]][:, [i, j]]
            n = len(xy)
            if not n:
                continue
            old = counts[i, j]
            center = xy.mean(axis=0)
            delta = center - means[k]
            xy -= center
            sums[k] += xy.T @ xy + np.outer(delta, delta) * (old * n / (old + n))
            means[k] += delta * (n / (old + n))
            counts[i, j] = counts[j, i] = old + n
    if file_signature(path) != signature:
        raise ValueError("The file changed during analysis. Please rescan.")
    result = np.full(counts.shape, np.nan)
    for (i, j), cov in zip(pairs, sums):
        scale = np.sqrt(cov[0, 0]) * np.sqrt(cov[1, 1])
        if counts[i, j] > 1 and scale > 0:
            result[i, j] = result[j, i] = np.clip(cov[0, 1] / scale, -1, 1)
    return (pd.DataFrame(result, index=columns, columns=columns),
            pd.DataFrame(counts, index=columns, columns=columns))
