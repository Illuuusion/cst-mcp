# Migration from the current project

1. Make a backup of the current repository.
2. Do **not** copy the old `.venv`, `.idea`, `Filter/Result`, `Filter/ModelCache` or `Filter/Temp` into the new source tree.
3. Replace the repository source with this package, or copy `src/cst_mcp`, `pyproject.toml`, `dev_server.py` and the documentation files.
4. Keep real `.cst` engineering projects outside the package repository (or explicitly unignore them if you intentionally version them elsewhere).
5. Recreate/activate the virtual environment and run:

```powershell
pip install -e ".[dev]"
pytest -q
mcp dev dev_server.py
```

6. In MCP Inspector run the smoke sequence:

```text
ping
cst_status
cst_connect
cst_new_mws_project
cst_initialize_frequency_domain_project
cst_set_parameters
cst_search_material_library
cst_import_material_from_library
cst_create_brick
cst_create_cylinder
cst_create_waveguide_port or cst_create_discrete_port
cst_configure_tetrahedral_mesh
cst_rebuild
cst_preflight
```

7. Save only after the geometry visually matches expectations.

The package intentionally keeps debug introspection tools. Raw history/VBA is disabled unless `CST_MCP_ENABLE_EXPERT_HISTORY=1`.
