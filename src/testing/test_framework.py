import json
import math
import statistics
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from Ammeters.client import request_current_from_ammeter
from src.utils.config import load_config
from src.utils.logger import TestLogger


class AmmeterTestFramework:
    """Configuration-driven sampling, analysis, and result archiving framework."""

    def __init__(self, config_path: str = "config/config.yaml"):
        self.config_path = config_path
        self.config = load_config(config_path)

    def run_test(self, ammeter_type: str) -> Dict[str, Any]:
        ammeter_type = ammeter_type.lower().strip()
        if ammeter_type not in self.config["ammeters"]:
            supported = ", ".join(sorted(self.config["ammeters"]))
            raise ValueError(
                f"Unsupported ammeter type {ammeter_type!r}. Supported: {supported}"
            )

        ammeter_config = self.config["ammeters"][ammeter_type]
        testing_config = self.config["testing"]
        sampling = testing_config["sampling"]
        sample_count, interval_seconds, planned_duration = self._resolve_sampling(sampling)

        test_id = self._new_test_id(ammeter_type)
        output_directory = Path(
            self.config.get("result_management", {}).get("output_directory", "results")
        )
        logger = TestLogger(test_id, str(output_directory / "logs"))
        logger.info(
            f"Starting {ammeter_type} test: {sample_count} measurements, "
            f"interval={interval_seconds:.6f}s"
        )

        samples: List[Dict[str, Any]] = []
        errors: List[Dict[str, Any]] = []
        start_perf = time.perf_counter()
        start_utc = datetime.now(timezone.utc)
        continue_on_error = bool(
            testing_config.get("continue_on_measurement_error", True)
        )
        timeout_seconds = float(testing_config.get("client_timeout_seconds", 2.0))
        retries = int(testing_config.get("client_retries", 0))

        for index in range(sample_count):
            target_time = start_perf + (index * interval_seconds)
            remaining = target_time - time.perf_counter()
            if remaining > 0:
                time.sleep(remaining)

            elapsed = time.perf_counter() - start_perf
            timestamp = datetime.now(timezone.utc).isoformat()

            try:
                value = request_current_from_ammeter(
                    port=int(ammeter_config["port"]),
                    command=ammeter_config["command"].encode("utf-8"),
                    timeout_seconds=timeout_seconds,
                    retries=retries,
                )
                samples.append(
                    {
                        "index": index + 1,
                        "timestamp_utc": timestamp,
                        "elapsed_seconds": round(elapsed, 6),
                        "current_amps": value,
                    }
                )
                logger.debug(f"Sample {index + 1}: {value:.12g} A")
            except (ConnectionError, TimeoutError, RuntimeError, ValueError) as exc:
                error = {
                    "index": index + 1,
                    "timestamp_utc": timestamp,
                    "elapsed_seconds": round(elapsed, 6),
                    "error": str(exc),
                    "error_type": type(exc).__name__,
                }
                errors.append(error)
                logger.error(f"Sample {index + 1} failed: {exc}")
                if not continue_on_error:
                    break

        end_utc = datetime.now(timezone.utc)
        actual_duration = time.perf_counter() - start_perf
        values = [sample["current_amps"] for sample in samples]
        statistics_result = self._calculate_statistics(values)
        reference_current = self._configured_reference_current()
        accuracy_result = (
            self._calculate_accuracy(values, reference_current)
            if reference_current is not None
            else None
        )

        result: Dict[str, Any] = {
            "test_id": test_id,
            "ammeter_type": ammeter_type,
            "status": "completed"
            if samples and not errors
            else ("completed_with_errors" if samples else "failed"),
            "metadata": {
                "started_at_utc": start_utc.isoformat(),
                "finished_at_utc": end_utc.isoformat(),
                "port": int(ammeter_config["port"]),
                "command": ammeter_config["command"],
                "requested_sampling": sampling,
                "resolved_sample_count": sample_count,
                "resolved_interval_seconds": round(interval_seconds, 6),
                "planned_duration_seconds": round(planned_duration, 6),
                "actual_duration_seconds": round(actual_duration, 6),
                "successful_measurements": len(samples),
                "failed_measurements": len(errors),
                "client_timeout_seconds": timeout_seconds,
                "client_retries": retries,
                "error_simulation_enabled": bool(
                    self.config.get("error_simulation", {}).get("enabled", False)
                ),
            },
            "statistics": statistics_result,
            "accuracy": accuracy_result,
            "samples": samples,
            "errors": errors,
        }

        result_path = self._archive_result(result)
        if result_path is not None:
            result["result_file"] = str(result_path)

        plot_path = self._create_visualization(result)
        if plot_path is not None:
            result["plot_file"] = str(plot_path)

        logger.info(
            f"Finished {ammeter_type} test: {len(samples)} successful, "
            f"{len(errors)} failed"
        )
        return result

    def run_all(self) -> Dict[str, Dict[str, Any]]:
        """Run the same configured test for every configured ammeter."""
        results = {
            ammeter_type: self.run_test(ammeter_type)
            for ammeter_type in self.config["ammeters"]
        }
        comparison_paths = self._create_comparison_visualizations(results)
        if comparison_paths:
            for result in results.values():
                result["comparison_plots"] = [str(path) for path in comparison_paths]
        return results

    def list_archived_results(self) -> List[Path]:
        """Return archived result JSON files, newest first."""
        output_directory = Path(
            self.config.get("result_management", {}).get("output_directory", "results")
        )
        if not output_directory.exists():
            return []
        return sorted(
            output_directory.glob("*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

    def load_archived_result(self, test_id_or_path: str) -> Dict[str, Any]:
        """Load one archived test by test id or JSON file path."""
        candidate = Path(test_id_or_path)
        if not candidate.exists():
            output_directory = Path(
                self.config.get("result_management", {}).get(
                    "output_directory", "results"
                )
            )
            candidate = output_directory / f"{test_id_or_path}.json"

        if not candidate.exists():
            raise FileNotFoundError(f"Archived result not found: {test_id_or_path}")

        with candidate.open("r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def compare_precision(results: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rank ammeters by relative spread (precision, not absolute accuracy)."""
        comparison = []
        for ammeter_type, result in results.items():
            stats = result.get("statistics") or {}
            mean = stats.get("mean_current_amps")
            stddev = stats.get("standard_deviation_amps")
            if mean in (None, 0) or stddev is None:
                relative_stddev = None
            else:
                relative_stddev = abs(stddev / mean)

            comparison.append(
                {
                    "ammeter_type": ammeter_type,
                    "mean_current_amps": mean,
                    "standard_deviation_amps": stddev,
                    "coefficient_of_variation": relative_stddev,
                }
            )

        comparison.sort(
            key=lambda row: (
                row["coefficient_of_variation"] is None,
                row["coefficient_of_variation"]
                if row["coefficient_of_variation"] is not None
                else math.inf,
            )
        )
        return comparison

    def compare_accuracy(
        self,
        results: Dict[str, Dict[str, Any]],
        reference_current_amps: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Rank ammeters against a known reference current using RMSE then MAE."""
        reference = (
            float(reference_current_amps)
            if reference_current_amps is not None
            else self._configured_reference_current()
        )
        if reference is None:
            raise ValueError(
                "Accuracy comparison requires analysis.accuracy.enabled=true and "
                "a reference_current_amps value, or an explicit reference argument"
            )

        comparison = []
        for ammeter_type, result in results.items():
            values = [sample["current_amps"] for sample in result.get("samples", [])]
            metrics = self._calculate_accuracy(values, reference)
            comparison.append({"ammeter_type": ammeter_type, **metrics})

        comparison.sort(
            key=lambda row: (
                row["rmse_amps"] is None,
                row["rmse_amps"] if row["rmse_amps"] is not None else math.inf,
                row["mean_absolute_error_amps"]
                if row["mean_absolute_error_amps"] is not None
                else math.inf,
            )
        )
        return comparison

    def _configured_reference_current(self) -> Optional[float]:
        accuracy = self.config.get("analysis", {}).get("accuracy", {})
        if not accuracy.get("enabled", False):
            return None
        reference = accuracy.get("reference_current_amps")
        if reference is None:
            raise ValueError(
                "analysis.accuracy.enabled is true but reference_current_amps is missing"
            )
        return float(reference)

    @staticmethod
    def _calculate_accuracy(
        values: Iterable[float], reference_current_amps: float
    ) -> Dict[str, Optional[float]]:
        values = list(values)
        reference = float(reference_current_amps)
        if not values:
            return {
                "reference_current_amps": reference,
                "bias_amps": None,
                "mean_absolute_error_amps": None,
                "rmse_amps": None,
                "mean_absolute_percentage_error_percent": None,
            }

        errors = [value - reference for value in values]
        absolute_errors = [abs(error) for error in errors]
        squared_errors = [error * error for error in errors]
        mape = (
            statistics.fmean(absolute_errors) / abs(reference) * 100.0
            if reference != 0
            else None
        )
        return {
            "reference_current_amps": reference,
            "bias_amps": statistics.fmean(errors),
            "mean_absolute_error_amps": statistics.fmean(absolute_errors),
            "rmse_amps": math.sqrt(statistics.fmean(squared_errors)),
            "mean_absolute_percentage_error_percent": mape,
        }

    @staticmethod
    def _resolve_sampling(sampling: Dict[str, Any]) -> Tuple[int, float, float]:
        raw_count = sampling.get("measurements_count")
        raw_duration = sampling.get("total_duration_seconds")
        raw_frequency = sampling.get("sampling_frequency_hz")

        count: Optional[int] = int(raw_count) if raw_count is not None else None
        duration: Optional[float] = (
            float(raw_duration) if raw_duration is not None else None
        )
        frequency: Optional[float] = (
            float(raw_frequency) if raw_frequency is not None else None
        )

        if count is not None and count <= 0:
            raise ValueError("measurements_count must be greater than 0")
        if duration is not None and duration < 0:
            raise ValueError("total_duration_seconds cannot be negative")
        if frequency is not None and frequency <= 0:
            raise ValueError("sampling_frequency_hz must be greater than 0")

        configured = sum(value is not None for value in (count, duration, frequency))
        if configured < 2:
            raise ValueError(
                "Configure at least two sampling values: measurements_count, "
                "total_duration_seconds, sampling_frequency_hz"
            )

        if count is None:
            count = int(math.floor(duration * frequency + 1e-9)) + 1
            count = max(1, count)

        if frequency is not None:
            interval = 1.0 / frequency if count > 1 else 0.0
        else:
            interval = duration / (count - 1) if count > 1 else 0.0

        planned_duration = interval * max(0, count - 1)

        # When all three controls are supplied they describe the same schedule and
        # therefore must agree in both directions.  For example, 10 samples at
        # 2 Hz spans 4.5 seconds because the first sample is taken at t=0.
        if configured == 3 and not math.isclose(
            planned_duration, duration, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError(
                "Sampling configuration is inconsistent: measurements_count, "
                "total_duration_seconds, and sampling_frequency_hz do not describe "
                "the same sampling schedule"
            )

        return count, interval, planned_duration

    @staticmethod
    def _calculate_statistics(values: Iterable[float]) -> Dict[str, Optional[float]]:
        values = list(values)
        if not values:
            return {
                "mean_current_amps": None,
                "median_current_amps": None,
                "standard_deviation_amps": None,
                "minimum_current_amps": None,
                "maximum_current_amps": None,
            }

        return {
            "mean_current_amps": statistics.fmean(values),
            "median_current_amps": statistics.median(values),
            "standard_deviation_amps": (
                statistics.stdev(values) if len(values) > 1 else 0.0
            ),
            "minimum_current_amps": min(values),
            "maximum_current_amps": max(values),
        }

    @staticmethod
    def _new_test_id(ammeter_type: str) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        return f"{timestamp}_{ammeter_type}_{uuid.uuid4().hex[:8]}"

    def _archive_result(self, result: Dict[str, Any]) -> Optional[Path]:
        management = self.config.get("result_management", {})
        if not management.get("save_json", True):
            return None

        output_directory = Path(management.get("output_directory", "results"))
        output_directory.mkdir(parents=True, exist_ok=True)
        result_path = output_directory / f"{result['test_id']}.json"

        with result_path.open("w", encoding="utf-8") as file:
            json.dump(result, file, indent=2, ensure_ascii=False)

        return result_path

    def _visualization_config(self) -> Dict[str, Any]:
        return self.config.get("analysis", {}).get("visualization", {})

    @staticmethod
    def _load_matplotlib():
        try:
            import matplotlib.pyplot as plt
        except ImportError as exc:
            raise RuntimeError(
                "Visualization is enabled, but matplotlib is not installed. "
                "Install project dependencies with: pip install -r requirements.txt"
            ) from exc
        return plt

    def _create_visualization(self, result: Dict[str, Any]) -> Optional[Path]:
        visualization = self._visualization_config()
        if not visualization.get("enabled", False) or not result["samples"]:
            return None

        plt = self._load_matplotlib()
        output_directory = Path(
            self.config.get("result_management", {}).get("output_directory", "results")
        )
        output_directory.mkdir(parents=True, exist_ok=True)
        plot_path = output_directory / f"{result['test_id']}.png"

        elapsed = [sample["elapsed_seconds"] for sample in result["samples"]]
        currents = [sample["current_amps"] for sample in result["samples"]]

        plt.figure()
        plt.plot(elapsed, currents, marker="o")
        plt.title(f"{result['ammeter_type'].title()} current measurements")
        plt.xlabel("Elapsed time (s)")
        plt.ylabel("Current (A)")
        plt.grid(True)
        plt.tight_layout()
        plt.savefig(plot_path)
        plt.close()
        return plot_path

    def _create_comparison_visualizations(
        self, results: Dict[str, Dict[str, Any]]
    ) -> List[Path]:
        visualization = self._visualization_config()
        if not visualization.get("comparison_enabled", False):
            return []

        precision = [
            row
            for row in self.compare_precision(results)
            if row["coefficient_of_variation"] is not None
        ]
        if not precision:
            return []

        plt = self._load_matplotlib()
        output_directory = Path(
            self.config.get("result_management", {}).get("output_directory", "results")
        )
        output_directory.mkdir(parents=True, exist_ok=True)
        batch_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        paths: List[Path] = []

        # Advanced comparison #1: mean with standard-deviation error bars.
        labels = [row["ammeter_type"].title() for row in precision]
        means = [row["mean_current_amps"] for row in precision]
        stddevs = [row["standard_deviation_amps"] for row in precision]
        mean_path = output_directory / f"{batch_id}_mean_stddev_comparison.png"
        plt.figure()
        plt.errorbar(labels, means, yerr=stddevs, fmt="o", capsize=5)
        plt.title("Ammeter mean current with standard deviation")
        plt.ylabel("Current (A)")
        plt.tight_layout()
        plt.savefig(mean_path)
        plt.close()
        paths.append(mean_path)

        # Advanced comparison #2: normalized precision/consistency comparison.
        cv_path = output_directory / f"{batch_id}_precision_comparison.png"
        cvs = [row["coefficient_of_variation"] for row in precision]
        plt.figure()
        plt.bar(labels, cvs)
        plt.title("Relative measurement spread (lower is more consistent)")
        plt.ylabel("Coefficient of variation")
        plt.tight_layout()
        plt.savefig(cv_path)
        plt.close()
        paths.append(cv_path)

        return paths
