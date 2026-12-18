# CircuitVault — Development Roadmap

**Updated:** 2026-12-18 | **Current focus:** v0.5.0 hardware monitoring

## Version history and next milestones

This roadmap preserves the version-by-version development history. Future milestone assignments are proposed, not binding. Do not interpret a roadmap item as implemented until the corresponding documents, code and tests confirm it.

| Version | Focus | Status |
|---|---|---|
| v0.1.0 | Application foundation | Historical release |
| v0.2.0 | Advanced inventory | Developer reported complete |
| v0.3.0 | Network and USB discovery | Developer reported tested |
| v0.3.1 | Wi-Fi discovery / dialog corrections | Developer reported working; broader validation limited |
| v0.4.0 | Live sensor integration | Closed by developer, checks deferred |
| v0.5.0 | Hardware monitoring | Development build |
| v0.6.0 | Project allocation / BOM / cost | Proposed |
| v0.7.0 | Schematic editor | Proposed |
| v0.8.0 | Basic circuit simulation | Proposed |
| v0.9.0 | Reporting and analytics | Proposed |
| v0.10.0 | Advanced simulation | Proposed |
| v0.11.0 | Settings and UI | Proposed |
| v0.12.0 | Stabilization and packaging | Proposed |
| v1.0.0 | Stable public release | Target |

## v0.1.0

Foundation: electronics component CRUD, dashboard, device records, project records, manual sensor readings and SQLite. The initial release is historical.

## v0.2.0

Advanced inventory, minimum stock, suppliers, valuation, CSV import/export, transaction history and automated tests. Schema 2.

## v0.3.0

Authorized local-network and USB discovery, classification, registration, history and TCP connectivity. Schema 3.

## v0.3.1

Wi-Fi discovery corrective patch: improve interface binding, query/resolution phases and logging; resize discovery window. Continue schema 3.

## v0.4.0

Live sensor collection, data validation, time-series plotting, filtered CSV exports and acquisition session history. Schema 4; optional ROS 2 interface foundation only.

### Historical checklist at closure (unconfirmed checks carried forward)
- [ ] Resolve and rerun integrated regression suite with schema 4 and compatible page dependencies.
- [ ] Test actual serial and TCP publishers on authorized hardware, GUI resize, graphs, counters and shutdown.
- [ ] Test migration on a backup copy and verify persistence.
- [ ] Verify previous discovery/connectivity, projects and inventory.
- [ ] Review PyInstaller and document outstanding issues.
- [ ] Commit/merge verified milestone and create developmental tag.

## v0.5.0

**Hardware monitoring — development build.** Collect local resource metrics and on-demand SSH samples. Save measurements in schema 5, display live graphs, retain historical sessions, flag upper limits and export CSV. Validate on Windows, the Pi and an NVIDIA machine where available. Scheduled network discovery, offline notifications and native ROS 2 remain deferred. See [acceptance checks](TEST_PLAN.md#v050).

## v0.6.0

**Proposed — project and BOM management.** Component allocation, quantity availability, project cost, bills of materials (BOM), export and traceable inventory movements. Avoid silently decrementing inventory merely because a design refers to parts.

## v0.7.0

**Proposed — schematic editor.** Start with a small set of original schematic symbols, grid snap, selection, wiring/nets, property editing and save/load. Qt graphics scene/view is a candidate approach. Link symbols to inventory and BOM; add basic electrical-rule checks and netlist export. Keep schematic documents separate from simulation state.

No PCB layout or 3D modeling is required for the initial editor.

## v0.8.0

**Proposed — basic circuit simulation.** Implement an independently testable netlist/model contract, resistor and ideal independent source circuits, DC node/branch calculations, reference ground and clear handling of disconnected/singular circuits. Validate against analytical examples and a trusted reference simulator. Link results to schematic nodes/components. Use solver accuracy tolerances; do not treat calculated values as hardware safety certification.

## v0.9.0

**Proposed — reports and analytics.** Inventory valuation, stock trends, device and telemetry summaries, project/BOM reports, filters and exports. Preserve source provenance and time ranges.

## v0.10.0

**Proposed — expanded circuit simulation.** Consider transient/AC analysis, capacitors, inductors and additional component models. Evaluate NumPy/SciPy and an optional SPICE-compatible backend, licensing, packaging and accuracy before committing. Do not promise universal simulation or real-time physical measurement. Keep PCB routing and professional EDA parity out of this milestone.

## v0.11.0

**Proposed — settings and interface.** Persistent preferences, accessibility improvements, units, layout consistency, diagnostics and configurable resource usage.

## v0.12.0

**Proposed — stabilization.** Improve performance, isolate failure paths, complete hardware and migration acceptance, review dependency/licenses, verify offline operation and one-file Windows distribution.

## v1.0.0

**Target — stable public release.** Freeze supported scope, finalize full regression and acceptance, publish verified documentation and package a tested executable. Create the final tag and GitHub Release.

The circuit designer/simulator sequence is a proposed roadmap expansion, based on the developer's recent interest; it has not been approved as a fixed schedule. The earlier roadmap placed reporting/settings/stability at v0.7–v0.9. Confirm revised version allocations before committing to them. Later versions can defer advanced features if stability or available development time requires it.
