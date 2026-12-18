# CircuitVault — Software Design Description

**Document baseline:** v0.5.0 | **Updated:** 2026-12-18

## Architecture overview

Python/PySide6 desktop application with a layered design:

```text
main.py
  MainWindow
    Qt pages, dialogs, widgets, workers
      Business services / domain models / hardware adapters
        Repositories
          DatabaseManager / MigrationManager
            SQLite
```

UI code owns display state and user interaction; services coordinate workflows; models validate domain values; repositories own persistence. Workers isolate blocking hardware activity. Each section adds to or supersedes the earlier architecture. The source repository, rather than a documentation revision, is the implementation authority.

## v0.1.0

### Core structure
- `main.py`: QApplication, initialization, stylesheet, main window.
- `app/main_window.py`: Dashboard, Components, Devices, Projects and Sensors navigation.
- `app/pages/`, `app/dialogs/`: presentation and data entry.
- `database/database.py`: SQLite connections, transactions, foreign keys, startup schema creation and summary queries.
- `database/*_repository.py`: separation of storage access.
- `styles/main.qss`: application theme.

### Data design

Base tables: `components`, `devices`, `projects`, `project_components`, `sensor_readings`. Project/component associations use foreign keys; device deletion cascades to sensor readings. Manual readings store device ID, name, metric, value, unit and measurement timestamp. Later migration framework treats this foundation as schema 1.

## v0.2.0

### Inventory architecture

| Module | Responsibility |
|---|---|
| `models/component.py` | Component data and validation |
| Stock transaction model | Stock delta, previous/new quantity and history metadata |
| `database/component_repository.py` | CRUD, duplicate checks, filtering and atomic stock changes |
| `database/migrations.py` | Schema upgrades via SQLite PRAGMA user_version |
| `services/inventory_service.py` | Business operations, valuation and analytics |
| `services/csv_service.py` | Preview, import policies and export |
| Component / stock adjustment dialogs | User input and preview |
| Components / Dashboard pages | Search, filters, history and inventory statistics |

Schema 2 adds `unit_cost`, `minimum_quantity`, `supplier` and `updated_at` to components. `stock_transactions` records component identity, IN/OUT/ADJUSTMENT type, quantity change, previous/new quantities, reason, notes and timestamp. Component deletion cascades to its history.

Stock changes validate input, acquire a write transaction, read current quantity, calculate new quantity, update component and insert history, then commit or roll back. The GUI preview is not an atomic concurrency guard.

CSV preview does not write. Import rechecks duplicates and may commit valid rows separately. UPDATE replaces fields; MERGE adds stock. Exports use UTF-8 with BOM and sanitize formula-like text.

Rotating logs, stylesheet resource loading and writable database locations support packaged execution. Tests are divided by models, repositories, database, services, GUI and integration.

## v0.3.0

### Discovery architecture

```text
DevicesPage -> DiscoveryDialog -> DiscoveryController / QThread
    -> DiscoveryWorker -> DiscoveryService -> NetworkScanner
        -> InterfaceManager / MDNSDiscovery / SerialDiscovery
        -> DeviceClassifier
    -> DeviceRepository / DiscoveryRepository -> DatabaseManager
```

MainWindow injects the shared database, repositories and services into upgraded pages. Discovery runs outside the GUI thread; progress and results are delivered through Qt signals. Cancellation is cooperative. Shutdown waits for the worker.

### Schema 3
- Devices retain legacy status and add manufacturer, model, connection type, discovery method, service name/type, port, serial port/number, vendor/product IDs, discovery status, first/last discovery time, update timestamp and notes.
- `discovery_sessions` stores mode, interface, start/end, terminal status, observation count and errors.
- `discovery_records` stores session ID, optional registered device ID, observed identity, confidence, timestamp and metadata. Session deletion cascades to observations; device deletion clears observation association.
- Finished sessions and observations are saved atomically. Registration and association are separate; failed association may need recovery using the existing device.

mDNS resolves services on a selected local interface; serial discovery enumerates without opening ports. Classification is heuristic. Match identity using stable identifiers when available, not IP address or COM port alone. Missing observations do not prove offline status. TCP checking measures reachability, not model or identity. Periodic monitoring is deferred.

## v0.3.1

### Wi-Fi discovery corrections

The documented corrective patch keeps the public constructors, discovery callbacks, USB path and schema 3. Interface selection uses an eligible IPv4 adapter and identifies its IPv6 interface index where possible. Failure to enable dual-stack operation falls back to IPv4. This is not IPv6-only network support.

Service discovery browses known and advertised DNS-SD types (bounded to 64 types in the supplied patch), alternates QU and QM query phases during a default 20-second browse window and retries resolution using the alternate mode. The documented default resolution budget is 4 seconds per service and 30 seconds overall. Use viable IPv4 endpoints in preference to unscoped link-local IPv6; retain advertised IPv6 addresses as metadata.

Diagnostic logs identify query phases, transport, announcements and unsuccessful resolution. Distinct services from the same host remain distinct observations. Classification uses evidence, not reachability alone. Discovery dialog sizing improvements are UI-only; no migration is needed.

