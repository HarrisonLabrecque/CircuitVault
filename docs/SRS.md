# CircuitVault — Software Requirements Specification

**Document baseline:** v0.5.0 | **Updated:** 2026-12-18

## Document scope

CircuitVault supports local electronics inventory, device management, project records and sensor telemetry. It targets desktop users and keeps persistent data in SQLite. Requirements are cumulative unless explicitly superseded. Historic sections describe the scope at each milestone; later sections add or amend it. IDs are permanent; retain them when adding future versions. Criteria below define expected behavior, not evidence of a passing test.

## v0.1.0

### Foundation
| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR-01 | Component CRUD | Valid records can be added, retrieved, edited and deleted. |
| FR-10 | Core management | Devices, manual sensor readings and projects can be stored and retrieved. |
| CORE-01 | Local persistence | Records survive a clean shutdown and restart. |
| CORE-02 | Dashboard | Provide inventory, device and reading summaries. |
| CORE-03 | Desktop access | Provide page navigation and accessible data-entry dialogs. |

The original release supports SQLite, PySide6 and Windows packaging. Later versions retain these functions.

## v0.2.0

### Inventory requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR-02 | Search and filtering | Search and category, supplier, manufacturer, location and stock filters return matching records. |
| FR-03 | Inventory fields | Store nonnegative quantity, minimum quantity and unit cost, plus supplier and location. |
| FR-04 | Stock changes | Add, remove and correct stock; reject negative resulting quantity and zero changes. |
| FR-05 | History | Record previous quantity, delta, new quantity, reason and timestamp atomically with stock updates. |
| FR-06 | Duplicate handling | Detect matching part number/manufacturer or fallback identity; allow explicit override. |
| FR-07 | CSV | Preview invalid and duplicate rows; support skip, update, merge and allow; export inventory and history. |
| FR-08 | Dashboard | Show record counts, total units, valuation, stock distribution and reorder estimates. |
| FR-09 | Migration | Preserve existing records while adding fields and history; reject unsupported newer schema. |

### Constraints
- Threshold zero disables low-stock alerts; zero quantity is out of stock.
- Currency defaults to USD; SQLite REAL costs are approximate.
- Large inventory CSV imports may block the GUI; valid rows may commit independently.
- Formula-like spreadsheet text must be mitigated on export.
- SQLite foreign keys are enabled; stock changes are transactional.
- Component deletion may cascade to stock history and project associations.

## v0.3.0

### Discovery requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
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
| NET-12 | Refresh | Support manual refresh; continuous monitoring is deferred. |
| NET-13 | Reachability | Explicit TCP checks report service reachability without claiming hardware identity. |

### Nonfunctional requirements
Discovery is authorized local-network and attached-USB activity only. Schema 3 migration preserves earlier records. Missing advertisements do not establish offline status. Device classification is heuristic; not all hardware publishes mDNS or exposes USB identifiers.

## v0.3.1

### Amendments to discovery
| ID | Requirement | Acceptance criterion |
|---|---|---|
| NET-14 | Interface binding | Browse on the chosen eligible Wi-Fi adapter; retain IPv4 fallback if optional IPv6 setup fails. |
| NET-15 | Reception and resolution | Use alternate DNS-SD query modes, bounded browsing/resolution and useful failure diagnostics. |
| NET-16 | Identity and services | Retain distinct services from one host and preserve usable advertised endpoints. |
| NET-17 | Discovery UI usability | User can resize the discovery dialog and access progress, results and action buttons. |

Schema 3 remains unchanged. The scanner cannot guarantee discovery of unadvertised devices. The application must not automatically alter firewall rules or register unknown devices. Manual registration remains available.

## v0.4.0

### Scope

Collect, validate, persist and visualize live measurements published by previously registered devices. Serial and TCP are supported transports. ROS 2 is only an adapter extension point; device polling commands, actuator control, continuous hardware health monitoring and circuit simulation are outside this version.

