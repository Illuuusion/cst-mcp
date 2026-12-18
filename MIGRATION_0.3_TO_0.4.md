# Migration from 0.3.x to 0.4.0

No configuration-format changes are required. Replace the source tree, then reinstall the editable package in the existing Windows virtual environment:

```powershell
cd C:\Users\ewanp\PycharmProjects\cst-mcp
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Restart Codex after installation so it reloads MCP tool schemas.

Important behavioral changes:

- `cst_evaluate_bandpass_spec` returns additional characterization data and optional center/BW checks.
- `cst_run_bandpass_parameter_cases` has new `keep_best` and `confirm_best` options and uses multi-objective ranking.
- `cst_get_sparameter`, `cst_get_complex_result`, and `cst_export_touchstone` accept an optional `result_id`.
- Final designs should use `cst_finalize_bandpass_design` instead of a manual `set parameters → save → export` sequence.

Old calls remain valid when the new optional arguments are omitted.
