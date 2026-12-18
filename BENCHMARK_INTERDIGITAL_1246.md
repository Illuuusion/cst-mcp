# Acceptance benchmark — interdigital microstrip band-pass filter at 1246 MHz

This benchmark is a device-level acceptance test above the generic MCP core. The MCP does not hard-code this topology; the engineering agent must synthesize, model, simulate, diagnose and iterate using generic CST/RF tools.

## Required electrical target

- Device: microstrip interdigital / opposing-finger band-pass filter.
- Center frequency: **1246 MHz**.
- Required passband width: **5.6875 MHz**.
- Required passband lower edge: **1243.15625 MHz**.
- Required passband upper edge: **1248.84375 MHz**.
- Maximum insertion loss anywhere in the required passband: **1.2 dB**.
- Two nominal 50 Ω ports.

The original brief does not specify return loss, stop-band rejection, filter order, ripple class, physical envelope or manufacturing constraints. Those should be added for a production design.

## First autonomous benchmark observation

The first full agent run completed eight solver iterations and demonstrated the end-to-end pipeline. Its best reported candidate was approximately:

- Rogers RO4003C (lossy), h = 0.813 mm;
- 5 resonators;
- resonator length 36.7 mm;
- resonator width 1.2 mm;
- resonator gap / pitch 0.6 / 1.8 mm;
- feed width / coupling gap 1.833 / 0.25 mm;
- S21 peak near 1242.75 MHz;
- reported -3 dB bandwidth about 15.72 MHz;
- worst insertion loss in the required band about 2.71 dB;
- insertion loss at 1246 MHz about 2.37 dB;
- minimum return loss in the required band about 9.07 dB.

That run did **not** pass the specification. It also exposed an automation-integrity issue: the best geometry was restored and saved without a final confirming solver run, while the Touchstone file belonged to another iteration. Version 0.4.0 explicitly prevents that workflow error through `cst_finalize_bandpass_design`.

## 0.4 diagnostic workflow

Do not jump directly into another multidimensional sweep. Use staged engineering diagnosis:

```text
baseline confirmed solve
→ characterize center/BW/edge IL/RL
→ lossy vs loss-free A/B run
→ tune resonator length for center frequency
→ tune inter-resonator coupling for bandwidth
→ tune input/output coupling for matching and IL
→ tighten mesh / verify convergence
→ final confirmed solve
→ save CST + exact-run Touchstone
```

### 1. Characterize current result

```text
cst_characterize_bandpass(
    center_frequency=1246,
    bandwidth=5.6875,
    frequency_unit="MHz"
)
```

This reports both relative-to-peak 3 dB bandwidth and absolute -3 dB bandwidth, avoiding ambiguity in the phrase “-3 dB bandwidth”.

### 2. Exact acceptance check

```text
cst_evaluate_bandpass_spec(
    center_frequency=1246,
    bandwidth=5.6875,
    frequency_unit="MHz",
    max_insertion_loss_db=1.2,
    input_port=1,
    output_port=2
)
```

The exact user requirement is enforced by evaluating worst S21 insertion loss over the complete interval 1243.15625–1248.84375 MHz, including interpolated band edges.

Optional tolerances can also be applied to measured peak-center error and selected bandwidth metric:

```text
max_center_error=<engineering tolerance in MHz>
max_bandwidth_error=<engineering tolerance in MHz>
bandwidth_measurement="relative_3db" | "absolute_minus_3db" | "loss_limit"
```

Do not invent these tolerances if the user has not specified them; use them for controlled optimization/verification only when agreed.

### 3. Loss diagnosis

Use `cst_run_bandpass_scenarios` for a bounded A/B experiment. Keep geometry identical and change only loss models, for example real substrate/copper versus a loss-free dielectric / PEC variant. Compare:

- center and worst-passband insertion loss;
- return loss;
- peak frequency;
- 3 dB bandwidth.

If two run ids already exist, `cst_compare_bandpass_runs` compares them without another solver run.

### 4. Parameter optimization

Use `cst_run_bandpass_parameter_cases` in small staged sweeps. Version 0.4 ranks candidates using all three critical errors:

- center-frequency error;
- bandwidth error;
- insertion-loss excess.

Recommended order:

1. resonator electrical length → center frequency;
2. resonator gap/pitch → internal coupling / bandwidth;
3. feed gap/overlap/position → external Q / matching / insertion loss;
4. only then topology/material/thickness/order changes if needed.

Use `confirm_best=True` when the study should leave the best case active **and** backed by a fresh solver result.

### 5. Mandatory finalization

Never finish by only restoring “best parameters”. Use:

```text
cst_finalize_bandpass_design(
    parameters=<best parameter mapping>,
    center_frequency=1246,
    bandwidth=5.6875,
    frequency_unit="MHz",
    max_insertion_loss_db=1.2,
    project_path=<final .cst>,
    touchstone_path=<final .s2p>
)
```

This performs:

```text
set final parameters
→ rebuild
→ fresh solver run
→ evaluate
→ save project
→ export Touchstone using that exact result_id
```

The returned provenance flag confirms whether CST and Touchstone correspond to the same confirmed result.
