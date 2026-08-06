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

## Verified local SC8380XP run

QAIRT/QNN 2.32.6 generated and executed the promoted context binary on the
local Snapdragon X Elite (`SC8380XP`) Hexagon HTP. The traditional DSP skeleton
session was unavailable, after which QAIRT selected its HTP user-driver path and
completed successfully. This is local NPU evidence, not a hosted-device claim.

The 64-case validation set contains real feature rows with up to 65% injected
missingness. Across 192 output decisions, the HTP result had zero decision flips
at the 0.5 threshold. The worst per-target p95 error was 0.00118 and the worst
single probability error was 0.01277. The separate FP16 hardware gate is max
absolute error <= 0.015, per-target p95 <= 0.002, and zero decision flips.

The basic Qualcomm profiler measured 1,000 runs at 274.69 inferences/second
including QNN NetRun I/O, with 3.475 ms average NetRun inference, 0.078 ms
average accelerator execution, and 0.051 ms accelerator execution excluding
wait. RPC/user-driver overhead dominates this tiny graph. The detailed profile
viewer crashed while parsing its log after inference had completed; those
unparsed details are not used as evidence. Power remains unmeasured.

The artifact hashes, complete accuracy distribution, gates, and methodology are
recorded in `models/scoring-engine/deployment/qnn/manifest.json`.

## Remaining runtime integration

The current x64-emulated Python service exposes only CPU/Azure ONNX Runtime
providers. This does not invalidate the native QNN runner evidence, but it means
the dashboard cannot use the in-process QNN EP. An explicit transitional bridge
is available with `SEVENTH_SENSE_ACCELERATOR=qnn_cli`: it launches the verified
ARM64 QNN runner, validates the context hash, executes on Hexagon, validates the
returned tensor, and falls back to CPU if the active model IDs do not match or
execution fails. Its backend-to-NPU smoke test passed, but process/context startup
made that single call 298.63 ms, so it is integration evidence rather than the
production latency path.

The running FastAPI/dashboard path was also verified end to end with one
explicitly simulated diagnostic window after activating the traceable
QNN-compatible model profile. Runtime diagnostics selected
`qualcomm_qnn_hexagon_cli_bridge`, returned a dashboard state, and measured
338.60 ms including process/context startup. The simulation was stopped
immediately and remains labeled `source_mode=simulated`.

The production path remains a resident ARM64 QNN service or native ONNX Runtime
QNN session. It will remove per-call initialization and preserve the already
measured 0.078 ms accelerator execution advantage.

To start the honest bridge explicitly:

```powershell
$env:SEVENTH_SENSE_ACCELERATOR = 'qnn_cli'
$env:SEVENTH_SENSE_QAIRT_ROOT = 'C:\Qualcomm\AIStack\QAIRT\2.32.6.250402'
python -m app.cli serve --host 0.0.0.0 --port 8420
```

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
