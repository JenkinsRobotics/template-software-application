import os
import time
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QColor
from PySide6.QtWidgets import QSplashScreen

def show_splash(app):
    image_path = os.path.join(os.path.dirname(__file__), "splash_background.png")
    pixmap = QPixmap(image_path)
    if pixmap.isNull():
        pixmap = QPixmap(600, 400)
        pixmap.fill(QColor("black"))
    pixmap = pixmap.scaled(700, 500, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    
    splash = QSplashScreen(pixmap, Qt.WindowStaysOnTopHint)
    splash.raise_()
    splash.setWindowModality(Qt.ApplicationModal)
    font = splash.font()
    font.setPixelSize(16)
    font.setBold(True)
    splash.setFont(font)
    splash.show()
    # Ensure the splash is processed and appears on top
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    # Ensure the splash is processed and appears on top
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    
    from PySide6.QtCore import QEventLoop, QTimer
    
    boot_messages = [
        "Initializing C++ Core Real-Time Bindings...",
        "Connecting to IPC Telemetry (SUB)...",
        "Establishing Control Plane (REQ)...",
        "Validating Python Worker Memory Isolation...",
        "Booting Telemetry Surface...",
        "Ready."
    ]
    
    loop = QEventLoop()
    step = 0
    
    def next_step():
        nonlocal step
        if step < len(boot_messages):
            splash.showMessage(boot_messages[step], Qt.AlignBottom | Qt.AlignCenter, QColor("cyan"))
            step += 1
            # 6 messages * 2500ms = 15 seconds total duration
            QTimer.singleShot(2500, next_step)
        else:
            loop.quit()
            
    QTimer.singleShot(100, next_step)
    loop.exec()
        
    return splash
