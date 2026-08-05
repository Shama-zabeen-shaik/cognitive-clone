# Snapdragon NPU validation contract

This document separates a portable model artifact from proof that it executed
on the Snapdragon X Elite Hexagon NPU. A successful ONNX export or a hosted
QUAD profile is not local-NPU evidence.

## Portable candidate

`models/scoring-engine/deployment/npu/manifest.json` records the model hash,
feature order, source model IDs, fidelity results, and current runtime evidence.
The model consumes fixed-batch `[1, 34]` finite float values and a separate
`[1, 34]` missingness mask. It
contains only standard tensor operations intended for QNN conversion; no
`ai.onnx.ml` tree operators are present.

Regenerate and enforce the numerical fidelity gate:

```powershell
cd apps/windows-control-surface/backend
.\.venv\Scripts\python.exe scripts\export_npu_model.py
```

## Provider truthfulness

The live backend defaults to `SEVENTH_SENSE_ACCELERATOR=auto`. It selects the
QNN path only when all of the following are true:

1. the manifest exists and its SHA-256 matches the ONNX artifact;
2. the manifest fidelity gate passed;
3. ONNX Runtime exposes `QNNExecutionProvider` in the current process;
4. QNN session creation selects QNN rather than silently falling back; and
5. the source model IDs match the active registry models.

Otherwise the existing sklearn CPU backend remains selected and `/api/v1/system/status`
reports the exact reason.

## Required local measurements

Run the same artifact in a native ARM64 environment. The current x64-emulated
Python environment exposes only CPU/Azure providers and cannot prove NPU use.

```powershell
$env:SEVENTH_SENSE_ACCELERATOR = 'qnn'
$env:SEVENTH_SENSE_QNN_BACKEND_PATH = 'QnnHtp.dll'
python scripts\benchmark_accelerated_model.py --provider qnn `
  --warmup 100 --iterations 2000 `
  --output ..\..\..\models\scoring-engine\reports\qnn-local.json
```

Run the CPU comparison with the same process architecture, artifact, input
rows, warm-up count, and iteration count:

```powershell
python scripts\benchmark_accelerated_model.py --provider cpu `
  --warmup 100 --iterations 2000 `
  --output ..\..\..\models\scoring-engine\reports\onnx-cpu-local.json
```

Use QUAD's local-device profiling flow for power, memory, utilization, HTP
cycle counts, and the generated QNN runner. Record device model, power mode,
QAIRT/QNN version, model hash, quantization, warm-up, run count, and
p50/p95/p99 methodology. A hosted AMD/EPYC result must never be shown as
Snapdragon laptop performance.
