"""Unit coverage for physical RB3 scalar event mapping."""

from __future__ import annotations

import sys

import pytest

from models import Rb3TransportMode
from real_rb3_adapter import AdbRb3LiveAdapter, find_adb


def test_find_adb_accepts_explicit_executable() -> None:
    assert find_adb(sys.executable) == sys.executable


def test_device_payload_maps_only_scalar_features() -> None:
    adapter = AdbRb3LiveAdapter(
        serial="test-rb3",
        adb_path=sys.executable,
        device_id="rb3-live-test",
    )
    adapter._transport._session_id = "session-test"
    adapter._transport._session_token = "token-test"

    event = adapter._event_from_payload(
        {
            "ambientBrightness": 0.42,
            "motionLoad": 0.12,
            "presenceDetected": False,
            "personPresentRatio": 0.0,
            "quality": 0.7,
            "slouchScore": 0.31,
            "headForwardScore": 0.22,
            "postureVariability": 0.04,
            "frameCaptured": True,
            "frameDiscarded": True,
        }
    )

    assert event.device_id == "rb3-live-test"
    assert event.session_id == "session-test"
    assert event.session_token == "token-test"
    assert event.transport_mode == Rb3TransportMode.direct_backend
    assert event.ambient_brightness == pytest.approx(0.42)
    assert event.motion_load == pytest.approx(0.12)
    assert event.ambient_lux == 0.0  # schema compatibility; backend suppresses it
    assert event.frame_captured is True
    assert event.frame_discarded is True
    assert event.slouch_score_mean == pytest.approx(0.31)
    assert event.head_forward_score_mean == pytest.approx(0.22)
    assert event.posture_variability == pytest.approx(0.04)


def test_device_payload_clamps_normalized_values() -> None:
    adapter = AdbRb3LiveAdapter(
        serial="test-rb3",
        adb_path=sys.executable,
    )
    event = adapter._event_from_payload(
        {
            "ambientBrightness": 1.5,
            "motionLoad": -0.2,
            "personPresentRatio": 2.0,
            "quality": -1.0,
            "frameCaptured": False,
            "frameDiscarded": False,
        }
    )

    assert event.ambient_brightness == 1.0
    assert event.motion_load == 0.0
    assert event.person_present_ratio == 1.0
    assert event.confidence_score == 0.0
    assert event.sample_coverage == 0.0
    assert event.missingness_ratio == 1.0
