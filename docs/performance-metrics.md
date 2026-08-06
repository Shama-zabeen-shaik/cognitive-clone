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
- Local SC8380XP Hexagon HTP, QAIRT/QNN 2.32.6, FP16 context binary, 1,000
  measured runs: 3.475 ms average QNN NetRun inference including RPC/runner
  overhead; 0.078 ms average accelerator execution; 0.051 ms accelerator
  execution excluding wait. The CLI path is therefore slower end-to-end than
  the 1.04 ms in-process CPU development baseline even though accelerator
  compute itself is faster. A resident native QNN session is required for a
  fair production end-to-end comparison.

## Throughput

- Local QNN NetRun: 274.69 inferences/second including I/O and miscellaneous
  runner overhead across the 1,000-run profile.

## Power / energy efficiency

- TBD — power draw comparison across execution targets (CPU/GPU/NPU) via
  QUAD `orchestrate_workload`, where measurable.

## Resource utilization

- TBD — CPU/NPU/memory utilization on the Windows control surface under
  sustained multi-device load.

## Methodology

- Portable fixed-batch artifact SHA-256:
  `f68b781754dd2f04cdc94684b65f74702de607607155ff53692dd51da7b872f2`.
- Validated QNN context binary SHA-256:
  `48be916d6bfbcccd30c812700b13c762c3bdec42c0e9bcacddf08717bb6117d8`.
- Development command:
  `python scripts/benchmark_accelerated_model.py --provider cpu --warmup 100 --iterations 2000`.
- Final reports must include requested and selected execution provider,
  process architecture, runtime version, device/power mode, quantization,
  warm-up, run count, p50/p95/p99, throughput, memory, utilization, and energy.
- QUAD hosted-server measurements are labelled hosted and never presented as
  this laptop's performance. See `snapdragon-npu-validation.md`.
