from __future__ import annotations

import hashlib

import pandas as pd


def dataset_fingerprint(df: pd.DataFrame, adapter_name: str) -> str:
    content_hash = hashlib.sha256()
    content_hash.update(adapter_name.encode())
    content_hash.update(str(len(df)).encode())
    try:
        row_hash = pd.util.hash_pandas_object(df, index=False).sum()
        content_hash.update(str(int(row_hash)).encode())
    except TypeError:
        content_hash.update(df.to_csv(index=False).encode())
    return content_hash.hexdigest()[:16]
