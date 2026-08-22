import threading
from typing import Any, Dict, List, Optional

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
from Ammeters.client import request_current_from_ammeter
from src.utils.config import load_config


AMMETER_CLASSES = {
    "greenlee": GreenleeAmmeter,
    "entes": EntesAmmeter,
    "circutor": CircutorAmmeter,
}


def _reference_profile(accuracy: Dict[str, Any], ammeter_name: str) -> Dict[str, Any]:
    enabled = bool(accuracy.get("simulate_shared_reference", False))
    profile = dict(accuracy.get("device_profiles", {}).get(ammeter_name, {}))
    profile["enabled"] = enabled
    if enabled:
        profile["reference_current_amps"] = float(accuracy["reference_current_amps"])
    return profile


def start_emulators(
    config_path: str = "config/config.yaml",
    error_simulation_override: Optional[Dict[str, Any]] = None,
    accuracy_override: Optional[Dict[str, Any]] = None,
) -> List[threading.Thread]:
    """Start every configured emulator in a daemon thread."""
    config = load_config(config_path)
    error_simulation = (
        error_simulation_override
        if error_simulation_override is not None
        else config.get("error_simulation", {})
    )
    accuracy = (
        accuracy_override
        if accuracy_override is not None
        else config.get("analysis", {}).get("accuracy", {})
    )
    threads = []

    for name, ammeter_class in AMMETER_CLASSES.items():
        ammeter_config = config["ammeters"][name]
        emulator = ammeter_class(
            int(ammeter_config["port"]),
            error_simulation=error_simulation,
            reference_simulation=_reference_profile(accuracy, name),
        )
        thread = threading.Thread(
            target=emulator.start_server,
            name=f"{name}-ammeter-emulator",
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    return threads


def request_one_measurement_each(config_path: str = "config/config.yaml") -> Dict[str, float]:
    """Request one real response from each running emulator."""
    config = load_config(config_path)
    measurements = {}

    for name, ammeter_config in config["ammeters"].items():
        measurements[name] = request_current_from_ammeter(
            port=int(ammeter_config["port"]),
            command=ammeter_config["command"].encode("utf-8"),
            retries=20,
            retry_delay_seconds=0.1,
        )

    return measurements


if __name__ == "__main__":
    start_emulators()
    measurements = request_one_measurement_each()

    print("\nMeasurements returned by the emulators:")
    for ammeter_name, current in measurements.items():
        print(f"  {ammeter_name:<8}: {current:.6f} A")