### Functional requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
| SEN-01 | Sensor definitions | Create, view, edit and delete definitions linked to a valid registered device; support description, units, bounds and enabled state. |
| SEN-02 | Identity | Prevent duplicate device/name/metric definitions; reject invalid IDs and inconsistent bounds. |
| SEN-03 | History protection | Reject changes to device/name/metric/unit when attached readings exist; deleting a definition retains its readings with a null link. |
| SEN-04 | Manual measurement | Store finite manual values, including legitimate legacy-style readings without definitions. Matching configured sensors must pass validation. |
| SEN-05 | Serial input | Open the explicitly chosen serial endpoint at the configured baud rate and read newline-delimited data; close the port on completion or error. |
| SEN-06 | TCP input | Connect to the explicitly chosen telemetry server and port; process incoming frames and handle disconnect/failure. |
| SEN-07 | Framing and parsing | Accept newline-terminated UTF-8 JSON objects or headerless CSV with sensor name, metric, value, unit and optional timestamp; reject malformed/oversized frames. |
| SEN-08 | Validation | Reject unknown or disabled live sensors, conflicting IDs, unit mismatches, boolean/non-finite or out-of-bounds values. |
| SEN-09 | Timestamps | Store normalized measurement time and receipt time; assume UTC for timezone-naive timestamps. |
| SEN-10 | Provenance | Associate live readings with their correct device, sensor, session and source type. |
| SEN-11 | Session records | Persist start/end, endpoint, adapter, status and counts; received equals saved plus rejected. |
| SEN-12 | Background execution | Run acquisition off the GUI thread; prevent concurrent acquisitions in the same manager and expose cooperative cancellation. |
| SEN-13 | Stop and errors | Release adapters/manager lock, finalize session and report failures; wait for worker shutdown rather than killing it. |
| SEN-14 | Filtered history | Filter by device and sensor, display up to 500 recent records, and review acquisitions. |
| SEN-15 | Plot | Display a single device/name/metric/unit series at a time with time and value/unit labels; do not conflate heterogeneous series. |
| SEN-16 | Export | Export up to 10,000 latest matching rows in UTF-8 CSV with provenance, timestamps and spreadsheet-text mitigation. |
| SEN-17 | Dashboard | Show sensor/recent reading and acquisition totals, and refresh after changes. |
| SEN-18 | Schema migration | Upgrade schema 3 to 4 without deleting legacy components, devices, projects, discovery records or measurements; backfill legacy acquisition source/receipt fields. |
| SEN-19 | Authorization | Require explicit device/endpoint selection and authorization acknowledgement before opening acquisition from the GUI. |
| SEN-20 | Reserved adapter | Make unsupported ROS 2 acquisition fail clearly, without requiring ROS 2 packages. |

### Nonfunctional and compatibility requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
| NFR-01 | Data integrity | Use transactions, foreign keys, validated model input, indexed history queries and rollback on failure. |
| NFR-02 | Responsiveness | Bound displayed data; refresh acquisition UI approximately once per second when new data arrives. |
| NFR-03 | Bounded input | Limit frames to 8192 bytes before newline; recover from malformed/oversized frames. |
| NFR-04 | Read-only telemetry | Do not send hardware commands; use authorized trusted local endpoints. No claim of secure TCP transport. |
| NFR-05 | Persistence | Database and logs reside outside bundled resources; migrations reject unsupported newer versions. |
| NFR-06 | Testability | Core tests use temporary SQLite databases and simulated inputs; GUI mocks use actual constructor contracts. |
| NFR-07 | Compatibility | Retain v0.1–v0.3.1 inventory, project, device, discovery and TCP reachability workflows. Verify against full repository. |
| NFR-08 | Packaging | One-file Windows build should bundle PySide6, Matplotlib assets and stylesheet while retaining persistent external database. Smoke test required. |

### Operational constraints
- A publisher must already send supported frames. No automatic provisioning, conversion between units or native ROS 2 subscriptions.
- One session per GUI acquisition controller; processing interval is 0.05–3600 s, not a guaranteed measurement rate. Default 1 s.
- Default TCP example port 8765 is not a discovery/SSH service. TCP is unencrypted and unauthenticated. Do not expose the protocol to untrusted networks.
- Reads are bounded, but connection setup and DNS can delay cancellation. Unexpected termination can leave a historical Running session.
- Session counts record acquisition outcomes, not the current number of retained measurements. Device deletion cascades to its sensors, sessions and readings.
- Schema 4 is not backward-compatible with earlier software limited to schema 3.

### Verification and next-version boundary
See [TEST_PLAN.md](TEST_PLAN.md#v040) for traceability and acceptance. The supplied core patch reports 20 tests passing; integrated GUI, physical hardware, old backup and packed-executable acceptance remain to be confirmed. Future circuit editor/simulator requirements belong in future version sections only once their scope is accepted.

## v0.5.0

The operator starts one monitoring session from the desktop. Missing platform counters appear as unavailable. Each sample belongs to one session. The existing sensor acquisition pipeline remains independent.

| ID | Requirement | Acceptance |
|---|---|---|
| HW-01 | CPU | Display usage and frequency when supported |
| HW-02 | Memory | Report RAM usage, capacity and swap percentage |
| HW-03 | Disk | Show home-volume usage/free space and available aggregate I/O rates |
| HW-04 | Network | Compute host-wide upload/download from monotonic deltas and skip counter resets |
| HW-05 | Temperature | Identify the hottest available sensor, showing unavailable if absent |
| HW-06 | Remote | Read validated metrics from an authorized, known SSH host using the provided Pi agent |
| HW-07 | GPU | Read supported NVIDIA GPU 0 metrics when accessible, tolerate unavailable NVML |
| HW-08 | System | Record platform, hostname, architecture, logical CPU count and uptime where supported |
| HW-09 | History | Save atomic snapshots and load recent sessions after restart |
| HW-10 | Visualization | Graph one selected metric over UTC time from up to 180 snapshots |
| HW-11 | Warnings | Persist per-target upper limits and flag readings at or above a limit |
| HW-12 | UI | Provide start/stop, source, cards, table, status and dashboard summaries |
| HW-13 | Export | Export all recorded metrics in one selected stopped session to a new CSV |

The collection delay is 1–3600 seconds after a sample. Collect only on explicit Start. Preserve historical warning flags when limits change. Stop cooperatively and keep the window alive until the worker ends. Preserve existing data through the schema upgrade. The application stores no SSH passwords.
