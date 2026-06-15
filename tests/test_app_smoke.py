"""App smoke test, headless: boots the REAL manifest (qt surfaces
excluded — boot() doesn't start surfaces), drives the actual nodes over
the actual ZMQ bus, crashes the device subprocess, and watches the
supervisor bring it back. The GUI itself is the operator's walk.

Run from the app root:  .venv/bin/python -m pytest tests/ -q
"""

from __future__ import annotations

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from app import JaegerApp  # noqa: E402
from app import supervisor as supervisor_mod  # noqa: E402
from core.messages import MESSAGES, DeviceCommand  # noqa: E402

APP = pathlib.Path(__file__).parent.parent


def _wait_for(cond, timeout_s=10.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


def test_app_boot_telemetry_crash_restart_shutdown(monkeypatch):
    monkeypatch.setattr(supervisor_mod, "_BACKOFF_BASE_S", 0.2)
    app = JaegerApp(APP, registry=MESSAGES)
    app.spec.event_loop = "none"          # core only, no Qt
    app.boot()
    try:
        # Both nodes up.
        assert _wait_for(lambda: all(
            r["state"] == "running" for r in app.supervisor.ls()))

        # Telemetry flows: reading (thread node) + device (subprocess).
        readings, devices = [], []
        app.bus.subscribe("/sense/reading", readings.append)
        app.bus.subscribe("/sense/device", devices.append)
        assert _wait_for(lambda: readings and devices)
        first_pid = devices[-1].pid

        # Device runs, then auto-stops (the bounded-run clamp).
        app.bus.publish(DeviceCommand(cmd="run", level=60))
        assert _wait_for(
            lambda: devices and devices[-1].running, timeout_s=5.0)
        assert _wait_for(
            lambda: devices and not devices[-1].running, timeout_s=6.0)

        # 💥 Crash the subprocess; on_failure brings back a NEW pid.
        handle = app.supervisor._get("device")
        app.bus.publish(DeviceCommand(cmd="crash"))
        assert _wait_for(lambda: handle.restarts >= 1, timeout_s=15.0), \
            "supervisor never restarted the crashed device node"
        devices.clear()
        assert _wait_for(lambda: devices, timeout_s=10.0), \
            "restarted device never resumed telemetry"
        assert devices[-1].pid != first_pid
        diag = app.supervisor.diagnose("device")
        assert diag["restarts"] >= 1 and diag["crash_loop"] is False
    finally:
        app.shutdown()

    # No orphans: the children registry is empty after shutdown.
    registry = APP / ".run" / "my-app.children.json"
    assert (not registry.exists()
            or registry.read_text() in ("", "{}"))
    # Slot released — a fresh boot succeeds immediately.
    app2 = JaegerApp(APP, registry=MESSAGES)
    app2.spec.event_loop = "none"
    app2.boot()
    app2.shutdown()
