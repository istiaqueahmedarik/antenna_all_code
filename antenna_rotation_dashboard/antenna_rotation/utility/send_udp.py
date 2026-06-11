from __future__ import annotations

import socket
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class UdpDest:
    ip: str
    port: int


def send_text(dest: UdpDest, text: str) -> Tuple[bool, str]:
    payload = (text.strip() + "\n").encode("utf-8")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(payload, (dest.ip, dest.port))
        return True, f"Sent '{text.strip()}' to {dest.ip}:{dest.port}"
    except OSError as e:
        return False, f"Send failed: {e}"
