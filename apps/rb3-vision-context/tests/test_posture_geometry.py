import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "device"))

from posture_geometry import extract_keypoints, posture_scores


def _pose(shoulder_shift=0.0):
    labels = {
        0: (50, 20),
        3: (43, 22),
        4: (57, 22),
        5: (40 + shoulder_shift, 40),
        6: (60 + shoulder_shift, 40),
        11: (42, 80),
        12: (58, 80),
    }
    return {"poses": [{"keypoints": [{"id": key, "x": x, "y": y, "score": 0.9} for key, (x, y) in labels.items()]}]}


def test_upright_pose_reduces_to_scalars_only():
    points = extract_keypoints(_pose())
    slouch, head, confidence = posture_scores(points)
    assert set(points) >= {"nose", "left shoulder", "right shoulder", "left hip", "right hip"}
    assert slouch < 0.05
    assert 0 <= head <= 1
    assert confidence == 0.9


def test_shifted_shoulders_raise_posture_deviation():
    upright = posture_scores(extract_keypoints(_pose()))[0]
    shifted = posture_scores(extract_keypoints(_pose(shoulder_shift=12)))[0]
    assert shifted > upright
