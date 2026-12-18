# CircuitVault — Test and Acceptance Plan

**Document baseline:** v0.5.0 | **Updated:** 2026-12-18

## Shared procedure

Use the complete repository, its virtual environment and a clean working tree. Install runtime and development requirements; use pytest and pytest-qt. Tests must use temporary databases and isolated fixtures, not personal inventory. Qt headless tests can set QT_QPA_PLATFORM=offscreen before Qt initializes. Headless tests do not validate real Windows rendering.

```powershell
python -m pytest tests -v --tb=short
```

Keep the full result, commit ID, OS/Python/package versions and tested hardware in the milestone notes. An automated result from an earlier version is not a substitute for a current full run. Append newly required tests under the next version heading and retain regression coverage. Requirements IDs refer to [SRS.md](SRS.md).

## v0.1.0

### Foundation regression
- Initialize empty database and verify the base tables.
- Create, read, update and delete components, devices, projects and manual readings.
- Verify project-component foreign keys and device-reading cascades.
- Start main window; verify Dashboard, Components, Devices, Projects and Sensors navigation.
- Restart against saved data. Build and launch the Windows executable when required.

Historical release was published. This document makes no new claim about its original test counts.

## v0.2.0

### Inventory regression
- Models: value calculation uses quantity × unit cost, valid nonnegative fields and serialization roundtrip.
- Repositories: CRUD, search, duplicate checks, stock history; failed stock removal is atomic.
- Services: CSV export, preview/skip/update/merge/allow import policies; summary, reorder, availability and filters.
- Migrations: initialize/reinitialize without losing records; reject newer unsupported schema.
- GUI: component edit, stock adjustment preview, inventory page, dashboard refresh, navigation.
- Integration: complete inventory lifecycle with temporary database.

**Historical evidence:** developer reported tests passing after fixture, quantity/value and duplicate/search corrections. Actual legacy backup and packaged executable tests are separate checks.

## v0.3.0

### Discovery and TCP regression
- Interface selection: valid eligible adapters; reject invalid selection and handle missing adapters.
- Discovery observations: mDNS, USB enumeration, classifier confidence; unknown types allowed.
- Worker/service: progress, cancellation and terminal state; persistence, history and explicit association.
- Devices GUI: use real page or dependency-aware test doubles; check registration and duplicate handling.
- Connectivity: test authorized listening and unavailable endpoints; do not conflate reachability with identity.
- Schema 3 migration: retain older data, create discovery records and metadata.
- Physical verification: Pi/ESP32 advertising on a trusted local network, serial-capable attached USB device, cancelled scan, restart and history retention.

**Historical evidence:** developer reported full automated suite passing and TCP checks working. Pi discovery initially remained incomplete.

## v0.3.1

### Wi-Fi correction regression
- Select correct IPv4 adapter, optional IPv6 index and IPv4-only fallback.
- Browse advertised and known services, alternate query modes, resolve with retry and bounds.
- Preserve distinct services, classifier evidence and device metadata.
- Verify actual model construction, existing serial enumeration, TCP checks and registration.
- On Windows, run discovery with permission restricted to the appropriate trusted network. Confirm dialog can be resized and controls stay accessible on the target display.
- On hardware, check advertised Pi and ESP32 observations where available; manual registration remains an acceptable fallback for devices that do not advertise.

**Historical evidence:** correction package reported seven simulated tests passing; one real model test and real sockets were not validated in authoring environment. Developer subsequently reported discovery working after firewall approval and tests passing. Independent all-device coverage is unconfirmed.

## v0.4.0

### Supplied automated core suite

Run `python -m pytest tests/test_v040_sensor_pipeline.py -v` from the repository root. The supplied archive records 20 passing core cases, including parameterized cases. The following groups are traceable to requirements; they do not claim complete requirements coverage.

| Group | Representative test(s) | Requirements |
|---|---|---|
| Schema/integrity | test_schema_4_and_empty_statistics; test_upgrade_3_to_4_preserves_legacy_data | SEN-18, NFR-01, NFR-05 |
| Models/manual history | test_manual_readings_and_sensor_definition; test_nonfinite_and_boolean_rejected | SEN-01–04, SEN-08 |
| Protocol/validation | test_json_and_csv_parsers; test_limits_and_unit_checks; test_session_device_and_source_consistency | SEN-07–10 |
| Framing | test_partial_frames_and_multiple_frames; test_oversize_frame_recovery | SEN-07, NFR-03 |
| Acquisition | test_acquisition_saves_and_rejects; test_prestart_cancellation; test_failed_open_releases_manager | SEN-11–13 |
| Adapters | test_tcp_loopback_adapter; test_mock_serial | SEN-05–06 |
| Export and backup | test_export_and_backup | SEN-16, NFR-05 |
| Reserved ROS 2 | test_ros2_reserved | SEN-20 |

This is historical patch-level evidence, not a new test run. The authoring environment for these documents does not have pytest installed; the integrated repository was not provided here. Do not treat the document as a test certificate.

### Regression fixes and additional tests

The most recent reported full-project errors included hardcoded schema 3 assertions in database tests and bare QWidget substitutions in main-window navigation tests.

