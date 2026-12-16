# Software Design Description
Version 0.3.0 | Development baseline

## Architecture
```text
main.py -> MainWindow -> Qt pages/dialogs
                          |
                          InventoryService / CSVService
                          |
                          ComponentRepository -> DatabaseManager -> SQLite
                          |
                          Component / StockTransaction
```

## Module responsibilities
| Module | Responsibility |
|---|---|
| main.py | Qt startup, metadata, logs and resource paths |
| app/main_window.py | Navigation, shared inventory services and refresh signals |
| app/pages/ | Dashboard, components and legacy pages |
| app/dialogs/ | Component input and stock change preview |
| database/database.py | Connections, initialization, statistics and integrity checks |
| database/migrations.py | Schema upgrades via PRAGMA user_version |
| database/component_repository.py | CRUD, duplicate checks, filtering and atomic stock changes |
| models/ | Component and stock transaction validation |
| services/inventory_service.py | Business operations and analytics |
| services/csv_service.py | Preview, import policies and export |
| styles/main.qss | Dark Qt theme |

## Data design
Schema target 3 (retains schema 2 inventory fields). Components gain `unit_cost`, `minimum_quantity`, `supplier`, `updated_at`. Stock transactions contain ID, component ID, type (IN/OUT/ADJUSTMENT), quantity change, previous/new quantities, reason, notes and timestamp. Foreign key cascades remove associated history on component deletion. Existing devices, projects, project_components and sensor_readings remain in scope.

## Workflows
Stock changes validate inputs, acquire a write transaction, read current quantity, calculate new quantity, update component and insert history, then commit or roll back. GUI preview checks are not atomic concurrency guards.

CSV preview parses and validates without writing. Import rechecks duplicates and commits individual rows. UPDATE replaces component fields; MERGE adds stock. Exports use UTF-8 with BOM and sanitize formula-like text.

## Testing and deployment
Tests are separated into database, models, repositories, services, GUI and integration. PyInstaller should bundle the stylesheet, not the live database. Sensors and Projects retain legacy construction; shared database behavior needs verification. This description is based on supplied implementation designs, not an inspection of the current repository.

## Discovery architecture
```text
DevicesPage -> DiscoveryDialog -> DiscoveryController / QThread
    -> DiscoveryWorker -> DiscoveryService -> NetworkScanner
        -> InterfaceManager / MDNSDiscovery / SerialDiscovery
        -> DeviceClassifier
    -> DeviceRepository / DiscoveryRepository -> DatabaseManager
```
MainWindow injects shared database, repositories and services into the upgraded pages. Discovery runs off the GUI thread; progress and results are delivered through Qt signals. Cancellation is cooperative, and shutdown must wait for the worker to finish.

### Schema 3
Devices retain legacy status and add manufacturer, model, connection type, discovery method, service name/type, port, serial port/number, vendor/product IDs, discovery status, first/last discovery timestamps, update timestamp and notes. Existing devices default to Unknown discovery status.

`discovery_sessions` stores mode, interface, start/end times, terminal status, observation count and error message. `discovery_records` stores session ID, optional registered device ID, observed identity and connection metadata, confidence, timestamp and JSON metadata. Session deletion cascades to records; device deletion clears record association and cascades to sensor readings. Finished sessions and observations are saved atomically; registration and association are separate operations, so association failure may require recovery using the existing registered device.

### Discovery behavior
mDNS resolves advertised services on a selected local interface; serial discovery enumerates ports without opening them. Classification is heuristic. Identity matching uses available stable identifiers; IP address or COM port alone is not sufficient. Missing observations do not prove a device is offline. Periodic monitoring and live sensor collection are deferred.

### Verification boundaries
The automated suite is reported passing. Actual hardware discovery, cancellation, shutdown, real database migration and packaged execution remain pending. This document describes the supplied implementation and does not certify the current repository or hardware behavior.
