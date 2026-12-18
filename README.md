# CircuitVault

Desktop electronics inventory, device discovery, project management and sensor telemetry application built with Python, PySide6 and SQLite.

**Current development version:** v0.5.0 · **Database schema:** 5 · **Public release:** v0.1.0 (historical)  
**Documentation updated:** 2026-12-18

> v0.5.0 is in development. See [installation and preview instructions](START_HERE.md). The historical v0.1.0 release remains published. Subsequent versions receive development tags; no additional GitHub Releases are planned before v1.0.0.

## Getting started

Use Python 3.10 or later, a virtual environment, and the complete CircuitVault repository. From its root:

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-v050.txt
python -m pytest tests -v --tb=short
python main.py
```

If the v0.4.0 dependencies have not been merged into the existing requirements file, also install the supplied `requirements-v040.txt`, if present. The application uses PySide6, psutil, zeroconf, pyserial and Matplotlib. pytest and pytest-qt are development dependencies. PyInstaller is used for Windows packaging. ROS 2 is not required for this version.

Back up the database before upgrading. Source mode normally uses `data/circuitvault.db`; Windows frozen mode uses `%LOCALAPPDATA%/CircuitVault/circuitvault.db` (with a home-directory fallback). Do not bundle the live database inside an executable.

## Documentation

| Document | Purpose |
|---|---|
| [CHANGELOG.md](CHANGELOG.md) | Version-by-version history of changes |
| [Software requirements](docs/SRS.md) | Requirements and acceptance criteria |
| [Software design](docs/SDD.md) | Architecture, data and module contracts |
| [User guide](docs/USER_GUIDE.md) | Setup, workflows and troubleshooting |
| [Test plan](docs/TEST_PLAN.md) | Regression, migration and hardware acceptance |
| [Development roadmap](docs/ROADMAP.md) | Completed, current and proposed milestones |
| [Release policy](docs/RELEASE_POLICY.md) | Version tags, acceptance and publication |
| LICENSE | Existing repository license; unchanged |

The documents use a cumulative, chronological version history. Each version section describes what that version introduced or changed. Earlier sections are historical and are not automatically current instructions. Append the next version under a new second-level heading; update shared setup and status only as needed.

## v0.1.0

**Foundation — historical public release.**

- Component inventory (name, category, manufacturer, part number, quantity, location, datasheet and notes).
- Dashboard, registered devices, projects and manual sensor readings.
- SQLite storage and Windows executable packaging.

## v0.2.0

**Inventory enhancements — development milestone.**

- Supplier, unit cost, minimum stock and estimated inventory valuation.
- Stock adjustments, transaction history, search and filtering.
- CSV import previews, duplicate-handling policies and export.
- Inventory statistics, database migration framework and automated regression tests.
- Schema 2. Automated testing was reported passing by the developer.

## v0.3.0

**Network and USB discovery — development milestone.**

- Authorized mDNS/DNS-SD discovery on a selected interface and USB serial enumeration.
- Heuristic hardware classification, explicit registration and discovery history.
- Background discovery with progress and cooperative cancellation.
- Expanded device metadata and dashboard statistics; schema 3.
- Automated testing was reported passing; physical coverage was initially incomplete.

## v0.3.1

**Wi-Fi discovery and connectivity improvements — development patch.**

- Improved adapter selection, IPv4/IPv6 reception where available, query modes, resolution retries and diagnostics.
- Continued support for manual registration and TCP connectivity checks.
- Improved resizing of the Discover Devices dialog.
- Developer reported working discovery after Windows allowed Python's network access, successful TCP connectivity and passing tests. Detection of all Raspberry Pi/ESP32/USB hardware is not guaranteed.
- No schema change; uses schema 3. This is service discovery, not exhaustive enumeration of every device on Wi-Fi.

## v0.4.0

**Live sensor integration — milestone closed by the developer.**

- Configurable sensors associated with registered devices; optional value bounds and exact unit matching.
- Read-only serial (USB/COM/UART) and TCP telemetry sessions, with explicit endpoints and JSON or CSV frames.
- Input validation, session tracking, stored measurements and rejected-frame counters.
- Background acquisition with cancellation, filtered readings, single-series Matplotlib graph and CSV export.
- Manual sensor readings retained; new dashboard sensor/acquisition summaries.
- Schema 4 preserves earlier data and extends sensor readings with sensor/session references and provenance.
- A reserved ROS 2 adapter contract is included, but native ROS 2 / TerraCore subscriptions are not implemented.

**Quick workflow:** register a device → configure sensor → run the authorized telemetry publisher → start acquisition → inspect graph/readings → stop → export CSV. An SSH advertisement or TCP reachability check is not itself a telemetry stream.

**Verification:** the supplied development archive records 20 passing core tests (temporary database, simulated serial and acquisition, TCP loopback). The full integrated Windows application, real hardware, migration of a real backup and one-file executable must be accepted separately. The latest reported v0.4 test output showed outdated schema assertions and Qt page substitutes; final full-suite success has not been confirmed here.

**Upgrade:** preserve your v0.3.1 database backup. A schema-3-only application cannot open schema 4; restore the older backup in a separate location if rolling back. See the [user guide](docs/USER_GUIDE.md#v040) and [test plan](docs/TEST_PLAN.md#v040).

Circuit design and simulation are proposed future capabilities, not included in v0.4.0.

## v0.5.0

**Hardware monitoring — development build.** Monitor one local computer or a configured remote SSH host, save samples and review historical sessions. The Monitoring page adds CPU, memory, swap, disk, network, uptime and supported temperature/GPU counters. Choose a series to graph, set warning thresholds and export a session to CSV. Dashboard adds session and sample totals.

Install the supplemental requirements, preserve your database backup and review [START_HERE.md](START_HERE.md) before upgrading to schema 5. Use `python preview_monitoring.py` to try the page separately. [Remote setup](docs/USER_GUIDE.md#v050) and [test coverage](docs/TEST_PLAN.md#v050) describe prerequisites and limitations.
