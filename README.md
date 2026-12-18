# cst-mcp 0.4.0 — engineering tool layer for CST Studio Suite 2026

`cst-mcp` exposes a structured Model Context Protocol (MCP) tool layer over CST Studio Suite. The goal is not to hard-code one filter/antenna design, but to give an engineering agent enough primitives to execute a complete microwave/RF workflow: create a project, parameterize it, build geometry, assign materials, define excitations and ports, configure the numerical problem, simulate, inspect results, extract RF metrics, export data, and iterate.

## Design principles

- **Device-neutral core.** A filter, antenna, coupler, resonator, transition, enclosure, etc. is composed above this layer.
- **History-safe modeling.** Model-building mutations are written through `Model3D.add_to_history(...)`; `allow_history_commands()` is not used.
- **Parameter-first geometry.** Geometry accepts strings such as `-board_w/2`, `h+t`, or `L_res1` and therefore remains rebuildable.
- **CST Material Library first.** Search/import real CST library materials; custom dielectric/conductor creation remains available for non-library materials.
- **Structured tools before raw automation.** Raw VBA history injection is disabled by default and requires `CST_MCP_ENABLE_EXPERT_HISTORY=1`.
- **Compact RF analysis.** Use metric tools before requesting thousands of raw samples.
- **Explicit simulation state.** Prefer asynchronous `cst_start_solver` plus `cst_solver_status` for long calculations.

## Installation (Windows)

```powershell
cd C:\Users\<you>\PycharmProjects\cst-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
mcp dev dev_server.py
```

CST discovery supports `CST_ROOT` and `CST_PYTHON_LIBS`; otherwise the server searches normal CST Studio Suite installations under Program Files.

## 0.4 RF optimization integrity + universal capability layer

Dedicated engineering tools remain the preferred interface, but CST Studio Suite exposes far more macro objects than any fixed MCP schema can reasonably mirror. Version 0.3 added a generic History-safe bridge: preview/commit `With Object ... End With` blocks, structured one-line object commands, and restricted generic read-only calls. This lets an agent reach additional CST functionality while preserving project history and avoiding direct mutation calls. See `NEW_IN_0.3.0.md`.

It also adds RF synthesis helpers, specification-driven band-pass acceptance checks, and bounded parameter studies. The repository includes `BENCHMARK_INTERDIGITAL_1246.md` for the 1246 MHz / 5.6875 MHz / 1.2 dB acceptance test.

Version 0.4 hardens autonomous RF optimization after the first full interdigital-filter benchmark. It adds historical run-id access, band-pass characterization, lossy/loss-free A/B scenarios, center/BW-aware candidate ranking, best-case confirmation, and an atomic finalization tool that guarantees the saved CST project and exported Touchstone come from the same fresh solver result. See `NEW_IN_0.4.0.md`.

## Complete RF development pipeline

A typical agent workflow is:

```text
cst_connect
→ cst_new_mws_project / cst_open_project
→ cst_initialize_frequency_domain_project
→ cst_set_parameters
→ cst_search_material_library
→ cst_import_material_from_library
→ cst_create_component
→ cst_create_brick / cylinder / sphere / cone / torus
→ cst_boolean / transforms / picks / WCS
→ cst_create_waveguide_port / cst_create_discrete_port / plane wave
→ cst_configure_tetrahedral_mesh / hexahedral_mesh / adaptive_mesh
→ cst_create_field_monitor / farfield_monitor
→ cst_rebuild
→ cst_preflight
→ cst_start_solver
→ cst_solver_status (poll until finished)
→ cst_list_sparameters
→ RF analysis tools
→ cst_characterize_bandpass / cst_evaluate_bandpass_spec
→ change parameters / geometry
→ rebuild and repeat
→ cst_finalize_bandpass_design (fresh solve → evaluate → save CST → exact-run Touchstone)
```

### Minimal planar two-port example

1. `cst_new_mws_project`
2. `cst_initialize_frequency_domain_project(f_min="1", f_max="2")`
3. `cst_set_parameters`:

```json
{
  "board_w": "40",
  "board_l": "60",
  "h": "0.813",
  "t": "0.035"
}
```

4. `cst_search_material_library(query="RO4003C")`
5. `cst_import_material_from_library(name="Rogers RO4003C (lossy)")`
6. `cst_create_brick(name="substrate", component="rf", material="Rogers RO4003C (lossy)", x_min="-board_w/2", x_max="board_w/2", y_min="-board_l/2", y_max="board_l/2", z_min="0", z_max="h")`
7. Create ground/metallization using parameterized bricks and a CST library metal such as Copper where appropriate.
8. Define ports and mesh, rebuild, run, then inspect S-parameters.

