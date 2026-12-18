# Changelog

## 0.3.0

- Added a generic History-safe CST macro bridge (`cst_history_*`) and restricted generic read-only calls.
- Added quasi-static microstrip synthesis helpers.
- Added generic band-pass specification evaluation including insertion loss, ripple, optional return loss and optional stopbands.
- Added bounded solver-backed parameter-case studies.
- Added the 1246 MHz interdigital-filter acceptance benchmark.
- Expanded unit tests to 22 passing tests.

## 0.2.0

- Expanded from a parameter/solver/result prototype into an engineering-oriented CST automation layer.
- Added project lifecycle, preflight and FD project initialization.
- Added environment, CAD, transforms, Boolean operations, selection/WCS, ports, excitations, mesh and monitors.
- Added material-library-first workflow and custom conductor support.
- Added FD/TD solver configuration.
- Added generic result access, Touchstone export and RF engineering metrics.
- Added unit tests and cleaned distributable layout.
- Raw History VBA is now explicitly opt-in through `CST_MCP_ENABLE_EXPERT_HISTORY`.

## 0.4.0

- Added historical S-parameter result-id access and exact-run retrieval/export.
- Added `cst_characterize_bandpass` with peak frequency, target-edge IL, worst-passband IL, minimum RL, relative 3 dB BW, and absolute -3 dB BW.
- Extended band-pass evaluation with optional center-frequency and bandwidth tolerances.
- Added center/BW/loss-aware optimization scoring for bounded parameter studies.
- Added `keep_best` and `confirm_best` handling so the best parameter set can be restored and freshly re-simulated.
- Added bounded engineering A/B scenarios for parameter/material diagnostics, including lossy vs loss-free studies.
- Added `cst_compare_bandpass_runs` for comparing already-computed solver runs without spending another solver run.
- Added `cst_finalize_bandpass_design`: apply final parameters → rebuild → fresh solve → evaluate → save CST → exact-result Touchstone.
- Fixed the workflow class of bug where a saved “best geometry” and a Touchstone file could refer to different solver states.
- Added 0.4 regression tests; total pure-Python test count is 28.
