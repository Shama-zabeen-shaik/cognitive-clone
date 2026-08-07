"""Privacy-safe posture geometry reduced from on-device HRNet keypoints.

Coordinates are accepted only as transient function inputs and are never
returned, logged, persisted, or transmitted. Outputs are coarse 0..1 posture
deviation proxies, not ergonomic or medical assessments.
"""

from __future__ import annotations

import math
from typing import Any

LABELS = {
    0: "nose",
    1: "left eye",
    2: "right eye",
    3: "left ear",
    4: "right ear",
    5: "left shoulder",
    6: "right shoulder",
    7: "left elbow",
    8: "right elbow",
    9: "left wrist",
    10: "right wrist",
    11: "left hip",
    12: "right hip",
    13: "left knee",
    14: "right knee",
    15: "left ankle",
    16: "right ankle",
}

Point = tuple[float, float, float]


def extract_keypoints(value: Any) -> dict[str, Point]:
    """Find labeled x/y/confidence dictionaries in common QTI JSON shapes."""
    points: dict[str, Point] = {}

    def walk(item: Any, inherited_label: str | None = None) -> None:
        if isinstance(item, dict):
            label = _label_from(item) or inherited_label
            coordinate = item
            for key in ("point", "coordinate", "coordinates", "position"):
                nested = item.get(key)
                if isinstance(nested, dict):
                    coordinate = nested
                    break
            if label and "x" in coordinate and "y" in coordinate:
                try:
                    x = float(coordinate["x"])
                    y = float(coordinate["y"])
                    confidence = _confidence_from(item, coordinate)
                    if math.isfinite(x) and math.isfinite(y) and math.isfinite(confidence):
                        normalized = label.lower().replace("_", " ").strip()
                        existing = points.get(normalized)
                        if existing is None or confidence > existing[2]:
                            points[normalized] = (x, y, _bounded(confidence))
                except (TypeError, ValueError):
                    pass
            for key, nested in item.items():
                child_label = label
                if str(key).isdigit():
                    child_label = LABELS.get(int(key), child_label)
                walk(nested, child_label)
        elif isinstance(item, list):
            for index, nested in enumerate(item):
                walk(nested, LABELS.get(index, inherited_label))

    walk(value)
    return points


def posture_scores(points: dict[str, Point]) -> tuple[float, float, float]:
    """Return slouch, head-position and confidence scalar proxies."""
    required = ("left shoulder", "right shoulder", "left hip", "right hip")
    if not all(name in points and points[name][2] >= 0.1 for name in required):
        return 0.0, 0.0, 0.0

    left_shoulder, right_shoulder, left_hip, right_hip = (points[name] for name in required)
    shoulder_mid = _midpoint(left_shoulder, right_shoulder)
    hip_mid = _midpoint(left_hip, right_hip)
    torso_length = _distance(shoulder_mid, hip_mid)
    shoulder_width = _distance(left_shoulder, right_shoulder)
    if torso_length <= 1e-6 or shoulder_width <= 1e-6:
        return 0.0, 0.0, 0.0

    torso_tilt = abs(shoulder_mid[0] - hip_mid[0]) / torso_length
    shoulder_slope = abs(left_shoulder[1] - right_shoulder[1]) / shoulder_width
    slouch = _bounded(0.65 * (torso_tilt / 0.35) + 0.35 * (shoulder_slope / 0.25))

    head = _head_point(points)
    head_score = 0.0
    head_confidence = 0.0
    if head is not None:
        lateral_offset = abs(head[0] - shoulder_mid[0]) / torso_length
        vertical_gap = abs(head[1] - shoulder_mid[1])
        compression = _bounded((0.4 * torso_length - vertical_gap) / (0.4 * torso_length))
        head_score = _bounded(0.65 * (lateral_offset / 0.3) + 0.35 * compression)
        head_confidence = head[2]

    base_confidence = sum(points[name][2] for name in required) / len(required)
    confidence = base_confidence if head is None else min(base_confidence, head_confidence)
    return slouch, head_score, _bounded(confidence)


def _label_from(item: dict[str, Any]) -> str | None:
    for key in ("label", "name", "keypoint", "class_name", "class"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value
    for key in ("id", "index", "class_id"):
        value = item.get(key)
        try:
            index = int(value)
        except (TypeError, ValueError):
            continue
        if index in LABELS:
            return LABELS[index]
    return None


def _confidence_from(*items: dict[str, Any]) -> float:
    for item in items:
        for key in ("confidence", "score", "probability"):
            if key in item:
                try:
                    value = float(item[key])
                    return value / 100.0 if value > 1.0 else value
                except (TypeError, ValueError):
                    pass
    return 1.0


def _head_point(points: dict[str, Point]) -> Point | None:
    ears = [points[name] for name in ("left ear", "right ear") if name in points and points[name][2] >= 0.1]
    if len(ears) == 2:
        return _midpoint(ears[0], ears[1])
    return points.get("nose")


def _midpoint(a: Point, b: Point) -> Point:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, min(a[2], b[2]))


def _distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _bounded(value: float) -> float:
    return max(0.0, min(1.0, value))