## Tool groups

### Project / workflow

- `cst_status`, `cst_connect`, `cst_preflight`
- `cst_new_mws_project`, `cst_open_project`, `cst_save_project`, `cst_save_project_as`, `cst_close_project`
- `cst_list_projects`, `cst_get_active_project`
- `cst_initialize_frequency_domain_project`

### Parameters / units

- `cst_get_units`, `cst_set_units`, `cst_set_frequency_range`
- `cst_list_parameters`, `cst_get_parameter`
- `cst_set_parameter`, `cst_set_parameters`
- `cst_delete_parameter`, `cst_rename_parameter`, `cst_set_parameter_description`
- `cst_rebuild`

### Materials

- `cst_list_material_library`, `cst_search_material_library`, `cst_find_exact_material`
- `cst_import_material_from_library`, `cst_update_materials_from_library`
- `cst_create_dielectric`, `cst_create_conductor`
- `cst_change_solid_material`

### Environment

- `cst_set_background`
- `cst_set_boundaries`
- `cst_set_symmetry`

### CAD / solid modeling

- components: create / rename / delete
- primitives: brick / cylinder / sphere / cone / torus
- solid operations: rename / delete / move component
- booleans: add / subtract / intersect / insert
- transforms: translate / rotate / mirror / scale
- selection: pick face / edge / point, clear picks
- local coordinates: activate global WCS, align WCS with selection
- edge finishing: blend picked edges

### Ports / excitations

- free-coordinate or pick-based waveguide port
- modify existing free-coordinate waveguide port
- discrete S-parameter port
- delete port
- plane wave

### Mesh / monitors / solver

- tetrahedral mesh
- hexahedral mesh
- adaptive mesh setup
- frequency-domain field monitors
- far-field monitor
- frequency-domain and time-domain solver configuration
- asynchronous/blocking run, status, pause/resume/abort

### Results / RF analysis

- generic result-tree browsing and generic complex 1D result retrieval
- S-parameter discovery/retrieval
- S-parameter extrema/summary
- complex interpolation at a requested frequency
- threshold crossings and contiguous bands above/below a threshold
- resonance candidates
- group delay
- reflection metrics: return loss, VSWR, complex impedance
- two-port metrics: reflection + insertion loss at a frequency
- historical result-id selection and run-to-run comparisons
- target-band characterization: peak frequency, edge loss, relative/absolute 3 dB bandwidth
- bounded material/parameter A/B scenarios for loss diagnostics
- Touchstone export (`RI`, `MA`, or `DB`), optionally pinned to an exact result id
- finalization workflow that keeps final CST and Touchstone solver-consistent

## Validation level

The implementation intentionally distinguishes between APIs verified from the supplied CST 2026 project/history and broader macro surfaces that still need a smoke test on the local installation.

**Strongly grounded in the supplied CST 2026 project/history or previous live tests:** project connection, parameters, history mechanism, units, background/boundaries, brick, cylinder, material definitions, material changes, waveguide/discrete ports, picks, solver frequency range, tetra/hexa mesh settings, adaptive mesh, frequency-domain solver settings, solver execution/status, S-parameter result extraction.

**Added as engineering macro surfaces and should be smoke-tested before relying on them in production:** sphere/cone/torus, boolean operations, transforms, field/far-field monitors, plane wave, time-domain setup. They are intentionally isolated behind structured services so fixes do not affect the rest of the architecture.

## Generic macro coverage

When no dedicated tool exists, use this order:

1. `cst_debug_inspect_object` to discover the live CST 2026 object/method surface.
2. `cst_history_preview_with_block` or `cst_history_preview_commands` to verify generated VBA.
3. `cst_history_with_block` or `cst_history_commands` to commit the mutation through CST History.
4. `cst_readonly_call` for getter/query-like direct reads.
5. Raw expert VBA only as a last resort.

This is the mechanism that makes the MCP extensible toward the full CST macro surface without pretending that every CST command has a handwritten wrapper.

## Expert mode

For advanced CST features that do not yet have a structured tool, enable raw history injection only when needed:

```powershell
$env:CST_MCP_ENABLE_EXPERT_HISTORY = "1"
mcp dev dev_server.py
```

This exposes `cst_expert_add_history(title, vba_code)`. Keep it disabled for autonomous agents unless the caller is trusted and the VBA has been reviewed.

## Tests

Pure-Python tests cover expression/VBA encoding, material library parsing, RF analysis mathematics, and generated History commands:

```powershell
pytest -q
```

Full integration tests require a licensed CST 2026 instance on Windows and therefore are intentionally separate from the unit test suite.
