# Example engineering workflows

## Two-port planar structure

```text
1. new/open project
2. initialize frequency-domain simulation
3. define dimensions as project parameters
4. import substrate + metal from Material Library
5. create substrate/ground/conductors
6. apply Boolean/transforms if required
7. create port 1 and port 2
8. configure tetrahedral mesh + adaptation
9. add E/H field monitors at design frequencies
10. rebuild + preflight
11. start solver and poll status
12. inspect S11/S21 and RF metrics
13. export Touchstone
14. update parameters, rebuild and repeat
15. save project
```

## Antenna

Use the same model pipeline, but normally select open/open-add-space boundaries, add a discrete/waveguide port, create a far-field monitor, then evaluate S11 plus the far-field tree. Generic far-field metric extraction is a future structured-analysis module; the result tree remains accessible today.

## Waveguide / cavity / resonator

Use PEC/library conductors, waveguide ports or eigenmode-specific expert history where required. Geometry, transforms, Boolean operations, mesh, field monitors, solver controls and result-tree browsing remain reusable.
