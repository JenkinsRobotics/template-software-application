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
class DeviceCommand:
    cmd: str = "stop"        # run | stop | crash (crash = the demo button)
    level: int = 0           # -100..100
    topic: str = "/act/device"


@dataclass
class DeviceState:
    level: int = 0
    running: bool = False
    runtime_left_s: float = 0.0
    pid: int = 0             # surfaced so a supervised restart is visible
    topic: str = "/sense/device"


MESSAGES = MessageRegistry()
MESSAGES.register_all([
    Reading, DeviceCommand, DeviceState,
    NodeHealth, LogLine,
])

__all__ = ["MESSAGES", "Reading", "DeviceCommand", "DeviceState"]
