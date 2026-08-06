"""Haptic renderer and simulator for watch recovery interventions.

Implements a deterministic HapticRenderer interface and a HapticSimulator
that produces a pulse timeline without requiring real hardware.

The simulator:
- Shows the exact pulse timeline in logs and dashboard
- Labels all output as "simulated"
- Does NOT claim the physical watch vibrated
- Supports all 7 recovery modes

No real haptic API is invoked. Real hardware bindings must be added only
after the haptic actuator capability is verified on the WRD6100.
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Optional

try:
    from .models import BreathingPattern, WatchInterventionType
except ImportError:
    from models import BreathingPattern, WatchInterventionType  # type: ignore[no-redef]

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Haptic pulse types
# ---------------------------------------------------------------------------


class HapticPulseType(str, Enum):
    SHORT = "short"       # ~100ms
    MEDIUM = "medium"     # ~300ms
    LONG = "long"         # ~600ms
    DOUBLE = "double"     # two short pulses
    TRIPLE = "triple"     # three short pulses
    GENTLE = "gentle"     # soft, low-intensity
    CONFIRMATION = "confirmation"  # single gentle pulse


@dataclass
class HapticPulse:
    """A single haptic pulse event in the timeline."""
    offset_ms: int          # ms from intervention start
    pulse_type: HapticPulseType
    intensity: float        # 0.0–1.0
    label: str = ""         # human-readable phase label (e.g. "inhale")
    simulated: bool = True  # always True until real hardware is verified


@dataclass
class HapticTimeline:
    """Complete haptic timeline for an intervention."""
    intervention_type: WatchInterventionType
    total_duration_ms: int
    pulses: list[HapticPulse] = field(default_factory=list)
    simulated: bool = True
    source_mode: str = "simulated"


# ---------------------------------------------------------------------------
# Abstract interface
# ---------------------------------------------------------------------------


class HapticRenderer(ABC):
    """Abstract haptic renderer interface."""

    @abstractmethod
    async def render(
        self,
        timeline: HapticTimeline,
        on_phase: Callable[[str, int], None] | None = None,
    ) -> bool:
        """Render a haptic timeline. Returns True on completion."""

    @abstractmethod
    def cancel(self) -> None:
        """Cancel the current rendering immediately."""

    @property
    @abstractmethod
    def is_rendering(self) -> bool:
        """True if a rendering is in progress."""


# ---------------------------------------------------------------------------
# Timeline builders
# ---------------------------------------------------------------------------


def build_guided_breathing_timeline(
    pattern: BreathingPattern,
    intensity: float = 0.5,
) -> HapticTimeline:
    """Build a haptic timeline for GUIDED_BREATHING.

    Default pattern: inhale 4s, exhale 6s (no breath hold by default).
    Each phase uses a distinguishable haptic pattern.
    """
    pulses: list[HapticPulse] = []
    offset_ms = 0
    cycle_ms = int(
        (pattern.inhale_seconds + pattern.hold_seconds + pattern.exhale_seconds + pattern.rest_seconds)
        * 1000
    )

    for cycle in range(pattern.cycles):
        base = cycle * cycle_ms

        # Inhale: gentle rising pulse at start
        pulses.append(HapticPulse(
            offset_ms=base,
            pulse_type=HapticPulseType.GENTLE,
            intensity=intensity * 0.6,
            label=f"cycle_{cycle+1}_inhale",
        ))
        # Inhale midpoint: medium pulse
        pulses.append(HapticPulse(
            offset_ms=base + int(pattern.inhale_seconds * 500),
            pulse_type=HapticPulseType.MEDIUM,
            intensity=intensity * 0.7,
            label=f"cycle_{cycle+1}_inhale_peak",
        ))

        # Hold (only if enabled and > 0)
        if pattern.allow_breath_hold and pattern.hold_seconds > 0:
            hold_start = base + int(pattern.inhale_seconds * 1000)
            pulses.append(HapticPulse(
                offset_ms=hold_start,
                pulse_type=HapticPulseType.SHORT,
                intensity=intensity * 0.4,
                label=f"cycle_{cycle+1}_hold",
            ))

        # Exhale: long gentle pulse
        exhale_start = base + int((pattern.inhale_seconds + pattern.hold_seconds) * 1000)
        pulses.append(HapticPulse(
            offset_ms=exhale_start,
            pulse_type=HapticPulseType.LONG,
            intensity=intensity * 0.5,
            label=f"cycle_{cycle+1}_exhale",
        ))

    total_ms = pattern.cycles * cycle_ms
    return HapticTimeline(
        intervention_type=WatchInterventionType.guided_breathing,
        total_duration_ms=total_ms,
        pulses=pulses,
    )


def build_movement_reset_timeline(intensity: float = 0.5) -> HapticTimeline:
    """Subtle haptic cue to prompt standing/stretching."""
    return HapticTimeline(
        intervention_type=WatchInterventionType.movement_reset,
        total_duration_ms=3000,
        pulses=[
            HapticPulse(offset_ms=0, pulse_type=HapticPulseType.DOUBLE, intensity=intensity * 0.6, label="movement_cue"),
            HapticPulse(offset_ms=1500, pulse_type=HapticPulseType.GENTLE, intensity=intensity * 0.4, label="movement_reminder"),
        ],
    )


def build_grounding_reset_timeline(intensity: float = 0.4) -> HapticTimeline:
    """Short, non-alarming haptic sequence for grounding."""
    return HapticTimeline(
        intervention_type=WatchInterventionType.grounding_reset,
        total_duration_ms=5000,
        pulses=[
            HapticPulse(offset_ms=0, pulse_type=HapticPulseType.GENTLE, intensity=intensity, label="grounding_1"),
            HapticPulse(offset_ms=1000, pulse_type=HapticPulseType.GENTLE, intensity=intensity, label="grounding_2"),
            HapticPulse(offset_ms=2000, pulse_type=HapticPulseType.GENTLE, intensity=intensity, label="grounding_3"),
        ],
    )


def build_quiet_checkin_timeline(intensity: float = 0.3) -> HapticTimeline:
    """Single discreet haptic cue for quiet check-in."""
    return HapticTimeline(
        intervention_type=WatchInterventionType.quiet_check_in,
        total_duration_ms=500,
        pulses=[
            HapticPulse(offset_ms=0, pulse_type=HapticPulseType.SHORT, intensity=intensity, label="checkin_cue"),
        ],
    )


def build_recovery_complete_timeline(intensity: float = 0.3) -> HapticTimeline:
    """One subtle confirmation pattern — no celebratory repeated vibration."""
    return HapticTimeline(
        intervention_type=WatchInterventionType.recovery_complete,
        total_duration_ms=800,
        pulses=[
            HapticPulse(offset_ms=0, pulse_type=HapticPulseType.CONFIRMATION, intensity=intensity, label="recovery_complete"),
        ],
    )


def build_box_breathing_timeline(
    phase_seconds: float = 4.0,
    cycles: int = 4,
    intensity: float = 0.5,
    allow_breath_hold: bool = False,
) -> HapticTimeline:
    """Box breathing: equal inhale/hold/exhale/rest phases."""
    pulses: list[HapticPulse] = []
    phase_ms = int(phase_seconds * 1000)
    phases = ["inhale", "hold", "exhale", "rest"] if allow_breath_hold else ["inhale", "exhale", "rest", "rest"]
    cycle_ms = phase_ms * 4

    for cycle in range(cycles):
        base = cycle * cycle_ms
        for i, phase in enumerate(phases):
            pulses.append(HapticPulse(
                offset_ms=base + i * phase_ms,
                pulse_type=HapticPulseType.SHORT if phase in ("hold", "rest") else HapticPulseType.MEDIUM,
                intensity=intensity * (0.7 if phase == "inhale" else 0.4),
                label=f"cycle_{cycle+1}_{phase}",
            ))

    return HapticTimeline(
        intervention_type=WatchInterventionType.box_breathing,
        total_duration_ms=cycles * cycle_ms,
        pulses=pulses,
    )


def build_timeline_for_intervention(
    intervention_type: WatchInterventionType,
    intensity: float = 0.5,
    breathing_pattern: BreathingPattern | None = None,
) -> HapticTimeline:
    """Factory: build the appropriate timeline for an intervention type."""
    if intervention_type == WatchInterventionType.guided_breathing:
        pattern = breathing_pattern or BreathingPattern()
        return build_guided_breathing_timeline(pattern, intensity)
    elif intervention_type == WatchInterventionType.box_breathing:
        return build_box_breathing_timeline(intensity=intensity)
    elif intervention_type == WatchInterventionType.movement_reset:
        return build_movement_reset_timeline(intensity)
    elif intervention_type == WatchInterventionType.grounding_reset:
        return build_grounding_reset_timeline(intensity)
    elif intervention_type == WatchInterventionType.quiet_check_in:
        return build_quiet_checkin_timeline(intensity)
    elif intervention_type == WatchInterventionType.recovery_complete:
        return build_recovery_complete_timeline(intensity)
    elif intervention_type == WatchInterventionType.manual_recovery:
        # Manual recovery uses guided breathing by default
        pattern = breathing_pattern or BreathingPattern()
        return build_guided_breathing_timeline(pattern, intensity)
    else:
        return HapticTimeline(
            intervention_type=intervention_type,
            total_duration_ms=1000,
            pulses=[HapticPulse(offset_ms=0, pulse_type=HapticPulseType.SHORT, intensity=intensity, label="generic")],
        )


# ---------------------------------------------------------------------------
# HapticSimulator
# ---------------------------------------------------------------------------


class HapticSimulator(HapticRenderer):
    """Deterministic haptic simulator.

    Plays back a HapticTimeline by sleeping between pulses and logging each
    pulse. Does NOT vibrate the physical watch. All output is labeled
    'simulated'. The pulse timeline is available for dashboard display.

    The user can cancel at any time via cancel().
    """

    def __init__(self) -> None:
        self._rendering = False
        self._cancel_event = asyncio.Event()
        self._current_timeline: HapticTimeline | None = None
        self._completed_pulses: list[HapticPulse] = []

    @property
    def is_rendering(self) -> bool:
        return self._rendering

    @property
    def current_timeline(self) -> HapticTimeline | None:
        return self._current_timeline

    @property
    def completed_pulses(self) -> list[HapticPulse]:
        return list(self._completed_pulses)

    async def render(
        self,
        timeline: HapticTimeline,
        on_phase: Callable[[str, int], None] | None = None,
    ) -> bool:
        """Simulate the haptic timeline. Returns True on completion, False if cancelled."""
        if self._rendering:
            logger.warning("HapticSimulator: already rendering; ignoring new request")
            return False

        self._rendering = True
        self._cancel_event.clear()
        self._current_timeline = timeline
        self._completed_pulses = []

        logger.info(
            "[SIMULATED] Starting haptic timeline: %s (%d pulses, %dms) — physical watch NOT vibrated",
            timeline.intervention_type.value,
            len(timeline.pulses),
            timeline.total_duration_ms,
        )

        start_ms = 0
        completed = True

        try:
            for pulse in sorted(timeline.pulses, key=lambda p: p.offset_ms):
                # Wait until this pulse's offset
                wait_ms = pulse.offset_ms - start_ms
                if wait_ms > 0:
                    try:
                        await asyncio.wait_for(
                            self._cancel_event.wait(),
                            timeout=wait_ms / 1000.0,
                        )
                        # Cancel event was set
                        logger.info("[SIMULATED] Haptic rendering cancelled at pulse %s", pulse.label)
                        completed = False
                        break
                    except asyncio.TimeoutError:
                        pass  # Normal — timeout means we proceed to the pulse

                if self._cancel_event.is_set():
                    completed = False
                    break

                # "Fire" the pulse
                logger.info(
                    "[SIMULATED] Haptic pulse: %s | type=%s intensity=%.2f offset=%dms",
                    pulse.label,
                    pulse.pulse_type.value,
                    pulse.intensity,
                    pulse.offset_ms,
                )
                self._completed_pulses.append(pulse)
                start_ms = pulse.offset_ms

                if on_phase:
                    on_phase(pulse.label, pulse.offset_ms)

            # Wait for remaining duration after last pulse
            if completed and timeline.pulses:
                last_offset = timeline.pulses[-1].offset_ms
                remaining_ms = timeline.total_duration_ms - last_offset
                if remaining_ms > 0:
                    try:
                        await asyncio.wait_for(
                            self._cancel_event.wait(),
                            timeout=remaining_ms / 1000.0,
                        )
                        completed = False
                    except asyncio.TimeoutError:
                        pass

        finally:
            self._rendering = False
            self._current_timeline = None

        if completed:
            logger.info("[SIMULATED] Haptic timeline completed: %s", timeline.intervention_type.value)
        return completed

    def cancel(self) -> None:
        """Cancel the current rendering."""
        if self._rendering:
            self._cancel_event.set()
            logger.info("[SIMULATED] Haptic rendering cancel requested")
