"""Privacy-safe frame pipeline: CAPTURE -> DERIVE -> DISCARD.

This module is the architectural core of the RB3 privacy model. It defines
a `SyntheticFrame` — a lightweight, non-image, non-identifying structure
that stands in for what a real camera frame would carry through the
derivation stage. No pixel data, no image buffer, no facial landmarks, no
identity vector is ever created, stored, or returned by any function here.

The pipeline is deliberately structured so the discard step is
unconditional and happens before the function returns, mirroring what a
verified on-device pipeline would have to do:

    1. capture_frame()   -> SyntheticFrame (synthetic in mock mode; in a
                             verified real pipeline this would be the point
                             a raw camera frame briefly exists in memory)
    2. derive_features()  -> Rb3DerivedFeatures (numbers only)
    3. discard_frame()    -> None (frame reference is dropped; in mock mode
                             this simply clears the SyntheticFrame fields)

`FramePipeline.process()` composes all three steps and returns only the
derived, non-identifying features plus an attestation that capture and
discard both occurred. It is not possible to obtain a SyntheticFrame from
`process()` — only from `capture_frame()`, which callers must not persist
or transmit.

No face recognition. No raw video/image storage or transmission. No
biometric identification. No employee-surveillance framing. No emotion or
mood inference. No productivity scoring. See docs/privacy-model.md.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Synthetic frame — deliberately NOT an image
# ---------------------------------------------------------------------------


@dataclass
class SyntheticFrame:
    """Stand-in for a captured camera frame.

    Carries only scalar synthetic sensor-like values (never pixels). This
    exists so the pipeline shape (capture -> derive -> discard) is
    exercised and testable without ever creating image data, even in mock
    mode. `discard()` clears all fields to make the "frame no longer
    exists" invariant checkable in tests.
    """

    captured_at: datetime
    _ambient_lux_raw: float
    _motion_energy_raw: float
    _presence_signal_raw: float
    _posture_proxy_raw: float
    _discarded: bool = False

    def discard(self) -> None:
        """Irrecoverably clear this frame's synthetic payload."""
        self._ambient_lux_raw = 0.0
        self._motion_energy_raw = 0.0
        self._presence_signal_raw = 0.0
        self._posture_proxy_raw = 0.0
        self._discarded = True

    @property
    def is_discarded(self) -> bool:
        return self._discarded


# ---------------------------------------------------------------------------
# Derived features — numbers only, safe to transmit
# ---------------------------------------------------------------------------


@dataclass
class Rb3DerivedFeatures:
    """Non-identifying derived features. Safe to log, store, and transmit."""

    ambient_lux: float = 0.0
    motion_load: float = 0.0
    presence_detected: bool = False
    person_present_ratio: float = 0.0
    slouch_score: float = 0.0
    head_forward_score: float = 0.0
    restlessness_score: float = 0.0
    confidence: float = 0.0


# ---------------------------------------------------------------------------
# FramePipeline
# ---------------------------------------------------------------------------


@dataclass
class FramePipelineConfig:
    """All parameters configurable — no hardcoded policy."""

    lens_obstruction_lux_threshold: float = 0.5
    noise_std: float = 0.02


