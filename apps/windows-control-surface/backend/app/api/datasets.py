from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.data.adapters import ADAPTER_REGISTRY
from app.data.adapters.base import DatasetAdapterError
from app.data.validation import validate_dataset
from app.schemas.feature_schema import load_feature_schema

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])


@router.get("/available")
def list_available_datasets() -> dict:
    from app.core.paths import sample_data_path

    return {
        "adapters": list(ADAPTER_REGISTRY.keys()),
        "sample_dataset_path": str(sample_data_path()),
    }


@router.post("/validate")
def validate_dataset_endpoint(dataset_path: str, adapter: str, adapter_config_path: str | None = None) -> dict:
    adapter_cls = ADAPTER_REGISTRY.get(adapter)
    if adapter_cls is None:
        raise HTTPException(400, f"Unknown adapter '{adapter}'. Available: {list(ADAPTER_REGISTRY)}")
    schema = load_feature_schema()
    try:
        kwargs = {"mapping_config_path": adapter_config_path} if adapter_config_path and adapter == "swell_kw" else {}
        result = adapter_cls(schema).load(dataset_path, **kwargs)
    except DatasetAdapterError as e:
        raise HTTPException(422, str(e)) from e

    report = validate_dataset(result.dataframe, schema)
    return {
        "mapping_report": result.mapping_report.to_dict(),
        "validation_report": report.to_dict(),
        "human_summary": report.human_summary(),
    }
