# Ammeter QA Testing Framework

A configuration-driven Python QA framework for the supplied Greenlee, ENTES, and CIRCUTOR ammeter emulators. The project fixes the original emulator/client issues and adds repeatable sampling, statistical analysis, result archiving, visualization, error simulation, and optional reference-current accuracy assessment.

The implementation follows `Exam/ammeter-test-specification.md` and keeps the supplied ammeter infrastructure rather than replacing it.

## Features

### Required exercise functionality

- Unified interface for Greenlee, ENTES, and CIRCUTOR.
- Configurable measurement count, total test duration, and sampling frequency.
- Precise sampling based on absolute `time.perf_counter()` targets.
- Mean, median, sample standard deviation, minimum, and maximum current.
- Unique test IDs and metadata for every run.
- JSON result archiving, listing, and historical-result loading.
- Per-sample error reporting with configurable continue-on-error behavior.
- Console and file logging.
- Cross-platform Python implementation.

### Bonus functionality

- Configuration-driven testing through `config/config.yaml`.
- Per-device time-series visualization.
- Cross-device comparison plots.
- Precision/consistency ranking using coefficient of variation.
- Error simulation for timeout, malformed response, device error, and empty response.
- Optional known-reference accuracy assessment using bias, MAE, RMSE, and MAPE.
- Shared-reference simulation mode to demonstrate the accuracy workflow with the supplied random emulators.
- Unit tests for sampling, statistics, precision, and accuracy calculations.

## Dependencies

Only two external packages are used:

- `PyYAML` — configuration loading.
- `matplotlib` — required by the enabled visualization bonus.

The original dependency list also contained NumPy, SciPy, seaborn, and pandas. They are not needed by this implementation, so they were removed to satisfy the requirement to minimize external dependencies. Statistics are calculated with Python's standard-library `statistics` module.

## Setup

Run commands from the project root.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running the QA Framework

### Normal test run

```bash
python examples/run_tests.py
```

This is the main entry point. It automatically starts all three emulator servers, runs the configured test for every ammeter, prints statistics and the precision comparison, archives JSON/log output, and creates the enabled plots.

With the default configuration, every device is sampled 10 times at 2 Hz over 4.5 seconds. The first sample is at `t=0`, so 10 samples contain nine 0.5-second intervals.

### Emulator smoke test

```bash
python main.py
```

`main.py` starts the three emulators and requests one numeric measurement from each. This satisfies the exercise requirement to make the supplied script work and return ammeter data.

### Use already-running emulator servers

```bash
python examples/run_tests.py --no-start-emulators
```

Use this only when the three emulator ports are already running elsewhere.

## Bonus Demonstrations

### Error simulation

```bash
python examples/run_tests.py --simulate-errors
```

This enables the probabilities configured under `error_simulation`. Failures are deliberately injected and recorded in the result's `errors` array while the framework continues testing when configured to do so.

Error simulation remains disabled during an ordinary run because random failures should not make the standard demonstration appear broken.

### Accuracy assessment

```bash
python examples/run_tests.py --accuracy-demo
```

The supplied emulators normally generate unrelated random currents, so their raw outputs cannot be called "accurate" relative to one another without a known reference. The accuracy demo places all three around the configured shared reference current and calculates:

- bias,
- mean absolute error (MAE),
- root mean square error (RMSE),
- mean absolute percentage error (MAPE).

Devices are ranked primarily by RMSE and then MAE. Accuracy mode remains disabled in a standard run so normal random emulator behavior is preserved.

## Configuration

Edit `config/config.yaml`.

### Sampling

```yaml
testing:
  sampling:
    measurements_count: 10
    total_duration_seconds: 4.5
    sampling_frequency_hz: 2.0
```

At least two of the three sampling controls must be provided. If all three are provided, they must describe the same schedule. For `N` samples at frequency `f`, the duration is `(N - 1) / f` because the first sample occurs at time zero.

### Visualization

```yaml
analysis:
  visualization:
    enabled: true
    comparison_enabled: true
```

Normal runs create a time-series PNG for each ammeter plus comparison plots for mean ± standard deviation and coefficient of variation.

### Result management

```yaml
result_management:
  output_directory: "results"
  save_json: true
```

Runtime files are written under `results/`. Curated examples for submission are stored separately under `sample_results/` because `results/` is intentionally ignored by Git.

## Result Structure

Each archived JSON includes fields similar to:

```json
{
  "test_id": "20260822T100040_472291Z_greenlee_6b5af8a2",
  "ammeter_type": "greenlee",
  "status": "completed",
  "metadata": {
    "resolved_sample_count": 10,
    "resolved_interval_seconds": 0.5,
    "planned_duration_seconds": 4.5,
    "successful_measurements": 10,
    "failed_measurements": 0
  },
  "statistics": {
    "mean_current_amps": 0.0,
    "median_current_amps": 0.0,
    "standard_deviation_amps": 0.0,
    "minimum_current_amps": 0.0,
    "maximum_current_amps": 0.0
  },
  "samples": [],
  "errors": []
}
```

The numeric values above are only a structural example; real runs contain the emulator measurements.

## Historical Results

The framework can list and reload archived JSON results:

```python
from src.testing.test_framework import AmmeterTestFramework

framework = AmmeterTestFramework()
files = framework.list_archived_results()
old_result = framework.load_archived_result(files[0].as_posix())
```

Loaded result dictionaries can be supplied to the same precision/accuracy comparison methods used for current runs.

## Automated Tests

```bash
python -m unittest discover -s tests -v
```

The tests cover compatible and incompatible sampling schedules, derived sampling, required statistics, accuracy metrics, empty accuracy data, and relative-precision ranking.

## Project Structure

```text
Ammeters/                  Supplied/repaired TCP ammeter emulators and client
config/config.yaml         QA and emulator configuration
examples/run_tests.py      Main full QA runner and bonus CLI modes
src/testing/test_framework.py
                           Sampling, analysis, comparison, plots, archiving
src/utils/                 Configuration and logging helpers
tests/                     Unit tests
sample_results/            Curated normal/error/accuracy result examples
Exam/                      Original exercise specification
main.py                    Emulator smoke test returning one value per device
README.md                  Setup and usage
DESIGN_DECISIONS.md        Design/fix rationale
requirements.txt           Minimal external dependencies
```

## Ammeter Endpoints

| Ammeter | Port | Command | Supplied measurement model |
|---|---:|---|---|
| Greenlee | 5000 | `MEASURE_GREENLEE -get_measurement` | Ohm's law, `I = V / R` |
| ENTES | 5001 | `MEASURE_ENTES -get_data` | Hall-effect approximation, `I = B * K` |
| CIRCUTOR | 5002 | `MEASURE_CIRCUTOR -get_measurement` | Rogowski-style numerical integration |

## Supplied-Code Fixes

The main fixes made to the starter project were:

- aligned emulator ports and commands with the documented interface,
- corrected the CIRCUTOR command mismatch,
- changed the TCP client from print-only behavior to returning numeric `float` measurements,
- completed the original test-framework stub,
- completed logging and the example test runner,
- added explicit socket/protocol/value error handling.

See `DESIGN_DECISIONS.md` for the full rationale and bonus-design notes.
