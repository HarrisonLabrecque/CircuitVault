# Software Requirements Specification
Version 0.3.0 | Development baseline

## Purpose and scope
Manage electronics inventory, registered devices, manual sensor readings and projects locally. Authorized local network and USB discovery are included. Live sensor collection is outside this version.

## Functional requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR-01 | Component CRUD | Valid records can be added, retrieved, edited and deleted. |
| FR-02 | Search and filtering | Search and category, supplier, manufacturer, location and stock filters return matching records. |
| FR-03 | Inventory fields | Store nonnegative quantity, minimum quantity and unit cost, plus supplier and location. |
| FR-04 | Stock changes | Add, remove and correct stock; reject negative resulting quantity and zero changes. |
| FR-05 | History | Record previous quantity, delta, new quantity, reason and timestamp atomically with stock updates. |
| FR-06 | Duplicate handling | Detect matching part number/manufacturer or fallback identity; allow explicit override. |
| FR-07 | CSV | Preview invalid and duplicate rows; support skip, update, merge and allow; export inventory and history. |
| FR-08 | Dashboard | Show record counts, total units, valuation, stock distribution and reorder estimates. |
| FR-09 | Migration | Preserve existing records while adding inventory fields and history; reject unsupported newer schema. |
| FR-10 | Legacy functions | Retain devices, manual sensor readings and projects. |

| NET-01 | Interface selection | List eligible local interfaces and require explicit network selection. |
| NET-02 | mDNS discovery | Resolve advertised local services; retain available hostname, address and port. |
| NET-03 | Raspberry Pi classification | Identify likely Raspberry Pi hardware when evidence supports it. |
| NET-04 | ESP32 classification | Identify likely ESP32 hardware when evidence supports it. |
| NET-05 | USB enumeration | List USB serial devices without opening serial ports. |
| NET-06 | Classification | Record heuristic confidence; allow unknown devices. |
| NET-07 | Device metadata | Preserve network and USB identifiers where available. |
| NET-08 | Status | Distinguish recorded Online, Offline and Unknown from live connectivity. |
| NET-09 | Background discovery | Keep GUI responsive and support cooperative cancellation. |
| NET-10 | Registration | Require explicit user registration or association; warn on duplicates. |
| NET-11 | History | Persist sessions and observations, including terminal status. |
| NET-12 | Refresh | Support manual refresh; periodic discovery is deferred to a later milestone. |

## Nonfunctional requirements
- Restrict discovery to authorized local networks and attached USB devices.
- Preserve legacy records during schema 3 migration; avoid automatic offline inference from missing advertisements.
- SQLite foreign keys enabled; stock changes transactional.
- Clear validation and error messages; no silent negative stock.
- Local persistence independent of packaged resource directory.
- Maintainable layered modules and repeatable pytest tests using temporary databases.
- CSV exports mitigate spreadsheet formula interpretation; imported rows may commit independently.

## Constraints
Threshold zero disables low-stock alerts. Zero quantity is out of stock; dashboard distribution is exclusive. Currency defaults to USD and SQLite REAL costs are approximate. Large CSV imports may block the GUI. Deleting a component can cascade to history and project associations.

## Verification
Automated tests reported passing. Physical hardware checks, real legacy migration, cancellation/shutdown and executable smoke tests remain pending. Classification is heuristic; not all devices advertise mDNS or expose USB identifiers. Periodic monitoring is not implemented in this milestone.
