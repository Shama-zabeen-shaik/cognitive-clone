# Performance Metrics

Metrics are recorded only with their execution environment and methodology.
Ties directly to the **Technical Implementation (40 pts)** judging category —
see [`judging-rubric-mapping.md`](judging-rubric-mapping.md).

## Latency

- TBD — end-to-end latency from signal arrival to intervention dispatch.
- Development baseline (not native ARM64): portable multi-target ONNX,
  x64-emulated Python 3.11, ONNX Runtime 1.20.1 CPU EP, 100 warm-up +
  2,000 measured fixed-batch single-row runs: p50 0.89 ms, p95 1.65 ms,
  p99 2.05 ms, mean 1.04 ms, 956.9 inferences/second. This is not NPU
  evidence and is not the final native ARM64 CPU comparison.
- TBD — native ARM64 CPU versus local Hexagon QNN latency using the same
  model hash, inputs, warm-up, and iteration count.

## Throughput

- TBD — sustained signal ingestion rate across all connected devices.

## Power / energy efficiency

- TBD — power draw comparison across execution targets (CPU/GPU/NPU) via
  QUAD `orchestrate_workload`, where measurable.

## Resource utilization

- TBD — CPU/NPU/memory utilization on the Windows control surface under
  sustained multi-device load.

## Methodology

- Portable fixed-batch artifact SHA-256:
  `d673a5af1dfc1663bc42bb41eb771e6fe124b69cf948be4ad90b3a98f9a48343`.
- Development command:
  `python scripts/benchmark_accelerated_model.py --provider cpu --warmup 100 --iterations 2000`.
- Final reports must include requested and selected execution provider,
  process architecture, runtime version, device/power mode, quantization,
  warm-up, run count, p50/p95/p99, throughput, memory, utilization, and energy.
- QUAD hosted-server measurements are labelled hosted and never presented as
  this laptop's performance. See `snapdragon-npu-validation.md`.
