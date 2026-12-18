# cst-mcp 0.4.0 release note

This release is based on the first real autonomous CST benchmark rather than hypothetical API coverage.

The benchmark completed eight EM solver runs for a 1246 MHz interdigital microstrip band-pass filter but did not meet the 1.2 dB insertion-loss target. More importantly for the MCP architecture, it revealed that candidate ranking, diagnostics, and final-artifact provenance needed to be stronger.

## What 0.4.0 fixes

- Candidate ranking now accounts for center-frequency error, bandwidth error, and insertion-loss excess rather than mostly insertion loss.
- Historical CST result ids can be inspected and reused.
- Lossy and idealized runs can be compared without rerunning when their result ids already exist.
- Parameter/material A/B scenarios support loss-budget diagnosis.
- Best-case parameter studies can optionally restore **and re-solve** the best candidate.
- Final CST and Touchstone artifacts can be produced by one tool from one fresh solver result.
- Band-pass characterization explicitly distinguishes relative-to-peak 3 dB BW from absolute -3 dB BW.

## Verification performed here

- Python compilation: passed.
- Pure-Python unit suite: **28 passed**.
- Live CST 2026 integration still requires Windows smoke testing because this environment does not contain a licensed CST installation.

## Recommended first Windows smoke test

After installing 0.4.0 and restarting Codex:

1. `cst_get_sparameter_run_ids`
2. `cst_characterize_bandpass` on the existing filter result
3. `cst_compare_bandpass_runs` if two historical runs are available
4. one two-case `cst_run_bandpass_parameter_cases(..., confirm_best=True)` test
5. `cst_finalize_bandpass_design` on a disposable project path

Do not overwrite the only copy of an engineering project during the first smoke test.
