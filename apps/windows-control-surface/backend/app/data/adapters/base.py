"""Dataset adapter interface.

An adapter's job is narrow: turn one dataset's native format into a
canonical DataFrame whose columns are canonical field names (see
app/schemas/feature_schema.py) plus produce a MappingReport documenting
what was mapped, what was left unavailable, and why. Adapters must never
invent values for unavailable fields — imputation is a separate,
documented step (see app/data/validation.py and app/features/).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd

from app.schemas.feature_schema import FeatureSchema, load_feature_schema


class DatasetAdapterError(Exception):
    """Raised when an adapter cannot map a dataset — always includes a
    specific, actionable reason (missing column, missing config, etc.)."""


@dataclass
class MappingReport:
    adapter_name: str
    source_path: str
    mapped_fields: dict[str, str] = field(default_factory=dict)
    """canonical_field -> source column name (or 'derived'/'constant')"""
    unavailable_fields: list[str] = field(default_factory=list)
    """canonical fields this adapter cannot populate for this dataset"""
    warnings: list[str] = field(default_factory=list)
    row_count: int = 0

    def to_dict(self) -> dict:
        return {
            "adapter_name": self.adapter_name,
            "source_path": self.source_path,
            "mapped_fields": self.mapped_fields,
            "unavailable_fields": self.unavailable_fields,
            "warnings": self.warnings,
            "row_count": self.row_count,
        }


@dataclass
class AdapterResult:
    dataframe: pd.DataFrame
    mapping_report: MappingReport


class DatasetAdapter(ABC):
    name: str = "base"

    def __init__(self, schema: FeatureSchema | None = None) -> None:
        self.schema = schema or load_feature_schema()

    @abstractmethod
    def load(self, source_path: str, **kwargs) -> AdapterResult:
        """Load `source_path` and return a canonical DataFrame + mapping report."""

    def _empty_canonical_frame(self, n_rows: int) -> pd.DataFrame:
        columns = [f.name for f in self.schema.fields]
        return pd.DataFrame({c: [pd.NA] * n_rows for c in columns})
