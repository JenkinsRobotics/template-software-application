"""ESP32 node — an isolated worker in its OWN process (hardware category)."""

from __future__ import annotations

import os
import time
from typing import Any

from app.node import Node
from core.messages import Esp32Command, Esp32State

class Esp32Node(Node):
    def __init__(self, *, bus: Any, telemetry_hz: float = 10.0, **_: Any) -> None:
        super().__init__(bus=bus, name="esp32",
                         tick_interval_s=1.0 / max(telemetry_hz, 0.1))
        self._led_state = False
        self._relay_state = False

    def setup(self) -> None:
        self.bus.subscribe("/act/esp32", self._on_command)

    def _on_command(self, msg: Esp32Command) -> None:
        if msg.cmd == "toggle_led":
            self._led_state = not self._led_state
        elif msg.cmd == "toggle_relay":
            self._relay_state = not self._relay_state

    def tick(self) -> None:
        self.bus.publish(Esp32State(
            led_state=self._led_state,
            relay_state=self._relay_state,
            pid=os.getpid(),
        ))
        time.sleep(self._tick_interval_s)

    def teardown(self) -> None:
        # Publish final state on exit
        self.bus.publish(Esp32State(
            led_state=False,
            relay_state=False,
            pid=os.getpid()
        ))

    def health(self) -> dict[str, Any]:
        base = super().health()
        base["led_state"] = self._led_state
        base["relay_state"] = self._relay_state
        base["pid"] = os.getpid()
        return base

if __name__ == "__main__":
    from app.child import child_main
    from core.messages import MESSAGES
    child_main(lambda bus, config: Esp32Node(bus=bus, **config),
               registry=MESSAGES)