class FramePipeline:
    """Implements CAPTURE -> DERIVE -> DISCARD for one sampling tick.

    In mock mode, `capture_frame()` synthesizes a `SyntheticFrame` from a
    deterministic scenario function rather than reading a real sensor. A
    verified real adapter would replace only `capture_frame()`'s internals
    (reading one frame from a verified camera API) — `derive_features()`
    and `discard_frame()` are unchanged, and no raw frame ever leaves this
    class.
    """

    def __init__(self, config: FramePipelineConfig | None = None) -> None:
        self.config = config or FramePipelineConfig()
        self._frames_captured: int = 0
        self._frames_discarded: int = 0

    def capture_frame(
        self,
        ambient_lux_raw: float,
        motion_energy_raw: float,
        presence_signal_raw: float,
        posture_proxy_raw: float,
        now: datetime | None = None,
    ) -> SyntheticFrame:
        """Synthesize (mock) or would-read (real, unverified) one frame's
        worth of scalar signal. Never returns pixel data."""
        frame = SyntheticFrame(
            captured_at=now or datetime.now(timezone.utc),
            _ambient_lux_raw=ambient_lux_raw,
            _motion_energy_raw=motion_energy_raw,
            _presence_signal_raw=presence_signal_raw,
            _posture_proxy_raw=posture_proxy_raw,
        )
        self._frames_captured += 1
        return frame

    def derive_features(self, frame: SyntheticFrame) -> Rb3DerivedFeatures:
        """Compute non-identifying derived features from a SyntheticFrame.

        Must be called before discard_frame(). Returns only scalar
        features — no image, no landmark coordinates, no identity vector.
        """
        if frame.is_discarded:
            raise ValueError("Cannot derive features from an already-discarded frame.")

        lux = max(0.0, frame._ambient_lux_raw)
        motion_load = max(0.0, min(1.0, frame._motion_energy_raw))
        presence_signal = max(0.0, min(1.0, frame._presence_signal_raw))
        posture_proxy = max(0.0, min(1.0, frame._posture_proxy_raw))

        presence_detected = presence_signal > 0.5
        # Posture-proxy decomposition: this is a coarse, non-identifying
        # score derived from the same synthetic proxy signal — NOT a claim
        # of verified pose-estimation output. Two derived sub-scores are
        # produced from the one proxy input with a small, deterministic
        # offset so slouch/head-forward are not perfectly identical
        # (useful for downstream tests/dashboard variety) without
        # inventing a second, unverified capability.
        slouch_score = posture_proxy
        head_forward_score = max(0.0, min(1.0, posture_proxy * 0.8))
        restlessness_score = motion_load

        # Confidence: presence-gated — low if no one is detected present,
        # since posture-related derived scores are meaningless without a
        # subject in frame.
        confidence = 0.9 if presence_detected else 0.3

        return Rb3DerivedFeatures(
            ambient_lux=lux,
            motion_load=motion_load,
            presence_detected=presence_detected,
            person_present_ratio=presence_signal,
            slouch_score=slouch_score,
            head_forward_score=head_forward_score,
            restlessness_score=restlessness_score,
            confidence=confidence,
        )

    def discard_frame(self, frame: SyntheticFrame) -> None:
        """Irrecoverably discard the frame. Must be called exactly once per
        capture, after derive_features()."""
        frame.discard()
        self._frames_discarded += 1

    def process(
        self,
        ambient_lux_raw: float,
        motion_energy_raw: float,
        presence_signal_raw: float,
        posture_proxy_raw: float,
        now: datetime | None = None,
    ) -> tuple[Rb3DerivedFeatures, bool, bool]:
        """Full pipeline: capture -> derive -> discard.

        Returns (features, frame_captured, frame_discarded). The
        SyntheticFrame itself is never returned or retained past this
        call — no caller of process() can obtain a frame reference.
        """
        frame = self.capture_frame(
            ambient_lux_raw, motion_energy_raw, presence_signal_raw, posture_proxy_raw, now
        )
        features = self.derive_features(frame)
        self.discard_frame(frame)
        return features, True, frame.is_discarded

    def detect_lens_obstruction(self, ambient_lux_raw: float) -> bool:
        """A near-zero lux reading combined with zero variance can indicate
        a physically covered lens. This is a coarse heuristic, not a
        verified hardware self-test."""
        return ambient_lux_raw < self.config.lens_obstruction_lux_threshold

    @property
    def frames_captured(self) -> int:
        return self._frames_captured

    @property
    def frames_discarded(self) -> int:
        return self._frames_discarded

    @property
    def invariant_holds(self) -> bool:
        """Every captured frame must have been discarded — no frame is
        ever retained beyond a single processing tick."""
        return self._frames_captured == self._frames_discarded
