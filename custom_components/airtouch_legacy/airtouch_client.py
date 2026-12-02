from __future__ import annotations

import socket
import time
import threading

from .const import DEFAULT_PORT
from .airtouch_protocol import AirTouchFrame


class AirTouchClient:
    def __init__(self, host: str, port: int = DEFAULT_PORT) -> None:
        self.host = host
        self.port = port
        self.sock = None
        self._lock = threading.RLock()

    def connect(self) -> None:
        self.close()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(2.0)
        self.sock.connect((self.host, self.port))

    def close(self) -> None:
        with self._lock:
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
            self.sock = None

    def ensure_connected(self) -> None:
        if self.sock is None:
            self.connect()

    def send(self, payload: bytes) -> None:
        self.ensure_connected()
        self.sock.sendall(payload)

    def send_init(self) -> None:
        self.send(AirTouchFrame.build_init_packet())

    def read_frame(self, window: float = 1.5) -> bytes:
        self.ensure_connected()
        self.sock.settimeout(0.2)
        deadline = time.monotonic() + window
        chunks = []
        while time.monotonic() < deadline:
            try:
                data = self.sock.recv(4096)
                if not data:
                    self.close()
                    break
                chunks.append(data)
            except socket.timeout:
                continue
        return b"".join(chunks)

    def fetch_state(self) -> dict:
        with self._lock:
            for attempt in range(2):
                try:
                    self.send_init()
                    return AirTouchFrame.parse_state(self.read_frame())
                except (OSError, ValueError):
                    self.close()
                    if attempt:
                        raise
                    time.sleep(0.5)

    def set_damper_absolute(self, zone: int, target_percent: int) -> dict:
        if zone not in range(6) or target_percent not in range(0, 101, 10):
            raise ValueError("Invalid zone or target")
        with self._lock:
            try:
                state = self.fetch_state()
                for _ in range(10):
                    current = state["zones"][zone]["damper"]
                    if current == target_percent:
                        return state
                    direction = "up" if target_percent > current else "down"
                    expected = current + (10 if direction == "up" else -10)
                    self.send(AirTouchFrame.build_damper_step(zone, direction))
                    time.sleep(0.15)
                    state = self.fetch_state()
                    if state["zones"][zone]["damper"] != expected:
                        raise ValueError("Unexpected damper readback; stopped without replaying command")
                return state
            except (OSError, ValueError):
                self.close()
                raise