- Current-schema checks should compare `database.get_schema_version()` against `CURRENT_SCHEMA_VERSION` (4). Schema-upgrade tests must still actually construct the older schema, preserve sentinel values and validate the upgrade. Do not set user_version to 4 just to make a test pass.
- MainWindow should use the real SensorsPage and other upgraded pages where possible. If a test needs an isolated page double, give it an explicit compatible constructor that accepts the injected database/service/repository arguments, calls QWidget with a Qt parent only, and preserves tested page behavior. Do not bypass production dependencies to hide real integration defects.
- Retain inventory, discovery, device connectivity, project and manual sensor regressions. Keep isolated database fixtures; inspect any failure in context using `pytest -x -vv`.

Additional GUI/integration checks required beyond the core module:

| ID | Test | Expected result |
|---|---|---|
| T04-G01 | Configure valid sensor; duplicate, blank name or inverted bounds | Valid definition saved, invalid inputs rejected |
| T04-G02 | Start with missing endpoint/device/permission | No adapter opened before valid authorized configuration |
| T04-G03 | Start valid mocked acquisition; change page; return | Responsive UI and shared sensor service; new data displayed |
| T04-G04 | Try second acquisition and data mutation during active run | Concurrent start prevented, relevant mutation controls disabled |
| T04-G05 | Send mixed-device/mixed-unit records; use filters | Plot shows one series only, rows reflect selected filters |
| T04-G06 | Dashboard refresh after stored readings | Counts reflect database, not transient UI state |
| T04-G07 | Stop during active read and close while active | Cooperative cancellation; no thread-destroyed-while-running error |
| T04-G08 | Export filtered history | Correct latest bounded rows, provenance, safe text and file handling |
| T04-G09 | Resize main and acquisition/discovery dialogs | All important controls accessible on target Windows display |

### Manual acceptance record

All below are pending unless the developer records a passing result against the current integrated commit.

| ID | Procedure | Pass criterion |
|---|---|---|
| T04-M01 | Back up real schema 3 data; upgrade a separate copy | Schema 4; compare counts and sampled identities/values; integrity and FK checks pass |
| T04-M02 | Restart and initialize repeatedly | No duplicate migrations, data preserved |
| T04-M03 | On a spare/test device publish valid JSON serial frames | Expected values, UTC timestamp, Serial source and correct device/session IDs |
| T04-M04 | On authorized local Wi-Fi use a separate TCP telemetry publisher, then repeat with CSV | Expected readings, TCP provenance, counts and no mixed series |
| T04-M05 | Send invalid/unknown/disabled/out-of-bounds/wrong-unit frames and disconnect | Reject invalid frames; valid data persists; session outcomes accurate |
| T04-M06 | Cancel during reads; close after cancellation; reconnect | No thread or resource leak; another acquisition can start |
| T04-M07 | Run previous discovery and TCP connectivity workflows | No v0.3.1 regression on actual authorized hardware |
| T04-M08 | Export matching data, inspect file, restart | Correct fields/count/order; historic readings still stored |
| T04-M09 | Build one-file executable on Windows; launch outside repository | Qt UI and plots load; database remains external; device/serial/TCP paths work |
| T04-M10 | Verify rollback on a separate restored pre-upgrade backup | Older compatible code reads schema 3 copy without changes to schema 4 database |

### Milestone exit criteria

Record final full-suite output, manual results, migration backup, unresolved limitations and packaging smoke result (or an explicit deferral). Confirm current source and version metadata. Update CHANGELOG and release policy section when status changes. A development tag is appropriate after the milestone is accepted; do not create a GitHub Release for v0.4.0.

No circuit-simulation or ROS 2 integration test is represented as passed because those capabilities are not implemented.

## v0.5.0

### Executed checks

The combined v0.4.0 sensor patch and v0.5.0 overlay passed 39 cases on Linux, Python 3.12 and Qt offscreen. This includes 20 retained sensor regression cases and 19 monitoring cases. An external pytest plugin emitted a deprecation warning. The Pi agent also returned local metrics on the development host.

| Test location | Coverage |
|---|---|
| tests/monitoring | Local sampling, invalid hosts and metrics, counter resets and mocked SSH |
| tests/database | Populated schema 4 migration, repeated initialization, rollback, thresholds and history |
| tests/services | CSV content and overwrite prevention |
| tests/integration | Single session lock, error cleanup, restart, cancellation and persisted readings |
| tests/gui | Real offscreen page, settings, sampling, graph, stop, reload and dashboard |
| tests/test_v040_sensor_pipeline.py | Sensor pipeline on current schema and earlier upgrade path |

### Checks still open

- [ ] Run the complete checkout suite, including inventory, discovery and all six navigation pages. Confirm Ctrl+6 opens Monitoring.
- [ ] Back up a real schema 4 database, upgrade a copy and compare component, project, acquisition, sensor and device data.
- [ ] Test Windows counters, unsupported fields, NVIDIA drivers, display scaling and one-file executable.
- [ ] Test real Pi SSH connection, unknown-host rejection, timeout, disconnect and stop during a request.
- [ ] Compare readings to OS utilities over equivalent time intervals. Check historical warnings and CSV after restart.
- [ ] Run long sessions to assess storage and UI performance. Test closing while monitoring and sensor acquisition are both active.

If other integrated tests still assert a fixed schema 4, update current-version checks to use CURRENT_SCHEMA_VERSION. Preserve explicit old-version fixtures and the schema 5 upgrade assertions.
