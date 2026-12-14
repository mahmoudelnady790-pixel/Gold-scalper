"""Tick-flow features (layer H), twin of CTickStats in Features.mqh."""

from __future__ import annotations

from collections import deque


class TickStats:
    """Ticks per minute over the last 60 s, and bid up/down imbalance over the last n price changes."""

    def __init__(self, n: int = 100, window_ms: int = 60_000):
        self.window_ms = window_ms
        self._times: deque[int] = deque()
        self._moves: deque[int] = deque(maxlen=n)
        self._prev_bid = None

    def update(self, time_msc: int, bid: float):
        self._times.append(time_msc)
        while self._times and self._times[0] <= time_msc - self.window_ms:
            self._times.popleft()
        if self._prev_bid is not None and bid != self._prev_bid:
            self._moves.append(1 if bid > self._prev_bid else -1)
        self._prev_bid = bid

    @property
    def rate_per_min(self) -> int:
        return len(self._times)

    @property
    def imbalance(self) -> float:
        """-1 (all down-ticks) .. +1 (all up-ticks); 0 with no moves."""
        return sum(self._moves) / len(self._moves) if self._moves else 0.0
