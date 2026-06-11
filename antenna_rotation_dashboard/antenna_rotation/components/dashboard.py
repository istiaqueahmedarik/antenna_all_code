from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from utility.geo import bearing_degrees
from utility.listen_udp import UdpListenConfig, UdpListenerThread
from utility.send_udp import UdpDest, send_text


@dataclass
class DashboardConfig:
    orin_bind_ip: str = "0.0.0.0"
    orin_bind_port: int = 5005
    teensy_ip: str = "192.168.1.177"
    teensy_port: int = 8888
    send_interval_ms: int = 200


@dataclass
class GpsState:
    current_lat: Optional[float] = None
    current_lon: Optional[float] = None
    current_alt_m: Optional[float] = None
    target_lat: float = 0.0
    target_lon: float = 0.0
    target_alt_m: float = 0.0
    bearing_deg: Optional[float] = None
    last_sender: str = ""
    last_rx_unix: float = 0.0


class DashboardWindow(QMainWindow):
    def __init__(self, cfg: DashboardConfig):
        super().__init__()
        self._cfg = cfg
        self._rx_thread: Optional[UdpListenerThread] = None
        self._state = GpsState()

        self.setWindowTitle("Antenna Rotation Dashboard")
        self._build_ui()

        self._send_timer = QTimer(self)
        self._send_timer.timeout.connect(self._send_command_now)
        self._send_timer.setInterval(int(cfg.send_interval_ms))
        self._send_timer.start()

        self._update_ui()

        # Auto-start listening so the UI stays minimal.
        self._start_rx()

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        target_box = QGroupBox("GPS Entry (Destination)")
        target_form = QFormLayout(target_box)

        self.target_lat = QDoubleSpinBox()
        self.target_lat.setRange(-90.0, 90.0)
        self.target_lat.setDecimals(7)
        self.target_lat.setSingleStep(0.00001)
        self.target_lat.valueChanged.connect(self._on_target_changed)

        self.target_lon = QDoubleSpinBox()
        self.target_lon.setRange(-180.0, 180.0)
        self.target_lon.setDecimals(7)
        self.target_lon.setSingleStep(0.00001)
        self.target_lon.valueChanged.connect(self._on_target_changed)

        self.target_alt = QDoubleSpinBox()
        self.target_alt.setRange(-1000.0, 100000.0)
        self.target_alt.setDecimals(2)
        self.target_alt.setSingleStep(0.5)
        self.target_alt.setSuffix(" m")
        self.target_alt.valueChanged.connect(self._on_target_changed)

        target_form.addRow("Dest Lat", self.target_lat)
        target_form.addRow("Dest Lon", self.target_lon)
        target_form.addRow("Dest Alt", self.target_alt)
        main_layout.addWidget(target_box)

        current_box = QGroupBox("Current GPS (from Orin UDP)")
        current_form = QFormLayout(current_box)

        self.current_lat = QLineEdit(); self.current_lat.setReadOnly(True)
        self.current_lon = QLineEdit(); self.current_lon.setReadOnly(True)
        self.current_alt = QLineEdit(); self.current_alt.setReadOnly(True)
        self.current_sender = QLabel("-")
        self.current_age = QLabel("-")

        current_form.addRow("Lat", self.current_lat)
        current_form.addRow("Lon", self.current_lon)
        current_form.addRow("Alt (m)", self.current_alt)
        current_form.addRow("Sender", self.current_sender)
        current_form.addRow("Last RX", self.current_age)
        main_layout.addWidget(current_box)

        angle_box = QGroupBox("Computed")
        angle_form = QFormLayout(angle_box)
        self.bearing_label = QLabel("-")
        angle_form.addRow("Bearing to destination (deg)", self.bearing_label)
        main_layout.addWidget(angle_box)

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        self.menuBar().addAction(quit_action)

    def _on_target_changed(self) -> None:
        self._state.target_lat = float(self.target_lat.value())
        self._state.target_lon = float(self.target_lon.value())
        self._state.target_alt_m = float(self.target_alt.value())
        self._recompute_bearing()
        self._update_ui()
        self._send_command_now()

    def _start_rx(self) -> None:
        if self._rx_thread is not None:
            return

        cfg = UdpListenConfig(bind_ip=self._cfg.orin_bind_ip, bind_port=int(self._cfg.orin_bind_port))
        self._rx_thread = UdpListenerThread(cfg)
        self._rx_thread.worker.gps_received.connect(self._on_gps_received)
        self._rx_thread.worker.status.connect(self._on_rx_status)
        self._rx_thread.start()

    def _stop_rx(self) -> None:
        if self._rx_thread is None:
            return

        self._rx_thread.stop()
        self._rx_thread.wait(1500)
        self._rx_thread = None

    def _on_rx_status(self, text: str) -> None:
        self.statusBar().showMessage(text)

    def _on_gps_received(self, lat: float, lon: float, alt_m: float, sender: str) -> None:
        self._state.current_lat = float(lat)
        self._state.current_lon = float(lon)
        self._state.current_alt_m = float(alt_m)
        self._state.last_sender = sender
        self._state.last_rx_unix = time.time()

        self._recompute_bearing()
        self._update_ui()
        self._send_command_now()

    def _recompute_bearing(self) -> None:
        if self._state.current_lat is None or self._state.current_lon is None:
            self._state.bearing_deg = None
            return

        try:
            self._state.bearing_deg = bearing_degrees(
                self._state.current_lat,
                self._state.current_lon,
                self._state.target_lat,
                self._state.target_lon,
            )
        except ValueError:
            self._state.bearing_deg = None

    def _build_command(self) -> Optional[str]:
        if self._state.bearing_deg is None:
            return None
        return f"AZ:{self._state.bearing_deg:.2f}"

    def _send_command_now(self) -> None:
        cmd = self._build_command()
        if not cmd:
            self.statusBar().showMessage("No command to send")
            return

        ok, msg = send_text(UdpDest(ip=self._cfg.teensy_ip, port=int(self._cfg.teensy_port)), cmd)
        self.statusBar().showMessage(msg)

        if not ok:
            # Keep it non-blocking while auto-sending.
            pass

    def _update_ui(self) -> None:
        if self._state.current_lat is None:
            self.current_lat.setText("-")
            self.current_lon.setText("-")
            self.current_alt.setText("-")
        else:
            self.current_lat.setText(f"{self._state.current_lat:.7f}")
            self.current_lon.setText(f"{self._state.current_lon:.7f}")
            self.current_alt.setText(f"{(self._state.current_alt_m or 0.0):.2f}")

        self.current_sender.setText(self._state.last_sender or "-")
        if self._state.last_rx_unix <= 0:
            self.current_age.setText("-")
        else:
            self.current_age.setText(f"{(time.time() - self._state.last_rx_unix):.1f}s ago")

        if self._state.bearing_deg is None:
            self.bearing_label.setText("-")
        else:
            self.bearing_label.setText(f"{self._state.bearing_deg:.2f}")

        # TX command is shown in the status bar when tracking/sending.

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._send_timer.stop()
        self._stop_rx()
        event.accept()
