# Software Requirements Specification
Version 0.2.0 | Development baseline

## Purpose and scope
Manage electronics inventory, registered devices, manual sensor readings and projects locally. Live network discovery and sensor collection are outside this version.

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

## Nonfunctional requirements
- SQLite foreign keys enabled; stock changes transactional.
- Clear validation and error messages; no silent negative stock.
- Local persistence independent of packaged resource directory.
- Maintainable layered modules and repeatable pytest tests using temporary databases.
- CSV exports mitigate spreadsheet formula interpretation; imported rows may commit independently.

## Constraints
Threshold zero disables low-stock alerts. Zero quantity is out of stock; dashboard distribution is exclusive. Currency defaults to USD and SQLite REAL costs are approximate. Large CSV imports may block the GUI. Deleting a component can cascade to history and project associations.

## Verification
Automated tests reported passing; legacy migration, shared database paths and executable verification remain manual acceptance checks.