The correction does not configure Windows Firewall, perform unrestricted subnet scanning, magically identify every Wi-Fi device or register devices automatically.

## v0.4.0

### Sensor subsystem architecture

```text
MainWindow (shared DatabaseManager + SensorService)
  SensorsPage
    SensorDialog / ManualReadingDialog / AcquisitionDialog
    AcquisitionController (Qt main thread)
      QThread -> AcquisitionWorker -> SensorService.acquire()
        AcquisitionManager.run(config, stop_event)
          SerialAdapter | TCPAdapter | ROS2Adapter [reserved]
          BaseAdapter.read_line() -> parse_reading()
          SensorRepository.add_reading() -> validate_reading()
          AcquisitionRepository -> session counters/status
          DatabaseManager -> SQLite
    SensorPlot <- bounded history query
    SensorExportService <- filtered SensorService readings
  DashboardPage <- DatabaseManager sensor/acquisition summaries
```

The selected registered device is authoritative. Incoming frames cannot choose a different device. Adapters consume telemetry only. Qt signals convey reading, status, error, result and completion events. A GUI timer refreshes dirty display state roughly every second; the database is the source of truth for displayed history.

### Implementation manifest

| Path | Responsibility |
|---|---|
| `database/migrations.py` | Apply schema 4, indexes and legacy backfill |
| `database/database.py` | Database paths, transactions, migration, backups and statistics |
| `models/sensor.py` | Sensor definition, ID/text/finite number/timestamp validation |
| `models/sensor_reading.py` | Measurement and source model |
| `models/acquisition_session.py` | Adapter/status enums, configuration, counts and session |
| `database/sensor_repository.py` | Definition and reading CRUD, validation and save transaction |
| `database/acquisition_repository.py` | Session create, counts, finish and retrieval |
| `sensors/base_adapter.py` | Open/read/close contract and bounded newline framing |
| `sensors/serial_adapter.py` | Serial stream |
| `sensors/tcp_adapter.py` | TCP stream |
| `sensors/ros2_adapter.py` | Reserved, explicitly unsupported adapter |
| `sensors/data_parser.py` | UTF-8 JSON/CSV parsing |
| `sensors/data_validator.py` | Identity, enabled state, unit and bounds |
| `sensors/acquisition_manager.py` | Single running acquisition, loop, cancellation and cleanup |
| `sensors/acquisition_worker.py` | QObject worker/controller and thread lifecycle |
| `services/sensor_service.py` | Sensor/acquisition façade |
| `services/sensor_export_service.py` | Filtered, bounded CSV export |
| `app/widgets/sensor_plot.py` | Matplotlib Qt plot, one measurement series |
| `app/dialogs/sensor_dialog.py` | Definition editor and manual input |
| `app/dialogs/acquisition_dialog.py` | Explicit endpoint, format and permission |
| `app/pages/sensors_page.py` | Definitions, readings, sessions and live refresh |
| `app/pages/dashboard_page.py` | Sensor and overall application summaries |
| `app/main_window.py` | Shared dependency injection, navigation and shutdown |
| `styles/main.qss` | Qt style updates |
| `main.py` | Startup, logging and resource loading |

### Schema 4 data model

| Entity | Primary fields / constraints | Relationships |
|---|---|---|
| `sensors` | id; device_id; name; metric; unit; description; minimum_value; maximum_value; enabled; created_at; updated_at. Unique (device_id,name,metric); enabled 0/1; minimum ≤ maximum when both set. | Device 1:N sensors; cascade on device deletion |
| `acquisition_sessions` | id; device_id; adapter_type; endpoint; sampling_interval; status; started_at; completed_at; readings_received/saved/rejected; error_message. Positive interval, nonnegative counters, enumerated adapter/status. | Device 1:N sessions; cascade on device deletion |
| `sensor_readings` (extended) | Retains legacy fields; adds nullable sensor_id, nullable acquisition_session_id, source (Manual/Serial/TCP/ROS2), received_at. | Device 1:N readings; deleting sensor/session sets its reference null; deleting device cascades |

Session invariant: received = saved + rejected (enforced in models/workflows). Indexes cover sensor device/metric/enabled, session device/status/start, reading sensor/session/source and sensor timestamp. Existing schema 3 discovery and inventory tables remain.

### Migration

DatabaseManager initializes base tables/indexes and MigrationManager applies pending numbered steps within a savepoint and outer transaction. It rejects `PRAGMA user_version` greater than the supported target. The 3→4 step creates the new tables, adds missing fields non-destructively, backfills missing receipt time from measurement time, defaults legacy source to Manual, creates indexes and updates user_version. Retain schema-3 fixtures; never fake a completed upgrade by editing user_version. Roll back using the pre-upgrade database backup if older application code is required.

### Telemetry contract
One UTF-8 record per newline, max 8192 bytes before the line ending. JSON example:

```json
{"sensor_name":"temperature","metric":"temperature","value":22.5,"unit":"C"}
```

