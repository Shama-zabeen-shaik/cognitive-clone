from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from app.schemas.feature_schema import load_feature_schema

router = APIRouter(prefix="/api/v1/features", tags=["features"])


@router.get("/schema")
def get_feature_schema() -> dict:
    schema = load_feature_schema()
    return {
        "version": schema.version,
        "groups": schema.groups,
        "default_training_exclude_groups": schema.default_training_exclude_groups,
        "fields": [asdict(f) for f in schema.fields],
    }
