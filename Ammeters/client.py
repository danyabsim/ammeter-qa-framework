import socket
import time


def request_current_from_ammeter(
    port: int,
    command: bytes,
    host: str = "127.0.0.1",
    timeout_seconds: float = 2.0,
    retries: int = 0,
    retry_delay_seconds: float = 0.1,
) -> float:
    """Request one measurement and return it as a float.

    Raises:
        ConnectionError: if the emulator cannot be reached.
        TimeoutError: if the emulator does not answer in time.
        RuntimeError: if the emulator returns an explicit error.
        ValueError: if the response is not a numeric measurement.
    """
    last_error = None

    for attempt in range(retries + 1):
        try:
            with socket.create_connection((host, port), timeout=timeout_seconds) as sock:
                sock.settimeout(timeout_seconds)
                sock.sendall(command)
                data = sock.recv(1024)

            if not data:
                raise RuntimeError("No data received from ammeter")

            response = data.decode("utf-8").strip()
            if response.startswith("ERROR:"):
                raise RuntimeError(response.removeprefix("ERROR:").strip())

            try:
                return float(response)
            except ValueError as exc:
                raise ValueError(f"Invalid ammeter response: {response!r}") from exc

        except socket.timeout as exc:
            last_error = TimeoutError(
                f"Timed out waiting for ammeter on {host}:{port}"
            )
        except OSError as exc:
            last_error = ConnectionError(
                f"Could not connect to ammeter on {host}:{port}: {exc}"
            )

        if attempt < retries:
            time.sleep(retry_delay_seconds)

    raise last_error
