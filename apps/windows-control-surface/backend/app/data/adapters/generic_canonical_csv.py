"""Adapter for CSVs that already use canonical column names (e.g. exports
produced by DemoSyntheticAdapter, or any dataset a user has manually mapped
to the canonical schema themselves)."""

from __future__ import annotations

import pandas as pd

from app.data.adapters.base import AdapterResult, DatasetAdapter, DatasetAdapterError, MappingReport


class GenericCanonicalCsvAdapter(DatasetAdapter):
    name = "generic_canonical_csv"

    def load(self, source_path: str, **kwargs) -> AdapterResult:
        try:
            df = pd.read_csv(source_path)
        except FileNotFoundError as e:
            raise DatasetAdapterError(f"Dataset file not found: {source_path}") from e

        report = MappingReport(adapter_name=self.name, source_path=source_path)

        required_identifiers = [f.name for f in self.schema.identifiers()]
        missing_required = [c for c in required_identifiers if c not in df.columns]
        if missing_required:
            raise DatasetAdapterError(
                f"{self.name}: dataset is missing required identifier columns "
                f"{missing_required}. A canonical CSV must include all of "
                f"{required_identifiers}."
            )

        canonical_names = {f.name for f in self.schema.fields}
        for col in df.columns:
            if col in canonical_names:
                report.mapped_fields[col] = col
            else:
                report.warnings.append(f"Unrecognized column '{col}' ignored (not in canonical schema).")

        for f in self.schema.fields:
            if f.name not in df.columns:
                df[f.name] = pd.NA
                report.unavailable_fields.append(f.name)

        df = df[[f.name for f in self.schema.fields]]
        report.row_count = len(df)
        return AdapterResult(dataframe=df, mapping_report=report)
