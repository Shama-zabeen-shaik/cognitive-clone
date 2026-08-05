"""Adapter that generates (or loads a cached) synthetic canonical dataset.

If `source_path` already exists it is loaded as a canonical CSV (e.g. the
committed data/sample/demo_cognitive_state.csv). If it does not exist, a
fresh deterministic synthetic dataset is generated via
app/data/synthetic_generator.py and, if the parent directory exists, cached
to `source_path` for reuse.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.data.adapters.base import AdapterResult, DatasetAdapter, MappingReport
from app.data.synthetic_generator import generate_canonical_dataframe


class DemoSyntheticAdapter(DatasetAdapter):
    name = "demo_synthetic"

    def load(
        self,
        source_path: str,
        n_participants: int = 10,
        seed: int = 42,
        force_regenerate: bool = False,
        **kwargs,
    ) -> AdapterResult:
        path = Path(source_path) if source_path else None
        report = MappingReport(adapter_name=self.name, source_path=source_path or "<generated>")

        if path and path.exists() and not force_regenerate:
            df = pd.read_csv(path)
            report.warnings.append(f"Loaded cached synthetic dataset from {path}.")
        else:
            df = generate_canonical_dataframe(n_participants=n_participants, seed=seed)
            report.warnings.append(
                f"Generated fresh synthetic dataset (n_participants={n_participants}, seed={seed})."
            )
            if path and path.parent.exists():
                df.to_csv(path, index=False)
                report.warnings.append(f"Cached generated dataset to {path}.")

        for f in self.schema.fields:
            if f.name not in df.columns:
                df[f.name] = pd.NA
                report.unavailable_fields.append(f.name)
            else:
                report.mapped_fields[f.name] = f.name

        df = df[[f.name for f in self.schema.fields]]
        report.row_count = len(df)
        return AdapterResult(dataframe=df, mapping_report=report)
