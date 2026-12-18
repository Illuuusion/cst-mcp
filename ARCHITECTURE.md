# Architecture

```text
User / Codex / engineering agent
             │
             ▼
         MCP tools
             │
             ▼
      CSTBackend facade
             │
   ┌─────────┼─────────────────────────────────────────────┐
   ▼         ▼          ▼          ▼        ▼              ▼
project  parameters  materials  geometry  solver       results
   │         │          │          │        │              │
   │         │          └──────┐   │        │              ▼
   │         │                 ▼   ▼        │          RF analysis
   │         │             CST History      │
   │         │                 │            │
   └─────────┴─────────────────┴────────────┘
                         │
                         ▼
                 CST Studio Suite 2026
```

## Separation of responsibilities

The MCP server is an **execution/tool layer**, not the RF engineer and not the device template library. Engineering synthesis stays above the server:

```text
RF/device reasoning
→ dimensions/topology/constraints
→ structured CST tools
→ EM simulation
→ factual RF metrics
→ engineering decision
→ next iteration
```

This makes the same MCP usable for filters, antennas, couplers, transitions, resonators, waveguides, fixtures, packaging and future device classes.

## Why History is mandatory

Direct execution of a CST `History` command produces the error that the command must be added to history unless `allow_history_commands()` is used. Bypassing that protection would make autonomous generation easier but weakens project reproducibility. All model-building services therefore create readable history items through `add_to_history`.

## Safety boundary

`cst_expert_add_history` is opt-in. Most agent tasks should be possible through typed tools; raw VBA is a compatibility escape hatch, not the default programming interface.

## Extending the server

To add a new CST capability:

1. capture a known-good command from CST History or inspect the live CST object;
2. implement it in a focused service module;
3. keep parameter expressions as strings;
4. route model mutations through `CSTHistoryService`;
5. expose one semantic MCP tool in `server.py`;
6. add a unit test for generated history code;
7. smoke-test in an expendable CST project before using on production work.
