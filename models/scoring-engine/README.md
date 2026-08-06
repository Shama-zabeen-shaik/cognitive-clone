# Scoring Engine

The fusion/scoring model that combines derived signals from all connected
devices into cognitive-overload, fatigue, and focus-decline estimates,
with a portable, fidelity-gated ONNX model and locally validated Snapdragon X
Elite QNN context binary.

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
| [`deployment/npu/`](deployment/npu/) | Portable multi-target ONNX artifact and hash/fidelity manifest |
| [`deployment/qnn/`](deployment/qnn/) | QAIRT DLC, SC8380XP Hexagon context binary, hardware accuracy/performance manifest |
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

The verified fallback remains `SklearnBackend` on CPU. The portable ONNX graph
uses fixed-batch `[1, 34]` inputs, combines all three targets, reproduces
fold-specific missing-value handling and
isotonic calibration with standard tensor operations, and passed a maximum
absolute probability-error gate of `0.0001`.

`MultiTargetOnnxBackend` selects QNN only when the local process exposes
`QNNExecutionProvider`, the model hash and fidelity manifest pass, session
creation actually selects QNN, and source model IDs match the active registry.
Otherwise it keeps sklearn selected and exposes the precise fallback reason in
`/api/v1/system/status`. See
[`../../docs/snapdragon-npu-validation.md`](../../docs/snapdragon-npu-validation.md).

QAIRT/QNN 2.32.6 has separately executed the promoted FP16 context binary on
the local SC8380XP Hexagon HTP. Its 64-case hardware gate passed with zero of
192 decision flips. Basic profiling measured 0.078 ms average accelerator
execution, but 3.475 ms average QNN NetRun inference after RPC/runner overhead.
The service therefore remains on its truthful CPU fallback until it owns a
resident native QNN session; successful command-line NPU evidence is not
misrepresented as the dashboard's current provider.

For integration testing, `SEVENTH_SENSE_ACCELERATOR=qnn_cli` enables an explicit
ARM64 QNN NetRun bridge. The bridge validates the promoted context binary and
output tensor and identifies itself as `qualcomm_qnn_hexagon_cli_bridge`; it is
not described as the resident production runtime.
