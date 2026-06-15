"""The app's main window — the shell.

Left: the supervisor surface — every node with live state, uptime,
restarts, health age, and the verbs (Start / Stop / Restart /
Diagnose) plus the red CRASH button that hard-kills the device
subprocess so you can watch the ``on_failure`` policy bring it back.

Right: live telemetry (the worker's reading + the device state) +
controls + the ``/sys/log`` stream. "New Monitor Window" opens extra
windows at will — all of them are objects inside this one shell
process, so quitting closes every window and node together.

This is a starting point: rewire the telemetry/controls for your own
messages, but keep the supervisor surface — it works for any app.
"""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.surfaces import make_bus_bridge
from core.messages import DeviceCommand

_COLUMNS = ("id", "tier", "backend", "state", "uptime", "restarts",
            "health age")


class MonitorWindow(QWidget):
    """A freely-creatable extra window — one shell process owns them all."""

    _count = 0

    def __init__(self, ctx: Any) -> None:
        super().__init__()
        MonitorWindow._count += 1
        self.setWindowTitle(f"Monitor {MonitorWindow._count}")
        self.resize(260, 120)
        layout = QVBoxLayout(self)
        self.lbl_reading = QLabel("reading: —")
        self.lbl_device = QLabel("device: —")
        for lbl in (self.lbl_reading, self.lbl_device):
            lbl.setFont(QFont("Menlo", 12))
            layout.addWidget(lbl)
        layout.addStretch()
        self._bridge = make_bus_bridge(
            ctx.bus, ["/sense/reading", "/sense/device"])
        self._bridge.message.connect(self._on_msg)

    def _on_msg(self, msg: Any) -> None:
        if msg.topic == "/sense/reading":
            self.lbl_reading.setText(f"reading: {msg.value:.2f}")
        elif msg.topic == "/sense/device":
            self.lbl_device.setText(
                f"device: {msg.level:+d} (pid {msg.pid})")


