from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models import explainability, registry
from app.models.registry import load_artifact
from app.schemas.models import FeatureImportance, ModelMetadata
from app.storage.db import get_session

router = APIRouter(prefix="/api/v1/models", tags=["models"])


@router.get("", response_model=list[ModelMetadata])
def list_models(target: str | None = None, session: Session = Depends(get_session)) -> list[ModelMetadata]:
    return registry.list_models(session, target=target)


@router.get("/{model_id}", response_model=ModelMetadata)
def get_model(model_id: str, session: Session = Depends(get_session)) -> ModelMetadata:
    model = registry.get_model(session, model_id)
    if model is None:
        raise HTTPException(404, f"Model '{model_id}' not found.")
    return model


@router.post("/{model_id}/activate", response_model=ModelMetadata)
def activate_model(model_id: str, session: Session = Depends(get_session)) -> ModelMetadata:
    try:
        return registry.activate_model(session, model_id)
    except registry.ActivationError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/{model_id}/importance", response_model=FeatureImportance)
def get_feature_importance(model_id: str, session: Session = Depends(get_session)) -> FeatureImportance:
    model = registry.get_model(session, model_id)
    if model is None:
        raise HTTPException(404, f"Model '{model_id}' not found.")
    pipeline = load_artifact(model.artifact_path)
    importance = explainability.global_feature_importance(pipeline, model.feature_list, model.algorithm.value)
    method = "coefficients" if model.algorithm.value == "logistic_regression" else "impurity_importance"
    return FeatureImportance(model_id=model_id, global_importance=importance, method=method)
