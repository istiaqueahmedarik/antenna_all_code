from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from components.dashboard import DashboardConfig, DashboardWindow


def main() -> int:
    # Hardcode network settings here (edit as needed)
    cfg = DashboardConfig(
        orin_bind_ip="0.0.0.0",
        orin_bind_port=5005,
        teensy_ip="192.168.1.177",
        teensy_port=8888,
        send_interval_ms=200,
    )

    app = QApplication(sys.argv)

    # Simple dark theme (black/blue)
    app.setStyleSheet(
        """
        QWidget {
            background-color: #0b1020;
            color: #e6eefc;
            font-size: 13px;
        }
        QGroupBox {
            border: 1px solid #1f3a66;
            border-radius: 10px;
            margin-top: 12px;
            padding: 10px;
            background-color: #0e1630;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
            color: #7ab6ff;
            font-weight: 600;
        }
        QLineEdit, QDoubleSpinBox {
            background-color: #0b132a;
            border: 1px solid #1f3a66;
            border-radius: 8px;
            padding: 6px 8px;
            selection-background-color: #1b62b3;
        }
        QLabel {
            background: transparent;
        }
        QPushButton {
            background-color: #123a66;
            border: 1px solid #2b6cb0;
            border-radius: 10px;
            padding: 8px 12px;
            font-weight: 600;
        }
        QPushButton:hover {
            background-color: #16508f;
        }
        QPushButton:pressed {
            background-color: #0f2f52;
        }
        QPushButton:disabled {
            background-color: #1a2740;
            border: 1px solid #1f3a66;
            color: #9fb3d1;
        }
        QCheckBox {
            spacing: 10px;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border: 1px solid #2b6cb0;
            background: #0b132a;
        }
        QCheckBox::indicator:checked {
            background: #1b62b3;
        }
        QMenuBar {
            background-color: #0b1020;
            color: #e6eefc;
        }
        QMenuBar::item:selected {
            background-color: #123a66;
        }
        """
    )
    window = DashboardWindow(cfg)
    window.resize(520, 620)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
