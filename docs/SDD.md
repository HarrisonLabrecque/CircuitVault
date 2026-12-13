# Software Design Description
Version 0.2.0 | Development baseline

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
Schema target 2. Components gain `unit_cost`, `minimum_quantity`, `supplier`, `updated_at`. Stock transactions contain ID, component ID, type (IN/OUT/ADJUSTMENT), quantity change, previous/new quantities, reason, notes and timestamp. Foreign key cascades remove associated history on component deletion. Existing devices, projects, project_components and sensor_readings remain in scope.

## Workflows
Stock changes validate inputs, acquire a write transaction, read current quantity, calculate new quantity, update component and insert history, then commit or roll back. GUI preview checks are not atomic concurrency guards.

CSV preview parses and validates without writing. Import rechecks duplicates and commits individual rows. UPDATE replaces component fields; MERGE adds stock. Exports use UTF-8 with BOM and sanitize formula-like text.

## Testing and deployment
Tests are separated into database, models, repositories, services, GUI and integration. PyInstaller should bundle the stylesheet, not the live database. Legacy pages currently construct themselves; shared database behavior needs verification. This description is based on supplied implementation designs, not an inspection of the current repository.
