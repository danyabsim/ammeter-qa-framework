import random
import socket
import threading
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


NOT_IMPLEMENTED_ERROR = "Subclasses must implement this member."


class AmmeterEmulatorBase(ABC):
    """Base TCP emulator shared by all ammeter implementations.

    Optional QA-only modes can inject transport/protocol failures or make all
    emulators measure the same configured reference current. Both modes are
    disabled by default so the supplied emulator behaviour stays unchanged.
    """

    host = "127.0.0.1"

    def __init__(
        self,
        port: int,
        error_simulation: Optional[Dict[str, Any]] = None,
        reference_simulation: Optional[Dict[str, Any]] = None,
    ):
        self.port = port
        self.error_simulation = error_simulation or {}
        self.reference_simulation = reference_simulation or {}
        seed = self.error_simulation.get("random_seed")
        self._fault_rng = random.Random(None if seed is None else int(seed) + port)

    def start_server(self) -> None:
        """Run the emulator until the hosting process exits."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((self.host, self.port))
            server.listen()
            print(f"{self.__class__.__name__} is running on port {self.port}")

            while True:
                conn, _ = server.accept()
                # One slow/timeout simulation must not block the whole emulator.
                threading.Thread(
                    target=self._handle_connection,
                    args=(conn,),
                    daemon=True,
                ).start()

    def _handle_connection(self, conn: socket.socket) -> None:
        with conn:
            data = conn.recv(1024)
            if not data:
                return

            if data != self.get_current_command:
                conn.sendall(b"ERROR:unsupported command")
                return

            fault = self._select_simulated_fault()
            if fault == "timeout":
                time.sleep(float(self.error_simulation.get("timeout_delay_seconds", 3.0)))
                return
            if fault == "malformed_response":
                conn.sendall(b"CURRENT=N/A")
                return
            if fault == "device_error":
                conn.sendall(b"ERROR:simulated device failure")
                return
            if fault == "empty_response":
                return

            try:
                current = self.measure_current()
                conn.sendall(f"{current:.12g}".encode("utf-8"))
            except Exception as exc:  # keep emulator alive if one measurement fails
                conn.sendall(f"ERROR:{exc}".encode("utf-8"))

    def _select_simulated_fault(self) -> Optional[str]:
        config = self.error_simulation
        if not config.get("enabled", False):
            return None

        probabilities = [
            ("timeout", float(config.get("timeout_probability", 0.0))),
            (
                "malformed_response",
                float(config.get("malformed_response_probability", 0.0)),
            ),
            ("device_error", float(config.get("device_error_probability", 0.0))),
            ("empty_response", float(config.get("empty_response_probability", 0.0))),
        ]
        total_probability = sum(probability for _, probability in probabilities)
        if total_probability > 1.0 + 1e-12:
            raise ValueError("Error simulation probabilities cannot sum to more than 1")

        draw = self._fault_rng.random()
        cumulative = 0.0
        for name, probability in probabilities:
            if probability < 0.0 or probability > 1.0:
                raise ValueError(f"Invalid {name} probability: {probability}")
            cumulative += probability
            if draw < cumulative:
                return name
        return None

    def simulated_reference_measurement(self) -> Optional[float]:
        """Return a noisy measurement around a shared reference, if enabled."""
        config = self.reference_simulation
        if not config.get("enabled", False):
            return None

        reference = float(config["reference_current_amps"])
        bias_percent = float(config.get("bias_percent", 0.0))
        noise_std_percent = float(config.get("noise_std_percent", 0.0))

        biased_value = reference * (1.0 + bias_percent / 100.0)
        noise_std = abs(reference) * abs(noise_std_percent) / 100.0
        value = random.gauss(biased_value, noise_std)
        return max(0.0, value)

    @property
    @abstractmethod
    def get_current_command(self) -> bytes:
        """Command accepted by the specific ammeter emulator."""
        raise NotImplementedError(NOT_IMPLEMENTED_ERROR)

    @abstractmethod
    def measure_current(self) -> float:
        """Return one current measurement in amperes."""
        raise NotImplementedError(NOT_IMPLEMENTED_ERROR)
