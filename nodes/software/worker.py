"""Worker node — a periodic background worker (software category,
thread backend).

Publishes a value on ``/sense/reading`` every tick, so every surface
has live data to render the moment the app boots. Replace the body of
``tick()`` with whatever your node actually samples or computes.
"""

from __future__ import annotations

import math
import time
from typing import Any

from app.node import Node
from core.messages import Reading


class WorkerNode(Node):
    def __init__(self, *, bus: Any, rate_hz: float = 10.0,
                 period_s: float = 4.0, **_: Any) -> None:
        super().__init__(bus=bus, name="worker",
                         tick_interval_s=1.0 / max(rate_hz, 0.1))
        self.period_s = float(period_s)
        self.seq = 0

    def tick(self) -> None:
        # Example payload: a smooth 0..1 sine sweep. Swap for real work.
        phase = (time.monotonic() % self.period_s) / self.period_s
        value = 0.5 + 0.5 * math.sin(2 * math.pi * phase)
        self.seq += 1
        self.bus.publish(Reading(value=round(value, 4), seq=self.seq))
        time.sleep(self._tick_interval_s)

    def health(self) -> dict[str, Any]:
        base = super().health()
        base["seq"] = self.seq
        return base


def make_node(bus: Any, config: dict[str, Any]) -> WorkerNode:
    return WorkerNode(bus=bus, **config)
