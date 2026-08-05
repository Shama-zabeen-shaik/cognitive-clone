from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.inference.backend import get_default_backend
from app.models import explainability, registry
from app.models.registry import load_artifact
from app.schemas.models import TargetName
from app.services.explanation_language import build_contributing_factors, summary_sentence
from app.storage.db import get_session

router = APIRouter(prefix="/api/v1/inference", tags=["inference"])
_backend = get_default_backend()


class PredictRequest(BaseModel):
    features: dict[str, float | bool | None] = Field(default_factory=dict)


class TargetPrediction(BaseModel):
    target: str
    model_id: str | None
    probability: float | None
    note: str | None = None


class PredictResponse(BaseModel):
    predictions: list[TargetPrediction]
    explanation: str
    contributing_factors: list[dict]


@router.post("/predict", response_model=PredictResponse)
def predict(request: PredictRequest, session: Session = Depends(get_session)) -> PredictResponse:
    predictions: list[TargetPrediction] = []
    explain_source = None
    for target in TargetName:
        meta = registry.get_active_model(session, target.value)
        if meta is None:
            predictions.append(
                TargetPrediction(
                    target=target.value, model_id=None, probability=None, note="No active model for this target."
                )
            )
            continue
        pipeline = load_artifact(meta.artifact_path)
        row = pd.DataFrame([{f: request.features.get(f) for f in meta.feature_list}])
        proba = _backend.timed_predict_proba(pipeline, row)
        predictions.append(TargetPrediction(target=target.value, model_id=meta.model_id, probability=proba))
        if target == TargetName.overload_binary:
            explain_source = (pipeline, meta, row)

    factors = []
    if explain_source is not None:
        pipeline, meta, row = explain_source
        contributions = explainability.per_prediction_contributions(pipeline, meta.feature_list, meta.algorithm, row)
        factors = build_contributing_factors(contributions)

    return PredictResponse(
        predictions=predictions,
        explanation=summary_sentence(factors),
        contributing_factors=[f.model_dump() for f in factors],
    )
