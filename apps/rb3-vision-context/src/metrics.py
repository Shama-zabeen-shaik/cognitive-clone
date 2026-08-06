"""RB3 performance metrics collection.

Measures and reports actual latency values — targets are goals, not facts.
If a target is missed, the measured result is reported honestly. Mirrors
apps/watch-ingestion/src/metrics.py.

Targets (goals, not guarantees):
- Mock event-to-dashboard P95: < 500ms on local dev setup
- Real local event-to-dashboard P95: < 1s when hardware permits
- Command-to-ack: < 1s when hardware permits
"""

from __future__ import annotations

import statistics
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Deque


@dataclass
class LatencySample:
    value_ms: int
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class _LatencyTracker:
    def __init__(self, maxlen: int = 1000) -> None:
        self._samples: Deque[LatencySample] = deque(maxlen=maxlen)

    def record(self, value_ms: int) -> None:
        self._samples.append(LatencySample(value_ms=value_ms))

    def p50(self) -> float | None:
        if not self._samples:
            return None
        vals = sorted(s.value_ms for s in self._samples)
        return float(vals[len(vals) // 2])

    def p95(self) -> float | None:
        if not self._samples:
            return None
        vals = sorted(s.value_ms for s in self._samples)
        idx = int(len(vals) * 0.95)
        return float(vals[min(idx, len(vals) - 1)])

    def mean(self) -> float | None:
        if not self._samples:
            return None
        return statistics.mean(s.value_ms for s in self._samples)

    def count(self) -> int:
        return len(self._samples)

    def summary(self) -> dict:
        return {
            "count": self.count(),
            "p50_ms": self.p50(),
            "p95_ms": self.p95(),
            "mean_ms": self.mean(),
        }


class Rb3Metrics:
    """Collects and reports RB3 performance metrics."""

    def __init__(self) -> None:
        self._event_latency = _LatencyTracker()
        self._command_latency = _LatencyTracker()
        self._reconnect_latency = _LatencyTracker()
        self._replay_latency = _LatencyTracker()

        self._total_events_sent: int = 0
        self._total_events_acked: int = 0
        self._total_events_dropped: int = 0
        self._total_duplicates: int = 0
        self._total_stale_events: int = 0
        self._total_sequence_gaps: int = 0
        self._total_commands_received: int = 0
        self._total_commands_completed: int = 0
        self._total_frames_captured: int = 0
        self._total_frames_discarded: int = 0

    def record_event_latency(self, ms: int) -> None:
        self._event_latency.record(ms)
        self._total_events_sent += 1

    def record_event_acked(self) -> None:
        self._total_events_acked += 1

    def record_event_dropped(self) -> None:
        self._total_events_dropped += 1

    def record_duplicate(self) -> None:
        self._total_duplicates += 1

    def record_stale_event(self) -> None:
        self._total_stale_events += 1

    def record_sequence_gap(self) -> None:
        self._total_sequence_gaps += 1

    def record_command_latency(self, ms: int) -> None:
        self._command_latency.record(ms)
        self._total_commands_received += 1

    def record_command_completed(self) -> None:
        self._total_commands_completed += 1

    def record_reconnect_latency(self, ms: int) -> None:
        self._reconnect_latency.record(ms)

    def record_replay_latency(self, ms: int) -> None:
        self._replay_latency.record(ms)

    def record_frame_captured(self) -> None:
        self._total_frames_captured += 1

    def record_frame_discarded(self) -> None:
        self._total_frames_discarded += 1

    def summary(self) -> dict:
        """Return measured performance results. Targets are noted but not asserted."""
        event_p95 = self._event_latency.p95()
        return {
            "event_latency": self._event_latency.summary(),
            "command_latency": self._command_latency.summary(),
            "reconnect_latency": self._reconnect_latency.summary(),
            "replay_latency": self._replay_latency.summary(),
            "totals": {
                "events_sent": self._total_events_sent,
                "events_acked": self._total_events_acked,
                "events_dropped": self._total_events_dropped,
                "duplicates": self._total_duplicates,
                "stale_events": self._total_stale_events,
                "sequence_gaps": self._total_sequence_gaps,
                "commands_received": self._total_commands_received,
                "commands_completed": self._total_commands_completed,
                "frames_captured": self._total_frames_captured,
                "frames_discarded": self._total_frames_discarded,
                "frame_discard_invariant_holds": self._total_frames_captured == self._total_frames_discarded,
            },
            "targets": {
                "mock_event_to_dashboard_p95_target_ms": 500,
                "mock_event_to_dashboard_p95_measured_ms": event_p95,
                "target_met": (event_p95 is not None and event_p95 <= 500),
                "note": "Targets are goals, not facts. Measured results reported honestly.",
            },
        }
