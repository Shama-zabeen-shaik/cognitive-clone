"""Export calibrated logistic models as a QNN-friendly multi-target ONNX graph.

The sklearn registry uses ``CalibratedClassifierCV``. A direct skl2onnx
conversion is not numerically faithful for the fitted isotonic calibrators,
and tree-ensemble operators are a poor fit for the Hexagon NPU. This module
therefore emits the fitted math explicitly using only standard tensor ops:

* missing-mask-aware median imputation;
* fold-specific standardisation and linear decision functions;
* isotonic calibration represented exactly as a ReLU spline; and
* averaging across calibration folds and concatenating all target outputs.

The graph accepts finite feature values plus a separate missingness mask. Raw
NaNs never cross the runtime boundary, which also makes quantisation and QNN
conversion deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class NpuTargetModel:
    target: str
    model_id: str
    run_id: str
    algorithm: str
    artifact_path: str
    model: Any
    substitutes_active_model_id: str | None = None


def _float_initializer(name: str, value):
    import onnx

    return onnx.numpy_helper.from_array(np.asarray(value, dtype=np.float32), name=name)


def _add_monotonic_ramp_spline(
    nodes, initializers, *, score_name: str, calibrator, prefix: str
) -> str:
    """Represent isotonic interpolation as positive, clipped ramps.

    A slope-delta/ReLU representation is exact in float32 but accumulates
    cancellation error after HTP lowers it to float16. Isotonic values are
    non-decreasing, so summing non-negative interval ramps is mathematically
    equivalent and substantially more stable on Hexagon.
    """

    thresholds = np.asarray(calibrator.X_thresholds_, dtype=np.float32)
    values = np.asarray(calibrator.y_thresholds_, dtype=np.float32)
    if thresholds.ndim != 1 or len(thresholds) < 2 or len(thresholds) != len(values):
        raise ValueError(f"{prefix}: invalid isotonic calibration thresholds")
    widths = np.diff(thresholds)
    if np.any(widths <= 0):
        raise ValueError(f"{prefix}: isotonic thresholds must be strictly increasing")
    value_deltas = np.diff(values)
    if np.any(value_deltas < 0):
        raise ValueError(f"{prefix}: isotonic values must be non-decreasing")

    zero = f"{prefix}_zero"
    one = f"{prefix}_one"
    base = f"{prefix}_base_value"
    initializers.extend(
        [
            _float_initializer(zero, np.float32(0.0)),
            _float_initializer(one, np.float32(1.0)),
            _float_initializer(base, values[0]),
        ]
    )
    output = base

    for index, (width, value_delta) in enumerate(zip(widths, value_deltas, strict=True)):
        if value_delta == 0:
            continue
        knot = f"{prefix}_knot_{index}"
        interval_width = f"{prefix}_width_{index}"
        interval_delta = f"{prefix}_value_delta_{index}"
        initializers.extend(
            [
                _float_initializer(knot, thresholds[index]),
                _float_initializer(interval_width, width),
                _float_initializer(interval_delta, value_delta),
            ]
        )
        shifted = f"{prefix}_shifted_{index}"
        progress = f"{prefix}_progress_{index}"
        clipped_progress = f"{prefix}_clipped_progress_{index}"
        contribution = f"{prefix}_contribution_{index}"
        next_output = f"{prefix}_sum_{index}"
        nodes.append(_node("Sub", [score_name, knot], [shifted], f"{prefix}_shift_{index}"))
        nodes.append(_node("Div", [shifted, interval_width], [progress], f"{prefix}_scale_{index}"))
        nodes.append(
            _node(
                "Clip",
                [progress, zero, one],
                [clipped_progress],
                f"{prefix}_clip_{index}",
            )
        )
        nodes.append(
            _node(
                "Mul",
                [clipped_progress, interval_delta],
                [contribution],
                f"{prefix}_weight_{index}",
            )
        )
        nodes.append(_node("Add", [output, contribution], [next_output], f"{prefix}_add_{index}"))
        output = next_output
    return output


def _node(op_type: str, inputs: list[str], outputs: list[str], name: str, **attributes):
    import onnx

    return onnx.helper.make_node(op_type, inputs, outputs, name=name, **attributes)


def build_multi_target_onnx(
    target_models: list[NpuTargetModel],
    feature_names: list[str],
    output_path: Path,
    *,
    opset: int = 12,
    batch_size: int | None = 1,
) -> str:
    """Build and save a finite-input, missing-mask-aware ONNX model.

    A fixed batch of one is the deployment default because QNN/HTP conversion
    and the live scorer both operate on one feature window at a time. Passing
    ``None`` keeps a dynamic batch for analysis-only tooling.
    """

    import onnx
    from onnx import TensorProto, helper

    if not target_models:
        raise ValueError("At least one target model is required")
    feature_count = len(feature_names)
    if feature_count == 0:
        raise ValueError("Feature list must not be empty")
    if batch_size is not None and batch_size < 1:
        raise ValueError("batch_size must be positive or None")

    nodes = []
    initializers = []
    target_outputs: list[str] = []
    for target_index, target_model in enumerate(target_models):
        fitted = target_model.model
        fitted_names = list(getattr(fitted, "feature_names_in_", []))
        if fitted_names != feature_names:
            raise ValueError(f"{target_model.target}: feature order does not match the deployment contract")

        fold_outputs: list[str] = []
        calibrated_folds = list(getattr(fitted, "calibrated_classifiers_", []))
        if not calibrated_folds:
            raise ValueError(f"{target_model.target}: expected fitted CalibratedClassifierCV folds")
        for fold_index, calibrated in enumerate(calibrated_folds):
            prefix = f"t{target_index}_f{fold_index}"
            pipeline = calibrated.estimator
            imputer = pipeline.named_steps["imputer"]
            scaler = pipeline.named_steps["scaler"]
            estimator = pipeline.named_steps["estimator"]
            if estimator.__class__.__name__ != "LogisticRegression":
                raise ValueError(
                    f"{target_model.target}: {estimator.__class__.__name__} is not QNN-compatible in this exporter"
                )
            calibrators = list(calibrated.calibrators)
            if len(calibrators) != 1 or calibrators[0].__class__.__name__ != "IsotonicRegression":
                raise ValueError(f"{target_model.target}: expected one fitted isotonic calibrator per fold")

            one = f"{prefix}_one"
            median = f"{prefix}_median"
            mean = f"{prefix}_mean"
            scale = f"{prefix}_scale"
            weights = f"{prefix}_weights"
            bias = f"{prefix}_bias"
            initializers.extend(
                [
                    _float_initializer(one, np.ones((1, feature_count), dtype=np.float32)),
                    _float_initializer(median, np.asarray(imputer.statistics_).reshape(1, -1)),
                    _float_initializer(mean, np.asarray(scaler.mean_).reshape(1, -1)),
                    _float_initializer(scale, np.asarray(scaler.scale_).reshape(1, -1)),
                    _float_initializer(weights, np.asarray(estimator.coef_, dtype=np.float32).reshape(-1, 1)),
                    _float_initializer(bias, np.asarray(estimator.intercept_, dtype=np.float32).reshape(1)),
                ]
            )
            observed_mask = f"{prefix}_observed_mask"
            observed_values = f"{prefix}_observed_values"
            missing_values = f"{prefix}_missing_values"
            imputed_values = f"{prefix}_imputed"
            centered = f"{prefix}_centered"
            normalized = f"{prefix}_normalized"
            matmul = f"{prefix}_matmul"
            score = f"{prefix}_score"
            nodes.extend(
                [
                    _node("Sub", [one, "missing_mask"], [observed_mask], f"{prefix}_invert_mask"),
                    _node("Mul", ["features", observed_mask], [observed_values], f"{prefix}_keep_observed"),
                    _node("Mul", ["missing_mask", median], [missing_values], f"{prefix}_fill_missing"),
                    _node("Add", [observed_values, missing_values], [imputed_values], f"{prefix}_impute"),
                    _node("Sub", [imputed_values, mean], [centered], f"{prefix}_center"),
                    _node("Div", [centered, scale], [normalized], f"{prefix}_standardize"),
                    _node("MatMul", [normalized, weights], [matmul], f"{prefix}_linear"),
                    _node("Add", [matmul, bias], [score], f"{prefix}_decision"),
                ]
            )
            fold_outputs.append(
                _add_monotonic_ramp_spline(
                    nodes,
                    initializers,
                    score_name=score,
                    calibrator=calibrators[0],
                    prefix=f"{prefix}_isotonic",
                )
            )

        accumulated = fold_outputs[0]
        for fold_index, fold_output in enumerate(fold_outputs[1:], start=1):
            next_sum = f"t{target_index}_fold_sum_{fold_index}"
            nodes.append(_node("Add", [accumulated, fold_output], [next_sum], next_sum))
            accumulated = next_sum
        average_scale = f"t{target_index}_average_scale"
        averaged = f"target_{target_index}_average"
        probability = f"target_{target_index}_probability"
        probability_min = f"target_{target_index}_probability_min"
        probability_max = f"target_{target_index}_probability_max"
        initializers.extend(
            [
                _float_initializer(average_scale, np.float32(1.0 / len(fold_outputs))),
                _float_initializer(probability_min, np.float32(0.0)),
                _float_initializer(probability_max, np.float32(1.0)),
            ]
        )
        nodes.append(_node("Mul", [accumulated, average_scale], [averaged], f"t{target_index}_average_folds"))
        nodes.append(
            _node(
                "Clip",
                [averaged, probability_min, probability_max],
                [probability],
                f"t{target_index}_probability_clip",
            )
        )
        target_outputs.append(probability)

    nodes.append(_node("Concat", target_outputs, ["probabilities"], "combine_targets", axis=1))
    batch_dimension = batch_size if batch_size is not None else None
    graph = helper.make_graph(
        nodes,
        "seventh_sense_qnn_multi_target",
        [
            helper.make_tensor_value_info("features", TensorProto.FLOAT, [batch_dimension, feature_count]),
            helper.make_tensor_value_info("missing_mask", TensorProto.FLOAT, [batch_dimension, feature_count]),
        ],
        [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [batch_dimension, len(target_models)])],
        initializer=initializers,
    )
    model = helper.make_model(
        graph,
        producer_name="seventh-sense",
        producer_version="1.0",
        opset_imports=[helper.make_opsetid("", opset)],
    )
    # QAIRT 2.32 ships ONNX 1.12 tooling (IR v8). The graph uses no newer IR
    # features, so pinning avoids a misleading local checker warning.
    model.ir_version = min(model.ir_version, 8)
    onnx.checker.check_model(model)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(model, output_path)
    return sha256(output_path.read_bytes()).hexdigest()


def prepare_inputs(frame, feature_names: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Turn a raw feature frame into finite float values plus a 0/1 mask."""

    values = frame[feature_names].to_numpy(dtype=np.float32, copy=True)
    missing_mask = np.isnan(values).astype(np.float32)
    values[missing_mask.astype(bool)] = 0.0
    return values, missing_mask
