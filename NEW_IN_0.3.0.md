# New in 0.3.0

## Universal CST macro bridge

The structured tool set can never practically mirror every command exposed by CST Studio Suite. Version 0.3.0 therefore adds a generic, History-safe capability layer:

- `cst_history_preview_with_block`
- `cst_history_with_block`
- `cst_history_preview_commands`
- `cst_history_commands`
- `cst_readonly_call`

This keeps dedicated tools as the preferred API, but lets an engineering agent reach most additional `Model3D` macro objects without modifying the MCP server for every CST feature. Mutations still go through the CST History List. Direct generic calls are restricted to getter/query-like method names.

The raw `cst_expert_add_history` escape hatch remains opt-in and should be a last resort.

## RF synthesis helpers

Added lightweight initial-design calculations:

- `rf_microstrip_impedance`
- `rf_synthesize_microstrip_width`
- `rf_guided_wavelength`
- `rf_resonator_length`

These are initial quasi-static synthesis estimates, not substitutes for CST EM simulation.

## Specification-driven validation

Added `cst_evaluate_bandpass_spec`, which evaluates the actual simulated S-parameters over the entire requested passband. It supports:

- center frequency and required bandwidth;
- worst passband insertion loss;
- passband ripple;
- optional minimum return loss;
- optional stop-band attenuation windows;
- achieved contiguous bandwidth at the insertion-loss limit.

## Bounded parameter studies

`cst_run_bandpass_parameter_cases` runs up to 25 explicit parameter cases, rebuilds and solves each case, evaluates the same band-pass specification, and ranks candidates. Parameter expressions can be restored after the study.

This is deliberately bounded: autonomous RF design should favor informed local tuning instead of huge blind sweeps.
