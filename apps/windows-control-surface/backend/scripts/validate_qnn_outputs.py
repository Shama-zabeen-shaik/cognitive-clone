"""Compare local qnn-net-run outputs with ONNX CPU golden probabilities."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from app.core.paths import scoring_engine_dir


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--evidence",
        type=Path,
        default=scoring_engine_dir() / "deployment" / "qnn" / "accuracy" / "expected.json",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=scoring_engine_dir() / "deployment" / "qnn" / "accuracy" / "output",
    )
    parser.add_argument("--max-abs-error", type=float, default=0.015)
    parser.add_argument("--max-p95-error", type=float, default=0.002)
    parser.add_argument("--max-decision-flips", type=int, default=0)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    targets = evidence["targets"]
    expected = np.asarray(
        [
            [case["expected_probabilities"][target] for target in targets]
            for case in evidence["cases"]
        ],
        dtype=np.float64,
    )
    actual_rows = []
    for index in range(evidence["case_count"]):
        output_path = args.outputs / f"Result_{index}" / "probabilities.raw"
        output = np.fromfile(output_path, dtype=np.float32)
        if output.shape != (len(targets),):
            raise RuntimeError(f"{output_path}: expected {len(targets)} values, got {output.shape}")
        actual_rows.append(output)
    actual = np.asarray(actual_rows, dtype=np.float64)
    errors = np.abs(expected - actual)
    target_metrics = {
        target: {
            "mae": float(errors[:, index].mean()),
            "p95": float(np.quantile(errors[:, index], 0.95)),
            "p99": float(np.quantile(errors[:, index], 0.99)),
            "max_abs": float(errors[:, index].max()),
        }
        for index, target in enumerate(targets)
    }
    worst = float(errors.max())
    decision_flips = int(np.sum((expected >= 0.5) != (actual >= 0.5)))
    worst_p95 = max(metrics["p95"] for metrics in target_metrics.values())
    passed = (
        worst <= args.max_abs_error
        and worst_p95 <= args.max_p95_error
        and decision_flips <= args.max_decision_flips
    )
    report = {
        "case_count": evidence["case_count"],
        "target_metrics": target_metrics,
        "worst_case": {
            "case": int(np.unravel_index(errors.argmax(), errors.shape)[0]),
            "target": targets[int(np.unravel_index(errors.argmax(), errors.shape)[1])],
            "max_abs": worst,
        },
        "decision_threshold": 0.5,
        "decision_flips": decision_flips,
        "gate": {
            "max_abs_error": args.max_abs_error,
            "max_p95_error": args.max_p95_error,
            "max_decision_flips": args.max_decision_flips,
            "passed": passed,
        },
    }
    rendered = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if report["gate"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
