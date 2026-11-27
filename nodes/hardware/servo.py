"""Servo node — an isolated worker in its OWN process (hardware category)."""

from __future__ import annotations

import os
import time
from typing import Any

from app.node import Node
from core.messages import ServoCommand, ServoState

class ServoNode(Node):
    def __init__(self, *, bus: Any, telemetry_hz: float = 60.0, **_: Any) -> None:
        super().__init__(bus=bus, name="servo",
                         tick_interval_s=1.0 / max(telemetry_hz, 0.1))
        self._target = 0.0
        self._actual = 0.0
        self._enabled = False

    def setup(self) -> None:
        self.bus.subscribe("/act/servo", self._on_command)

    def _on_command(self, msg: ServoCommand) -> None:
        if msg.cmd == "set_target":
            self._target = float(msg.value)
        elif msg.cmd == "enable":
            self._enabled = bool(msg.value)

    def tick(self) -> None:
        # Simulate simple P-controller with inertia
        if self._enabled:
            error = self._target - self._actual
            self._actual += error * 0.05
        else:
            # Drift slightly if disabled
            self._actual *= 0.999
            
        self.bus.publish(ServoState(
            actual=self._actual,
            target=self._target,
            enabled=self._enabled,
            pid=os.getpid(),
        ))
        time.sleep(self._tick_interval_s)

    def teardown(self) -> None:
        # Publish final state on exit
        self.bus.publish(ServoState(
            actual=self._actual,
            target=self._target,
            enabled=False,
            pid=os.getpid()
        ))

    def health(self) -> dict[str, Any]:
        base = super().health()
        base["target"] = self._target
        base["actual"] = self._actual
        base["enabled"] = self._enabled
        base["pid"] = os.getpid()
        return base

if __name__ == "__main__":
    from app.child import child_main
    from core.messages import MESSAGES
    child_main(lambda bus, config: ServoNode(bus=bus, **config),
               registry=MESSAGES)
