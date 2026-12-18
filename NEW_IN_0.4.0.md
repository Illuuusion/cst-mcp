# New in cst-mcp 0.4.0 — RF optimization integrity and diagnostics

Version 0.4.0 is driven by the first full autonomous interdigital-filter benchmark. The first run successfully built, simulated and iterated the model, but exposed three workflow weaknesses:

1. the best candidate was selected mostly by insertion loss rather than simultaneous center-frequency / bandwidth / loss error;
2. the saved `best_geometry.cst` had not been re-simulated after restoring the best parameters, so its geometry and the exported Touchstone did not represent one confirmed solver state;
3. the agent had no compact way to compare lossy and loss-free runs to distinguish dissipative loss from mismatch/coupling loss.

0.4.0 addresses those issues directly.

## New tools

- `cst_characterize_bandpass`
  - nearby S21 peak and center-frequency error;
  - exact lower/upper target-edge losses;
  - worst in-band insertion loss and frequency;
  - minimum in-band return loss and frequency;
  - relative-to-peak 3 dB bandwidth;
  - absolute -3 dB bandwidth.

- `cst_get_sparameter_run_ids`
  - exposes historical CST result ids for comparison and provenance.

- `cst_compare_bandpass_runs`
  - compares two already-computed result ids without another solver run.
  - intended for lossy vs loss-free and coarse-vs-refined mesh diagnostics.

- `cst_run_bandpass_scenarios`
  - bounded 1..4 scenario A/B study;
  - scenario can change parameters and solid material assignments;
  - designed for loss-budget experiments such as RO4003C/Copper vs loss-free dielectric/PEC.

- `cst_finalize_bandpass_design`
  - applies final parameters;
  - rebuilds;
  - performs a fresh solver run;
  - evaluates the specification;
  - saves the CST project;
  - exports Touchstone pinned to the exact same `result_id`.

## Improved existing tools

`cst_evaluate_bandpass_spec` now optionally checks center-frequency and bandwidth tolerances in addition to exact target-band insertion loss, return loss, ripple and stopbands.

`cst_run_bandpass_parameter_cases` now ranks candidates using center-frequency error, bandwidth error and insertion-loss excess. It can keep and optionally re-solve the best candidate using `keep_best` / `confirm_best`.

`cst_get_sparameter`, `cst_get_complex_result`, and `cst_export_touchstone` can select an exact historical CST `result_id`.

## Engineering rule added in 0.4.0

A geometry is not a verified final design merely because its parameters were restored or saved. A final design must be:

```text
apply best parameters
→ rebuild
→ fresh solver run
→ evaluate
→ save CST
→ export Touchstone from same result_id
```

Use `cst_finalize_bandpass_design` for this sequence.
