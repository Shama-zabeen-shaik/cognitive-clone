from app.data.adapters.base import DatasetAdapter, MappingReport
from app.data.adapters.demo_synthetic import DemoSyntheticAdapter
from app.data.adapters.generic_canonical_csv import GenericCanonicalCsvAdapter
from app.data.adapters.swell_kw import SwellKwAdapter

ADAPTER_REGISTRY: dict[str, type[DatasetAdapter]] = {
    "generic_canonical_csv": GenericCanonicalCsvAdapter,
    "swell_kw": SwellKwAdapter,
    "demo_synthetic": DemoSyntheticAdapter,
}

__all__ = [
    "DatasetAdapter",
    "MappingReport",
    "GenericCanonicalCsvAdapter",
    "SwellKwAdapter",
    "DemoSyntheticAdapter",
    "ADAPTER_REGISTRY",
]