class MainWindow(QMainWindow):
    def __init__(self, ctx: Any) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(
            f"{ctx.spec.name} "
            f"(format {__import__('app').FRAMEWORK_FORMAT})")
        self.resize(1080, 640)
        self._monitors: list[MonitorWindow] = []

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        # ── left: supervisor ─────────────────────────────────────
        left = QVBoxLayout()
        nodes_box = QGroupBox("Nodes (the supervisor)")
        nb = QVBoxLayout()
        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels(_COLUMNS)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        nb.addWidget(self.table)

        verbs = QHBoxLayout()
        for label, fn in (
            ("Start", self._verb_start), ("Stop", self._verb_stop),
            ("Restart", self._verb_restart),
            ("Diagnose", self._verb_diagnose),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            verbs.addWidget(btn)
        nb.addLayout(verbs)

        self.btn_crash = QPushButton("💥  CRASH the device subprocess")
        self.btn_crash.setStyleSheet(
            "background-color: #b00020; color: white; font-weight: bold;"
            " padding: 6px;")
        self.btn_crash.clicked.connect(
            lambda: self._publish(DeviceCommand(cmd="crash")))
        nb.addWidget(self.btn_crash)
        nodes_box.setLayout(nb)
        left.addWidget(nodes_box, 2)

        log_box = QGroupBox("Log (/sys/log)")
        lb = QVBoxLayout()
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFont(QFont("Menlo", 10))
        lb.addWidget(self.log_view)
        log_box.setLayout(lb)
        left.addWidget(log_box, 1)
        root.addLayout(left, 3)

        # ── right: telemetry + controls ──────────────────────────
        right = QVBoxLayout()

        telem_box = QGroupBox("Telemetry")
        tb = QVBoxLayout()
        tb.addWidget(QLabel("Reading (worker node):"))
        self.reading_bar = QProgressBar()
        self.reading_bar.setRange(0, 1000)
        tb.addWidget(self.reading_bar)
        self.lbl_device = QLabel("Device: —")
        self.lbl_device.setFont(QFont("Menlo", 12))
        tb.addWidget(self.lbl_device)
        telem_box.setLayout(tb)
        right.addWidget(telem_box)

        ctrl_box = QGroupBox("Controls")
        cb = QVBoxLayout()
        cb.addWidget(QLabel("Device level (auto-stops after 2 s):"))
        self.level = QSlider(Qt.Horizontal)
        self.level.setRange(-100, 100)
        self.level.setValue(50)
        cb.addWidget(self.level)
        device_btns = QHBoxLayout()
        btn_run = QPushButton("Run")
        btn_run.clicked.connect(
            lambda: self._publish(DeviceCommand(
                cmd="run", level=self.level.value())))
        btn_stop = QPushButton("STOP")
        btn_stop.clicked.connect(
            lambda: self._publish(DeviceCommand(cmd="stop")))
        device_btns.addWidget(btn_run)
        device_btns.addWidget(btn_stop)
        cb.addLayout(device_btns)
        ctrl_box.setLayout(cb)
        right.addWidget(ctrl_box)

        btn_monitor = QPushButton("New Monitor Window")
        btn_monitor.clicked.connect(self._open_monitor)
        right.addWidget(btn_monitor)
        right.addStretch()
        root.addLayout(right, 2)

        # ── bus → widgets (the one sanctioned hop) ───────────────
        self._bridge = make_bus_bridge(ctx.bus, [
            "/sense/reading", "/sense/device", "/sys/log",
        ])
        self._bridge.message.connect(self._on_msg)

        # ── supervisor table refresh ─────────────────────────────
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_table)
        self._timer.start(500)
        self._refresh_table()

    # ── verbs ────────────────────────────────────────────────────

    def _selected_node(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Nodes",
                                    "Select a node row first.")
            return None
        return self.table.item(row, 0).text()

    def _verb_start(self) -> None:
        node = self._selected_node()
        if node:
            self.ctx.supervisor.start(node)

    def _verb_stop(self) -> None:
        node = self._selected_node()
        if node:
            self.ctx.supervisor.stop(node)

    def _verb_restart(self) -> None:
        node = self._selected_node()
        if node:
            self.ctx.supervisor.restart(node)

    def _verb_diagnose(self) -> None:
        node = self._selected_node()
        if not node:
            return
        diag = self.ctx.supervisor.diagnose(node)
        QMessageBox.information(
            self, f"diagnose {node}", json.dumps(diag, indent=2))

    # ── rendering ────────────────────────────────────────────────

    def _refresh_table(self) -> None:
        rows = self.ctx.supervisor.ls()
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            age = row["health_age_s"]
            cells = (
                row["id"], str(row["tier"]), row["backend"], row["state"],
                f"{row['uptime_s']:.0f}s", str(row["restarts"]),
                ("—" if age is None else f"{age:.1f}s"),
            )
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c == 3 and text not in ("running",):
                    item.setForeground(Qt.red)
                self.table.setItem(r, c, item)

    def _on_msg(self, msg: Any) -> None:
        if msg.topic == "/sense/reading":
            self.reading_bar.setValue(int(msg.value * 1000))
        elif msg.topic == "/sense/device":
            self.lbl_device.setText(
                f"Device: level {msg.level:+d}  "
                f"{'RUNNING ' + f'({msg.runtime_left_s:.1f}s left)' if msg.running else 'idle'}"
                f"   pid {msg.pid}")
        elif msg.topic == "/sys/log":
            self.log_view.append(f"[{msg.level}] [{msg.source}] {msg.line}")

    def _publish(self, msg: Any) -> None:
        self.ctx.bus.publish(msg)

    def _open_monitor(self) -> None:
        win = MonitorWindow(self.ctx)
        self._monitors.append(win)
        win.show()

    # ── surface contract ─────────────────────────────────────────

    def close(self) -> bool:  # noqa: D102 — SurfaceManager teardown
        for win in self._monitors:
            win.close()
        return super().close()


def make_surface(ctx: Any, spec: Any) -> MainWindow:  # noqa: ARG001
    return MainWindow(ctx)
