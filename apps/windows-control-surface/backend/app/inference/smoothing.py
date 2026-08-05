"""Exponential moving average smoothing for live prediction scores."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EmaSmoother:
    alpha: float = 0.3
    _state: dict[str, float] = field(default_factory=dict)

    def update(self, key: str, raw_value: float) -> float:
        prev = self._state.get(key)
        smoothed = raw_value if prev is None else self.alpha * raw_value + (1 - self.alpha) * prev
        self._state[key] = smoothed
        return smoothed

    def current(self, key: str) -> float | None:
        return self._state.get(key)

    def reset(self) -> None:
        self._state.clear()
