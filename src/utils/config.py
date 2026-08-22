from pathlib import Path
from typing import Any, Dict

import yaml


def load_config(config_path: str) -> Dict[str, Any]:
    """Load and validate the YAML configuration."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}

    if "testing" not in config or "sampling" not in config["testing"]:
        raise ValueError("Configuration must contain testing.sampling")
    if "ammeters" not in config or not config["ammeters"]:
        raise ValueError("Configuration must contain at least one ammeter")

    for name, ammeter in config["ammeters"].items():
        if "port" not in ammeter or "command" not in ammeter:
            raise ValueError(f"Ammeter {name!r} requires both port and command")

    error_simulation = config.get("error_simulation", {})
    probability_keys = (
        "timeout_probability",
        "malformed_response_probability",
        "device_error_probability",
        "empty_response_probability",
    )
    probabilities = [float(error_simulation.get(key, 0.0)) for key in probability_keys]
    if any(probability < 0.0 or probability > 1.0 for probability in probabilities):
        raise ValueError("Each error-simulation probability must be between 0 and 1")
    if sum(probabilities) > 1.0 + 1e-12:
        raise ValueError("Error-simulation probabilities cannot sum to more than 1")

    accuracy = config.get("analysis", {}).get("accuracy", {})
    if accuracy.get("enabled", False) or accuracy.get("simulate_shared_reference", False):
        if "reference_current_amps" not in accuracy:
            raise ValueError(
                "Accuracy/reference simulation requires reference_current_amps"
            )

    return config