CSV equivalent without header: `temperature,temperature,22.5,C`. Optional ISO-8601 timestamp is JSON `timestamp` or a fifth CSV field. Omission uses receipt time; timezone-naive times are UTC. Reject malformed data, conflicting remote device IDs and non-finite or boolean values. Match the device/name/metric tuple and exact unit; live data needs a registered enabled definition and satisfies configured bounds.

Serial config: COM/serial path, baud (default 115200). TCP config: hostname/address and port (dialog example 8765). Both support JSON or CSV and minimum processing interval (0.05–3600 seconds, default 1 second). Config timeout defaults to 2 seconds. No secure transport or automatic publisher implementation is included.

### Acquisition sequence and consistency

1. Acquisition dialog confirms authorization, validates selected device and endpoint and constructs AcquisitionConfig.
2. Controller starts one worker; manager acquires its nonblocking lock and creates a Running session.
3. Open adapter. Frame incoming chunks, parse and validate a complete record.
4. Store valid reading and increment saved/received counters in one database write transaction. Rejected frames increment rejected/received instead. Status callback reports rejection without stopping the session.
5. Relay committed readings to GUI; wait for the configured minimum interval between frames.
6. On EOF complete; on cooperative stop cancel; on other failure record Failed (or cancellation when appropriate). Close the adapter, update terminal status/end/error and release the lock.
7. Worker completion cleans up the Qt thread and restores control availability. Shutdown can ask the user to close again after active acquisition ends.

The controller uses signals, not direct UI calls from the acquisition thread. SQLite connections are scoped to operations; a thread must not reuse a GUI-owned connection. A process crash may leave Running history; no recovery policy is implemented.

### Display, history and export

SensorsPage accepts keyword-only `database` and `sensor_service` (in addition to optional Qt parent); MainWindow provides the shared service. Query latest 500 matching records, default plot series determined by the latest matching reading; select a sensor for stable display. Sessions view queries the latest 100 sessions. Graph is rendered in the GUI thread via Matplotlib QtAgg; absence of Matplotlib yields a notice instead of a plot. Export writes at most 10,000 matching rows in chronological order with UTF-8 BOM; fields are id, device_id, sensor_id, sensor_name, metric, value, unit, timestamp, received_at, source, acquisition_session_id. Spreadsheet-like text is prefixed to mitigate formula interpretation.

### Deployment, compatibility and extension boundaries

Source mode persistent data is under data/; frozen Windows mode uses LOCALAPPDATA/CircuitVault (home fallback). Logs rotate beneath the database directory. Bundled assets include the stylesheet and Matplotlib/Qt resources, not the live database. PyInstaller spec must be reviewed and built on target Windows.

The release candidate reconstructed several prior UI files without exact historical originals. Compare the actual branch to ensure unchanged inventory, project, discovery and connectivity functionality. Bare QWidget is not a valid substitute for pages receiving injected keyword dependencies.

ROS2Adapter has the same abstraction but deliberately raises an unsupported-adapter error when opened. A future TerraCore publisher may use the existing TCP frame contract; actual ROS 2 topic mapping and subscriptions require separate design. Schematic editor, simulation and BOM integration are proposed later extensions, not present modules.

## v0.5.0

### Monitoring path

```text
MainWindow → MonitoringPage → HardwareService
  MonitoringWorker (QThread) → MonitoringManager
    LocalMonitor → psutil / optional NVML
    RemoteMonitor → system SSH client → agent/circuitvault_agent.py
  HardwareRepository → DatabaseManager → SQLite
  HardwarePlot / HardwareCard / HardwareExportService
```

The QThread runs blocking collection. A nonblocking lock protects the manager and a threading.Event interrupts the inter-sample wait. A stop during collection discards that in-flight sample. The worker emits queued signals for GUI refresh and errors. MainWindow invokes the page shutdown hook. The preview uses the same widget and an isolated database.

### Storage

Schema 5 adds monitoring_sessions (target, delay, UTC start/end, status, error), hardware_snapshots (session FK, UTC receipt, system description), hardware_metrics (snapshot FK, name, value, unit, saved warning flag), and monitoring_thresholds (target and name composite key). Cascading foreign keys link sessions to snapshots to metrics. Snapshot and metric inserts share a write transaction. The target is local or a normalized SSH alias, independent of the registered devices table. Each session starts Running and ends Stopped or Failed. Abrupt process termination can leave Running history. No automatic purge runs.

### Measurements and limits

RateMonitor uses monotonic counter deltas in MiB/s. Disk capacity covers the home drive and disk I/O covers all accessible disks. Network counters aggregate interfaces. The remote agent takes two samples per invocation for rates over a short window. Receipt timestamps come from the desktop. Remote requests use a fixed command, existing OpenSSH configuration, batch authentication, strict host verification and a 12-second subprocess timeout. The client rejects unknown metrics and invalid values. Use only trusted endpoints. Remote SSH queries can cost more than the selected delay.

The UI reads the latest 100 sessions and 180 samples per selected session. The exporter streams a complete session with one row per metric. The GUI performs history and export reads synchronously. Large exports may briefly pause the UI. The Matplotlib Qt backend is required. Frozen builds need the system SSH client for remote operation. No separate server, native ROS 2 transport or background network scanning was added.
