"""The app's main window — the shell."""
from __future__ import annotations

import json
import os
import time
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QPixmap, QColor
from PySide6.QtWidgets import (
    QApplication,
    QDial,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplashScreen,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.surfaces import make_bus_bridge
from core.messages import Esp32Command, ServoCommand

_COLUMNS = ("id", "tier", "backend", "state", "uptime", "restarts", "health age")

# We removed show_splash_and_boot, will inline the logic in make_surface

class MainWindow(QMainWindow):
    def __init__(self, ctx: Any) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{ctx.spec.name} (Hardware Control Demo)")
        self.resize(1080, 640)

        tabs = QTabWidget()
        self.setCentralWidget(tabs)

        tabs.addTab(self._build_core_tab(), "System Core")
        tabs.addTab(self._build_esp32_tab(), "ESP32 / Arduino")
        tabs.addTab(self._build_servo_tab(), "Closed-Loop Servo")

        # ── bus → widgets ───────────────────────────────
        self._bridge = make_bus_bridge(ctx.bus, [
            "/sense/reading", "/sense/esp32", "/sense/servo", "/sys/log"
        ])
        self._bridge.message.connect(self._on_msg)

        # ── supervisor table refresh ─────────────────────────────
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_table)
        self._timer.start(500)
        self._refresh_table()

    def _build_core_tab(self) -> QWidget:
        widget = QWidget()
        root = QHBoxLayout(widget)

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
            ("Restart", self._verb_restart), ("Diagnose", self._verb_diagnose),
        ):
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            verbs.addWidget(btn)
        nb.addLayout(verbs)

        self.btn_crash = QPushButton("💥 CRASH the device subprocess")
        self.btn_crash.setStyleSheet("background-color: #b00020; color: white; font-weight: bold; padding: 6px;")
        self.btn_crash.clicked.connect(lambda: self._publish(DeviceCommand(cmd="crash")))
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
        
        root.addLayout(left)
        return widget

    def _build_esp32_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        ctrl_box = QGroupBox("Microcontroller Controls")
        cb = QHBoxLayout()
        
        self.btn_connect = QPushButton("Connect via Serial")
        self.btn_connect.setCheckable(True)
        self.btn_connect.clicked.connect(lambda checked: self.btn_connect.setText("Connected" if checked else "Connect via Serial"))
        cb.addWidget(self.btn_connect)
        
        btn_led = QPushButton("Toggle LED (Pin 13)")
        btn_led.clicked.connect(lambda: self._publish(Esp32Command(cmd="toggle_led")))
        cb.addWidget(btn_led)
        
        btn_relay = QPushButton("Toggle Relay (Pin 8)")
        btn_relay.clicked.connect(lambda: self._publish(Esp32Command(cmd="toggle_relay")))
        cb.addWidget(btn_relay)
        
        ctrl_box.setLayout(cb)
        layout.addWidget(ctrl_box)
        
        status_box = QGroupBox("Live Status")
        sb = QVBoxLayout()
        self.lbl_led = QLabel("LED: OFF")
        self.lbl_relay = QLabel("Relay: OFF")
        self.lbl_led.setFont(QFont("Menlo", 14))
        self.lbl_relay.setFont(QFont("Menlo", 14))
        sb.addWidget(self.lbl_led)
        sb.addWidget(self.lbl_relay)
        status_box.setLayout(sb)
        layout.addWidget(status_box)
        
        layout.addStretch()
        return widget

    def _build_servo_tab(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        
        ctrl_box = QGroupBox("Target Setpoint")
        cb = QVBoxLayout()
        self.dial_target = QDial()
        self.dial_target.setRange(-180, 180)
        self.dial_target.valueChanged.connect(self._on_servo_dial_changed)
        cb.addWidget(self.dial_target)
        self.lbl_target = QLabel("Target: 0°")
        cb.addWidget(self.lbl_target, alignment=Qt.AlignCenter)
        
        self.btn_servo_enable = QPushButton("Enable Servo Loop")
        self.btn_servo_enable.setCheckable(True)
        self.btn_servo_enable.clicked.connect(self._on_servo_enable_toggled)
        cb.addWidget(self.btn_servo_enable)
        
        ctrl_box.setLayout(cb)
        layout.addWidget(ctrl_box)
        
        status_box = QGroupBox("Actual Feedback")
        sb = QVBoxLayout()
        self.lbl_actual = QLabel("Actual: 0.0°")
        self.lbl_actual.setFont(QFont("Menlo", 24))
        sb.addWidget(self.lbl_actual, alignment=Qt.AlignCenter)
        
        sb.addWidget(QLabel("Position Error:"))
        self.bar_error = QProgressBar()
        self.bar_error.setRange(-180, 180)
        self.bar_error.setFormat("%v°")
        sb.addWidget(self.bar_error)
        
        status_box.setLayout(sb)
        layout.addWidget(status_box)
        
        return widget

    def _on_servo_dial_changed(self, value: int) -> None:
        self.lbl_target.setText(f"Target: {value}°")
        self._publish(ServoCommand(cmd="set_target", value=float(value)))

    def _on_servo_enable_toggled(self, checked: bool) -> None:
        self.btn_servo_enable.setText("Disable Servo Loop" if checked else "Enable Servo Loop")
        self._publish(ServoCommand(cmd="enable", value=float(checked)))

    # ── verbs ────────────────────────────────────────────────────
    def _selected_node(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Nodes", "Select a node row first.")
            return None
        return self.table.item(row, 0).text()

    def _verb_start(self) -> None:
        if n := self._selected_node(): self.ctx.supervisor.start(n)

    def _verb_stop(self) -> None:
        if n := self._selected_node(): self.ctx.supervisor.stop(n)

    def _verb_restart(self) -> None:
        if n := self._selected_node(): self.ctx.supervisor.restart(n)

    def _verb_diagnose(self) -> None:
        if n := self._selected_node():
            diag = self.ctx.supervisor.diagnose(n)
            QMessageBox.information(self, f"diagnose {n}", json.dumps(diag, indent=2))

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
        if msg.topic == "/sys/log":
            self.log_view.append(f"[{msg.level}] [{msg.source}] {msg.line}")
        elif msg.topic == "/sense/esp32":
            self.lbl_led.setText("LED: ON" if msg.led_state else "LED: OFF")
            self.lbl_led.setStyleSheet("color: green" if msg.led_state else "color: red")
            
            self.lbl_relay.setText("Relay: ON" if msg.relay_state else "Relay: OFF")
            self.lbl_relay.setStyleSheet("color: green" if msg.relay_state else "color: red")
        elif msg.topic == "/sense/servo":
            self.lbl_actual.setText(f"Actual: {msg.actual:.1f}°")
            self.bar_error.setValue(int(msg.target - msg.actual))

    def _publish(self, msg: Any) -> None:
        self.ctx.bus.publish(msg)

    def close(self) -> bool:
        return super().close()

def make_surface(ctx: Any, spec: Any) -> MainWindow:
    app = QApplication.instance()
    win = MainWindow(ctx)
    return win
