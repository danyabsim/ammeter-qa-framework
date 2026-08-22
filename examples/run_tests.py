import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from main import start_emulators
from src.testing.test_framework import AmmeterTestFramework


def main() -> None:
    parser = argparse.ArgumentParser(description="Run configured ammeter QA tests")
    parser.add_argument(
        "--no-start-emulators",
        action="store_true",
        help="Use ammeter servers that are already running",
    )
    parser.add_argument(
        "--simulate-errors",
        action="store_true",
        help="Enable configured timeout/protocol/device error injection",
    )
    parser.add_argument(
        "--accuracy-demo",
        action="store_true",
        help="Use the shared configured reference current so accuracy can be measured",
    )
    args = parser.parse_args()

    framework = AmmeterTestFramework()
    if args.simulate_errors:
        framework.config.setdefault("error_simulation", {})["enabled"] = True

    accuracy = framework.config.setdefault("analysis", {}).setdefault("accuracy", {})
    if args.accuracy_demo:
        accuracy["enabled"] = True
        accuracy["simulate_shared_reference"] = True

    if not args.no_start_emulators:
        start_emulators(
            error_simulation_override=framework.config.get("error_simulation", {}),
            accuracy_override=accuracy,
        )

    results = framework.run_all()

    for ammeter_type, result in results.items():
        stats = result["statistics"]
        print(f"\nResults for {ammeter_type}:")
        print(f"  status: {result['status']}")
        print(f"  samples: {result['metadata']['successful_measurements']}")
        print(f"  failures: {result['metadata']['failed_measurements']}")
        if stats["mean_current_amps"] is not None:
            print(f"  mean: {stats['mean_current_amps']:.6f} A")
            print(f"  median: {stats['median_current_amps']:.6f} A")
            print(f"  std dev: {stats['standard_deviation_amps']:.6f} A")
            print(
                f"  min/max: {stats['minimum_current_amps']:.6f} / "
                f"{stats['maximum_current_amps']:.6f} A"
            )
        print(f"  archived: {result.get('result_file', 'disabled')}")

    print("\nRelative precision comparison (lower coefficient is more consistent):")
    print(json.dumps(framework.compare_precision(results), indent=2))

    if accuracy.get("enabled", False):
        print("\nAccuracy comparison against configured reference (lower RMSE is better):")
        print(json.dumps(framework.compare_accuracy(results), indent=2))


if __name__ == "__main__":
    main()
