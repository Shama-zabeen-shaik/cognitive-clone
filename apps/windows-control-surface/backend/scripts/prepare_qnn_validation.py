"""Create deterministic QNN inputs and an ONNX CPU golden output."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pandas as pd

from app.core.paths import sample_data_path, scoring_engine_dir
from app.inference.npu_export import prepare_inputs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=scoring_engine_dir() / "deployment" / "npu" / "manifest.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=scoring_engine_dir() / "deployment" / "qnn" / "accuracy",
    )
    parser.add_argument("--cases", type=int, default=64)
    parser.add_argument("--seed", type=int, default=20260805)
    args = parser.parse_args()
    if args.cases < 1:
        raise ValueError("cases must be positive")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    feature_names = manifest["feature_names"]
    source = pd.read_csv(sample_data_path())[feature_names].astype(float)
    rng = np.random.default_rng(args.seed)
    source_rows = rng.integers(0, len(source), size=args.cases)
    frame = source.iloc[source_rows].reset_index(drop=True)
    missing_rates = rng.uniform(0.0, 0.65, size=(args.cases, 1))
    missing = rng.random(frame.shape) < missing_rates
    frame = frame.mask(missing)
    values, missing_mask = prepare_inputs(frame, feature_names)

    model_path = Path(manifest["model_path"])
    if not model_path.is_absolute():
        model_path = args.manifest.parent / model_path
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    expected = np.concatenate(
        [
            session.run(
                None,
                {
                    "features": values[index : index + 1],
                    "missing_mask": missing_mask[index : index + 1],
                },
            )[0]
            for index in range(args.cases)
        ],
        axis=0,
    )

    qnn_root = scoring_engine_dir() / "deployment" / "qnn"
    relative_output = args.output_dir.resolve().relative_to(qnn_root.resolve()).as_posix()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    input_lines = []
    cases = []
    for index in range(args.cases):
        features_path = args.output_dir / f"features_{index:03d}.raw"
        mask_path = args.output_dir / f"missing_mask_{index:03d}.raw"
        values[index : index + 1].tofile(features_path)
        missing_mask[index : index + 1].tofile(mask_path)
        input_lines.append(
            f"features:={relative_output}/{features_path.name} "
            f"missing_mask:={relative_output}/{mask_path.name}"
        )
        cases.append(
            {
                "case": index,
                "source_row": int(source_rows[index]),
                "missing_feature_count": int(missing_mask[index].sum()),
                "features_sha256": _sha256(features_path),
                "missing_mask_sha256": _sha256(mask_path),
                "expected_probabilities": {
                    target: float(expected[index, target_index])
                    for target_index, target in enumerate(manifest["output"]["probabilities"])
                },
            }
        )
    (args.output_dir / "input_list.txt").write_text(
        "\n".join(input_lines) + "\n",
        encoding="utf-8",
    )
    evidence = {
        "seed": args.seed,
        "case_count": args.cases,
        "targets": manifest["output"]["probabilities"],
        "cases": cases,
    }
    (args.output_dir / "expected.json").write_text(
        json.dumps(evidence, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(evidence, indent=2))
    return 0


def _sha256(path: Path) -> str:
    from hashlib import sha256

    return sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
