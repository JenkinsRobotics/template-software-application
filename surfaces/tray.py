"""Tray surface — the standard menu-bar icon.

Show/raise the main window; Quit tears the whole app down — windows,
threads, the device subprocess, the broker — together.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon


class TraySurface:
    def __init__(self, ctx: Any) -> None:
        pix = QPixmap(18, 18)
        pix.fill(QColor("#1e88e5"))
        self._icon = QSystemTrayIcon(QIcon(pix))
        self._icon.setToolTip(f"{ctx.spec.name} (Jaeger app format)")
        menu = QMenu()
        act_show = menu.addAction("Show / raise window")
        act_show.triggered.connect(self._raise_main)
        menu.addSeparator()
        act_quit = menu.addAction("Quit (everything dies together)")
        act_quit.triggered.connect(QApplication.instance().quit)
        self._icon.setContextMenu(menu)
        self._icon.show()

    def _raise_main(self) -> None:
        for win in QApplication.topLevelWidgets():
            win.show()
            win.raise_()

    def close(self) -> None:
        self._icon.hide()


def make_surface(ctx: Any, spec: Any) -> TraySurface:  # noqa: ARG001
    return TraySurface(ctx)
