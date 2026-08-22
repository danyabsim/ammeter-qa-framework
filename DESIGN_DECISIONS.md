# Design Decisions and Supplied-Code Fixes

## Scope

The implementation follows `Exam/ammeter-test-specification.md`. The supplied emulator infrastructure was repaired and extended rather than replaced. Normal runs keep the original random measurement models, while fault injection and synthetic known-reference accuracy remain explicit opt-in demo modes. Visualization and consistency reporting are enabled by default and remain configurable.

## Supplied-Code Fixes

### `main.py`

The original request calls were commented out and used ports/commands inconsistent with the README. `main.py` now starts all three configured emulators and returns one numeric measurement from each.

### Port mismatch

The documented ports are Greenlee 5000, ENTES 5001, and CIRCUTOR 5002. The project now uses those values consistently through `config/config.yaml`.

### CIRCUTOR command mismatch

The supplied CIRCUTOR implementation expected an extra `-current` token that was not documented. It now accepts `MEASURE_CIRCUTOR -get_measurement`, matching the README/specification.

### Client did not return data

The original TCP client only printed bytes. It now returns `float` data and raises clear `ConnectionError`, `TimeoutError`, `RuntimeError`, or `ValueError` failures for the framework to report.

### Incomplete test framework

The original test method was a stub. `AmmeterTestFramework` now provides unified testing, configurable sampling, statistics, result archiving/retrieval, error recording, configurable plotting, precision comparison, and optional known-reference accuracy assessment.

### Logger and example runner

The logger now writes formatted console and per-test file output. The example runner now executes all devices and includes CLI switches for the bonus demonstrations.

### Dependency reduction

The project uses only two external dependencies: `PyYAML` for configuration loading and `matplotlib` for the enabled visualization/reporting features. The standard-library `statistics` and `unittest` modules are used for analysis and tests. NumPy, SciPy, pandas, and seaborn from the starter dependency list were removed because the implemented functionality does not require them.

## Sampling Design

At least two of measurement count, total duration, and frequency must be configured. When all three are present, compatibility is checked. The first sample is scheduled at test time zero; subsequent samples use absolute `time.perf_counter()` targets. This reduces cumulative drift compared with sleeping a fixed interval after every completed request.

## Statistical Design

Successful numeric samples are used to calculate:

- arithmetic mean
- median
- sample standard deviation
- minimum
- maximum

Failed samples remain in the error list and are not silently substituted with zero. If all samples fail, statistical values are stored as `null`.

## Result Management

Each run ID combines a UTC timestamp, ammeter name, and short UUID suffix. JSON archives include sampling configuration, timing metadata, raw samples, errors, statistics, and optional accuracy data. Historical files can be listed and loaded through the framework API.

## Error Handling and Simulation

Normal client failures are handled explicitly rather than through a blanket exception path. The optional emulator error simulator can inject:

- response timeout
- malformed numeric response
- explicit device error
- empty response

Each accepted socket is handled independently so a simulated timeout does not block the emulator from accepting other requests. Error injection is disabled by default.

## Precision vs. Accuracy

The supplied emulators produce unrelated random measurements using different models. Therefore, comparing their raw means cannot establish absolute accuracy without a known reference current.

The default comparison uses coefficient of variation as a relative precision/consistency measure.

When a known reference is available, the optional accuracy mode calculates bias, MAE, RMSE, and MAPE and ranks devices by RMSE/MAE. A QA-only `simulate_shared_reference` mode is included so this logic can be demonstrated with the supplied emulators. It is not used in normal runs.

## Visualization

Visualization is enabled by default and can still be disabled through `config/config.yaml`. `matplotlib` generates per-device time-series plots, and the comparison visualization adds:

- mean current with standard-deviation error bars
- coefficient-of-variation comparison

## Cross-Platform Choices

The implementation uses Python standard-library networking, threading, timing, JSON, logging, pathlib, statistics, and unittest functionality. No platform-specific paths or shell commands are required by the application.
