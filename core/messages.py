"""App bus messages — your /act + /sense vocabulary (the per-app
registry, spec §6). ``/act`` = do something, ``/sense`` = something
happened; ``/sys/*`` belong to the chassis (health, log).

Two example messages ship with the template: a ``Reading`` the worker
node publishes, and a ``DeviceCommand`` / ``DeviceState`` pair for the
subprocess device node. Replace them with your own dataclasses — each
needs a ``topic`` field — and register them in ``MESSAGES`` below.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.bus.api import MessageRegistry
from app.health import NodeHealth
from app.logging import LogLine


@dataclass
class Reading:
    """A periodic value published by the worker node — stands in for a
    sensor sample or any computed metric."""
    value: float = 0.0       # 0..1
    seq: int = 0
    topic: str = "/sense/reading"


@dataclass
class Esp32Command:
    cmd: str = "toggle_led"  # toggle_led | toggle_relay
    topic: str = "/act/esp32"


@dataclass
class Esp32State:
    led_state: bool = False
    relay_state: bool = False
    pid: int = 0
    topic: str = "/sense/esp32"


@dataclass
class ServoCommand:
    cmd: str = "set_target"  # set_target | enable
    value: float = 0.0
    topic: str = "/act/servo"


@dataclass
class ServoState:
    actual: float = 0.0
    target: float = 0.0
    enabled: bool = False
    pid: int = 0
    topic: str = "/sense/servo"


MESSAGES = MessageRegistry()
MESSAGES.register_all([
    Reading, Esp32Command, Esp32State, ServoCommand, ServoState,
    NodeHealth, LogLine,
])

__all__ = ["MESSAGES", "Reading", "Esp32Command", "Esp32State", "ServoCommand", "ServoState"]
