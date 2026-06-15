"""Device node — an isolated worker in its OWN process (hardware
category, SUBPROCESS backend).

The point of a subprocess node is crash isolation: kill it and the
supervisor's ``on_failure`` policy restarts it with backoff while every
other node keeps running. The same story holds whether the "device" is
a motor controller, a camera driver, or any fault-prone dependency you
want quarantined from the rest of the app.

Behavior: ``run`` works at ``level`` for at most ``max_run_s`` then
auto-stops; ``stop`` is immediate; ``crash`` hard-exits the process
(the demo's red button — a stand-in for any real fault).
"""

from __future__ import annotations

import os
import time
from typing import Any

from app.node import Node
from core.messages import DeviceCommand, DeviceState


class DeviceNode(Node):
    def __init__(self, *, bus: Any, max_run_s: float = 2.0,
                 telemetry_hz: float = 5.0, **_: Any) -> None:
        super().__init__(bus=bus, name="device",
                         tick_interval_s=1.0 / max(telemetry_hz, 0.1))
        self.max_run_s = float(max_run_s)
        self._level = 0
        self._stop_at: float | None = None

    def setup(self) -> None:
        self.bus.subscribe("/act/device", self._on_command)

    def _on_command(self, msg: DeviceCommand) -> None:
        if msg.cmd == "crash":
            os._exit(1)   # hard fault — the supervisor's problem now
        if msg.cmd == "stop":
            self._level, self._stop_at = 0, None
        elif msg.cmd == "run":
            self._level = max(-100, min(100, int(msg.level)))
            self._stop_at = time.monotonic() + self.max_run_s

    def tick(self) -> None:
        if self._stop_at is not None and time.monotonic() >= self._stop_at:
            self._level, self._stop_at = 0, None   # auto-stop
        left = (max(0.0, self._stop_at - time.monotonic())
                if self._stop_at else 0.0)
        self.bus.publish(DeviceState(
            level=self._level, running=self._level != 0,
            runtime_left_s=round(left, 2), pid=os.getpid(),
        ))
        time.sleep(self._tick_interval_s)

    def teardown(self) -> None:
        self.bus.publish(DeviceState(level=0, running=False,
                                     pid=os.getpid()))

    def health(self) -> dict[str, Any]:
        base = super().health()
        base["level"] = self._level
        base["pid"] = os.getpid()
        return base


if __name__ == "__main__":
    from app.child import child_main
    from core.messages import MESSAGES
    child_main(lambda bus, config: DeviceNode(bus=bus, **config),
               registry=MESSAGES)
