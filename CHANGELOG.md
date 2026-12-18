# CircuitVault Changelog

Chronological record of development milestones. Each completed or in-progress version has its own section. Append new version sections at the end; record unverified work explicitly. Dates are not assigned unless known.

## v0.1.0

**Historical initial public release.**

### Added
- Component inventory, dashboard, registered devices, projects and manual sensor readings.
- SQLite persistence and Windows executable packaging.

## v0.2.0

**Development milestone.**

### Added
- Schema versioning and inventory migrations (schema 2).
- Unit cost, supplier, minimum quantity and update timestamps.
- Stock transaction model and history; stock addition, removal and correction.
- Inventory service, valuation, reorder estimates and category statistics.
- CSV import preview, skip/update/merge/allow duplicate policies, exports and templates.
- Expanded component and stock adjustment dialogs, filtering and dashboard analytics.
- Modular automated tests for database, models, repositories, services, GUI and integration.
- Rotating application logs and resource loading for packaged applications.

### Changed
- Updated dark stylesheet and application navigation.
- Corrected legacy page initialization to avoid passing a database manager as a Qt parent.

### Verification
- Automated tests passed, as reported by the developer.
- Real legacy database migration and executable smoke tests were not confirmed in the baseline documentation.
- Development tag only; no additional public release.

## v0.3.0

**Device discovery development milestone.**

### Added
- Schema 3 migration expanding device metadata and adding discovery sessions and records.
- Local interface selection, mDNS service discovery and USB serial enumeration.
- Heuristic hardware classification, observation history and explicit registration/association.
- Background discovery worker, progress and cooperative cancellation.
- Device editor, discovery dialog, history viewer and expanded dashboard statistics.
- TCP reachability support developed as an improvement to network-device workflows.

### Changed
- Shared database and discovery dependencies in the main window.
- Restored v0.2.0 inventory fixtures alongside discovery fixtures; removed outdated DevicesPage test substitution.
- Updated stylesheet and navigation integration.

### Verification
- Automated suite reported passing by the developer.
- Raspberry Pi discovery originally encountered Windows multicast-reception/firewall problems; see v0.3.1.
- Real backup migration, broad hardware coverage, cancellation and executable validation were not independently certified.

## v0.3.1

**Wi-Fi and discovery UI corrective patch.**

### Fixed and changed
- Explicit interface binding, same-adapter IPv6 support where possible and an IPv4-only fallback.
- Browse known and advertised service types; alternate unicast-response and multicast-response query phases.
- Retry service resolution, retain usable IPv4/IPv6 addresses and expand diagnostic logging.
- Improved Raspberry Pi 4B and Zero W classification when advertised evidence permits.
- Improve the Discover Devices dialog's resizing usability, as requested following successful discovery.
- Retain schema 3, USB enumeration, existing registration and TCP checking.

### Verification and limitations
- Authoring package reported seven passing simulated tests; real model/runtime checks were not included in that count.
- Developer later reported working discovery after Windows firewall permission was approved, successful TCP connectivity and passing tests.
- No guarantee for devices that do not advertise DNS-SD services, blocked multicast or USB ports that do not expose serial interfaces.

## v0.4.0

**Live sensor integration — closed by developer decision. Hardware verification deferred.**

### Added
- Schema 4 migration: `sensors`, `acquisition_sessions`, and additional reading references, source and receipt time.
- Sensor definitions including registered device, name, metric, unit, enabled state, description and optional bounds.
- Sensor and acquisition repositories, models, acquisition service and CSV export service.
- Serial and TCP adapters, newline framing, JSON/CSV parser and validation.
- Background worker/controller and cooperative stop with persistent session outcomes and counters.
- Sensor configuration and acquisition dialogs; manual reading workflow, filtered history, plotted time series and session history.
- Dashboard counts for configured/enabled sensors, stored readings, running sessions and saved/rejected frames.
- Matplotlib dependency and a dedicated core sensor-pipeline regression test module.
- Reserved ROS 2 adapter interface; no live ROS 2 functionality.

### Changed
- Shared SensorService injected into SensorsPage by the main window; sensor changes refresh dashboard data.
- Entry point, navigation, stylesheet and shutdown handling adapted for acquisition.
- Legacy readings retain their values and timestamps; migrated source defaults to Manual and receipt time is backfilled.
- Existing schema assertions should target `CURRENT_SCHEMA_VERSION`; migration fixtures still construct schema 3 to test the upgrade path.
- Navigation test substitutes must accept the injected dependencies, or use real pages; a bare QWidget cannot accept `database` or `sensor_service`.

### Verification
- Supplied patch reports successful syntax parsing of 24 application Python files plus the new test module and 20 passing core tests.
- No confirmed final integrated v0.4.0 regression result is available. The last shared errors involved schema and page-constructor assertions.
- Physical serial/TCP telemetry, GUI layout, prior discovery regression, real-backup migration, shutdown and PyInstaller smoke tests require confirmation.

### Known limitations
- One acquisition at a time; interval is a processing delay, not a guaranteed sensor sampling rate.
- Selected device must publish the supported format; no automatic sensor discovery, actuation or unit conversion.
- TCP is unencrypted and unauthenticated; restrict it to authorized trusted local networks.
- History/plot display is bounded to 500 readings, filtered CSV export to 10,000.
- Abrupt termination can leave a session recorded as Running; automatic recovery is not implemented.
- Reconstructed GUI/entry-point files require comparison with the developer's actual branch.
- Rollback to schema-3 software requires a pre-migration database backup.

No additional GitHub Release or distributed executable release will be created for this development milestone.

## v0.5.0

**Hardware monitoring — in development, 2026-12-18.**

- Added read-only local collectors, optional NVIDIA GPU 0 metrics, SSH telemetry agent and monitoring preview.
- Added a Monitoring page, Ctrl+6 navigation, dashboard totals, thresholds, timestamped graphs, history and CSV export.
- Added migration 5 for sessions, snapshots, measurements and target-specific thresholds. All previous migrations remain.
- Updated the current-schema expectations in the sensor pipeline regression suite. Added separate monitoring, GUI, storage, export and integration tests.
- Verified 39 tests in the combined patch environment. Full Windows, physical Pi, NVIDIA and executable acceptance remains open. The v0.4 milestone was closed by the developer with verification deferred.
