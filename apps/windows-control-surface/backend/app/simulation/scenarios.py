"""Deterministic (given a seed) scenario-based signal generators.

Each scenario emits a realistic time series rather than jumping straight to
a final score — signals ramp, decay, or hold per SignalTrack shape. See
configs/simulation_scenarios.yaml for scenario metadata (label, duration,
description) and app/simulation/engine.py for playback.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEVICE_FOR_SIGNAL: dict[str, tuple[str, str]] = {
    "typing_rate": ("laptop-primary", "laptop"),
    "typing_error_rate": ("laptop-primary", "laptop"),
    "idle_ratio": ("laptop-primary", "laptop"),
    "application_switch_count": ("laptop-primary", "laptop"),
    "context_switch_rate": ("laptop-primary", "laptop"),
    "mouse_click_count": ("laptop-primary", "laptop"),
    "mouse_distance": ("laptop-primary", "laptop"),
    "notification_count": ("phone-companion-demo", "phone"),
    "phone_unlock_count": ("phone-companion-demo", "phone"),
    "phone_screen_minutes": ("phone-companion-demo", "phone"),
    "slouch_score_mean": ("rb3-vision-demo", "rb3_vision"),
    "head_forward_score_mean": ("rb3-vision-demo", "rb3_vision"),
    "restlessness_score": ("rb3-vision-demo", "rb3_vision"),
    "person_present_ratio": ("rb3-vision-demo", "rb3_vision"),
    "away_from_desk_ratio": ("rb3-vision-demo", "rb3_vision"),
    "screen_distance_mean_cm": ("arduino-unoq-demo", "arduino"),
    "screen_distance_min_cm": ("arduino-unoq-demo", "arduino"),
    "too_close_ratio": ("arduino-unoq-demo", "arduino"),
    "ambient_temperature_mean_c": ("arduino-unoq-demo", "arduino"),
    "heart_rate_mean": ("watch-wrd6100-demo", "watch"),
    "heart_rate_delta_from_baseline": ("watch-wrd6100-demo", "watch"),
    "heart_rate_variability": ("watch-wrd6100-demo", "watch"),
    "movement_level": ("watch-wrd6100-demo", "watch"),
    "meeting_within_15_minutes": ("context-clock", "laptop"),
}


@dataclass
class SignalTrack:
    signal_type: str
    start: float
    end: float
    noise_std: float
    shape: str = "linear"  # "linear" | "ease_in" | "bump" | "step_down_recover" | "constant"
    dropout_after_frac: float | None = None
    dropout_before_frac: float | None = None
    unit: str | None = None
    clip: tuple[float, float] | None = None

    def value_at(self, frac: float, rng: np.random.Generator) -> float | None:
        if self.dropout_after_frac is not None and frac >= self.dropout_after_frac:
            return None
        if self.dropout_before_frac is not None and frac < self.dropout_before_frac:
            return None
        if self.shape == "constant":
            base = self.start
        elif self.shape == "ease_in":
            base = self.start + (self.end - self.start) * (frac**1.6)
        elif self.shape == "bump":
            base = self.start + (self.end - self.start) * np.exp(-((frac - 0.5) ** 2) / (2 * 0.15**2))
        elif self.shape == "step_down_recover":
            # Rises for the first third (post-trigger), then decays toward baseline.
            if frac < 0.33:
                base = self.start + (self.end - self.start) * (frac / 0.33)
            else:
                decay_frac = (frac - 0.33) / 0.67
                base = self.end + (self.start - self.end) * decay_frac
        else:
            base = self.start + (self.end - self.start) * frac
        value = base + rng.normal(0, self.noise_std)
        if self.clip:
            value = float(np.clip(value, *self.clip))
        return float(value)


def _tracks_normal_focused_work(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("typing_rate", 180, 190, 10),
        SignalTrack("idle_ratio", 0.1, 0.12, 0.03, clip=(0, 1)),
        SignalTrack("context_switch_rate", 1.5, 1.8, 0.6, clip=(0, None)),
        SignalTrack("application_switch_count", 2, 3, 1, clip=(0, None)),
        SignalTrack("slouch_score_mean", 0.15, 0.18, 0.05, clip=(0, 1)),
        SignalTrack("screen_distance_mean_cm", 55, 55, 4, clip=(10, None)),
        SignalTrack("heart_rate_mean", 68, 70, 4, clip=(45, 180)),
    ]


def _tracks_rising_context_switch_overload(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("context_switch_rate", 1.5, 9.0, 0.8, shape="ease_in", clip=(0, None)),
        SignalTrack("application_switch_count", 2, 18, 2, shape="ease_in", clip=(0, None)),
        SignalTrack("typing_error_rate", 0.02, 0.14, 0.02, shape="ease_in", clip=(0, 1)),
        SignalTrack("notification_count", 1, 8, 2, shape="ease_in", clip=(0, None)),
        SignalTrack("heart_rate_delta_from_baseline", 0, 12, 3, shape="ease_in"),
    ]


def _tracks_prolonged_fatigue(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("typing_rate", 200, 130, 12, shape="linear"),
        SignalTrack("idle_ratio", 0.08, 0.32, 0.04, shape="linear", clip=(0, 1)),
        SignalTrack("slouch_score_mean", 0.15, 0.65, 0.06, shape="linear", clip=(0, 1)),
        SignalTrack("head_forward_score_mean", 0.15, 0.55, 0.06, shape="linear", clip=(0, 1)),
        SignalTrack("away_from_desk_ratio", 0.03, 0.2, 0.04, shape="linear", clip=(0, 1)),
        SignalTrack("heart_rate_variability", 55, 35, 5, shape="linear", clip=(5, None)),
    ]


def _tracks_poor_posture_close_screen(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("slouch_score_mean", 0.2, 0.75, 0.05, shape="ease_in", clip=(0, 1)),
        SignalTrack("head_forward_score_mean", 0.2, 0.7, 0.05, shape="ease_in", clip=(0, 1)),
        SignalTrack("screen_distance_mean_cm", 55, 22, 4, shape="ease_in", clip=(10, None)),
        SignalTrack("screen_distance_min_cm", 45, 15, 4, shape="ease_in", clip=(5, None)),
        SignalTrack("too_close_ratio", 0.05, 0.7, 0.08, shape="ease_in", clip=(0, 1)),
    ]


def _tracks_pre_meeting_pressure(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("notification_count", 1, 12, 2, shape="ease_in", clip=(0, None)),
        SignalTrack("phone_unlock_count", 1, 8, 1.5, shape="ease_in", clip=(0, None)),
        SignalTrack("context_switch_rate", 2, 7, 1, shape="ease_in", clip=(0, None)),
        SignalTrack("heart_rate_delta_from_baseline", 0, 8, 2, shape="ease_in"),
        SignalTrack("meeting_within_15_minutes", 0, 1, 0.0, shape="linear"),
    ]


def _tracks_recovery_after_intervention(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("context_switch_rate", 2, 8, 0.8, shape="bump", clip=(0, None)),
        SignalTrack("typing_error_rate", 0.02, 0.12, 0.02, shape="bump", clip=(0, 1)),
        SignalTrack("idle_ratio", 0.1, 0.3, 0.03, shape="bump", clip=(0, 1)),
        SignalTrack("heart_rate_delta_from_baseline", 0, 10, 2, shape="bump"),
    ]


def _tracks_missing_sensor(rng: np.random.Generator) -> list[SignalTrack]:
    # Laptop-only for the whole run; watch/vision/arduino/phone never emit.
    return [
        SignalTrack("typing_rate", 170, 175, 10),
        SignalTrack("context_switch_rate", 2, 4, 0.8, clip=(0, None)),
        SignalTrack("idle_ratio", 0.1, 0.15, 0.03, clip=(0, 1)),
    ]


def _tracks_device_disconnect(rng: np.random.Generator) -> list[SignalTrack]:
    return [
        SignalTrack("typing_rate", 175, 180, 10),
        SignalTrack("context_switch_rate", 2, 3, 0.6, clip=(0, None)),
        SignalTrack(
            "heart_rate_mean", 70, 72, 4, clip=(45, 180), dropout_after_frac=0.35, dropout_before_frac=None
        ),
        SignalTrack("slouch_score_mean", 0.2, 0.22, 0.05, clip=(0, 1), dropout_after_frac=0.5),
    ]


SCENARIO_TRACK_BUILDERS = {
    "normal_focused_work": _tracks_normal_focused_work,
    "rising_context_switch_overload": _tracks_rising_context_switch_overload,
    "prolonged_fatigue": _tracks_prolonged_fatigue,
    "poor_posture_close_screen": _tracks_poor_posture_close_screen,
    "pre_meeting_pressure": _tracks_pre_meeting_pressure,
    "recovery_after_intervention": _tracks_recovery_after_intervention,
    "missing_sensor": _tracks_missing_sensor,
    "device_disconnect": _tracks_device_disconnect,
}


def build_tick_events(scenario_key: str, frac: float, rng: np.random.Generator) -> list[dict]:
    builder = SCENARIO_TRACK_BUILDERS.get(scenario_key)
    if builder is None:
        raise ValueError(f"Unknown scenario: {scenario_key}")
    tracks = builder(rng)
    events = []
    for track in tracks:
        value = track.value_at(frac, rng)
        if value is None:
            continue
        device_id, device_type = DEVICE_FOR_SIGNAL.get(track.signal_type, ("unknown-device", "laptop"))
        events.append(
            {
                "device_id": device_id,
                "device_type": device_type,
                "signal_type": track.signal_type,
                "value": value,
                "unit": track.unit,
            }
        )
    return events
