# Scoring Engine

The fusion/scoring model that combines derived signals from all connected
devices into cognitive-overload, fatigue, and focus-decline estimates,
intended to eventually run on-device on the Snapdragon X Elite NPU (see
"Runtime status" below — CPU-only today).

**Status:** ML training/evaluation/registry pipeline implemented and
runnable. Model code and configuration live in
[`apps/windows-control-surface/backend/`](../../apps/windows-control-surface/backend/)
(`app/models/`, `app/data/`, `app/features/`, `app/inference/`) since the
training pipeline and the serving API share code; this directory holds the
model-specific artifacts, reports, and configuration that belong
conceptually to the scoring engine rather than to the API application:

| Path | Contents |
|---|---|
| [`../../apps/windows-control-surface/backend/configs/`](../../apps/windows-control-surface/backend/configs/) | Versioned YAML: canonical feature schema, SWELL-KW mapping, training config, intervention thresholds, simulation scenarios |
| [`artifacts/`](artifacts/) | Serialized (joblib) trained model files, one per registered model — gitignored |
| [`reports/`](reports/) | Training run reports — gitignored |

Three targets are trained (`overload_binary`, `fatigue_binary`,
`focus_decline_binary`) across three candidate algorithms (logistic
regression, random forest, XGBoost) via
`python -m app.cli train`. See
[`../../docs/ml-workflow.md`](../../docs/ml-workflow.md) for the full
training/evaluation/registry workflow and
[`../../docs/model-card.md`](../../docs/model-card.md) /
[`model_card.md`](model_card.md) for the filled-in model card.

## Runtime status

Inference currently runs via `SklearnBackend` (CPU, `app/inference/backend.py`).
`OnnxRuntimeBackend` and `QualcommBackend` are explicit, non-functional
placeholders for the future NPU path — see
[`../../docs/edge-first-architecture.md`](../../docs/edge-first-architecture.md).
No NPU execution is claimed anywhere in this codebase; the System & Device
Status dashboard page reports the actually-selected provider.
