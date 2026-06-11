from __future__ import annotations

import json
import socket
import threading
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from .geo import LatLonAlt, is_valid_lat_lon


@dataclass(frozen=True)
class UdpListenConfig:
    bind_ip: str = "0.0.0.0"
    bind_port: int = 5005
    max_datagram_bytes: int = 2048


def _try_parse_gps(payload: bytes) -> Optional[LatLonAlt]:
    """Accepts JSON {lat,lon,alt?} or CSV 'lat,lon[,alt]'. Altitude meters."""
    text = payload.decode("utf-8", errors="replace").strip()
    if not text:
        return None

    if text.startswith("{") and text.endswith("}"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            return None

        try:
            lat = float(obj["lat"])
            lon = float(obj["lon"])
            alt = float(obj.get("alt", obj.get("alt_m", 0.0)))
        except (KeyError, TypeError, ValueError):
            return None

        if not is_valid_lat_lon(lat, lon):
            return None
        return LatLonAlt(lat=lat, lon=lon, alt_m=alt)

    parts = [p.strip() for p in text.split(",")]
    if len(parts) not in (2, 3):
        return None

    try:
        lat = float(parts[0])
        lon = float(parts[1])
        alt = float(parts[2]) if len(parts) == 3 else 0.0
    except ValueError:
        return None

    if not is_valid_lat_lon(lat, lon):
        return None
    return LatLonAlt(lat=lat, lon=lon, alt_m=alt)


class UdpListenerWorker(QObject):
    gps_received = pyqtSignal(float, float, float, str)  # lat, lon, alt_m, sender
    status = pyqtSignal(str)

    def __init__(self, config: UdpListenConfig):
        super().__init__()
        self._config = config
        self._stop_event = threading.Event()
        self._sock: Optional[socket.socket] = None

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass

    def run(self) -> None:
        cfg = self._config
        self.status.emit(f"UDP listening on {cfg.bind_ip}:{cfg.bind_port}...")

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock = sock
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((cfg.bind_ip, cfg.bind_port))
            sock.settimeout(0.5)
            self.status.emit("UDP RX running")

            while not self._stop_event.is_set():
                try:
                    data, (ip, port) = sock.recvfrom(cfg.max_datagram_bytes)
                except socket.timeout:
                    continue
                except OSError:
                    break

                point = _try_parse_gps(data)
                if point is None:
                    continue

                self.gps_received.emit(point.lat, point.lon, point.alt_m, f"{ip}:{port}")

        finally:
            try:
                sock.close()
            except OSError:
                pass
            self._sock = None
            self.status.emit("UDP RX stopped")


class UdpListenerThread(QThread):
    def __init__(self, config: UdpListenConfig):
        super().__init__()
        self.worker = UdpListenerWorker(config)

    def run(self) -> None:
        self.worker.run()

    def stop(self) -> None:
        self.worker.stop()
