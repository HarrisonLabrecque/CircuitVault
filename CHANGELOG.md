# Changelog

## Unreleased
- Planned: live sensor integration (v0.4.0).

## 0.3.0 — Development milestone (final validation pending)

### Added
- Schema 3 migration expanding device metadata and adding discovery sessions and records.
- Local interface selection, mDNS service discovery and USB serial enumeration.
- Heuristic hardware classification, observation history and explicit registration/association.
- Background discovery worker, progress and cooperative cancellation.
- Device editor, discovery dialog, history viewer and expanded dashboard statistics.

### Changed
- Shared database and discovery dependencies in the main window.
- Restored v0.2.0 inventory fixtures alongside discovery fixtures; removed outdated DevicesPage test substitution.
- Updated stylesheet and navigation integration.

### Verification
- Automated suite reported passing by developer; not independently rerun here.
- Physical hardware, migration from real backups, cancellation/shutdown and executable validation remain pending.
- Development tag only after acceptance; no GitHub Release.

## 0.2.0 — Development milestone

### Added
- Schema versioning and inventory migrations.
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
- Real legacy database migration and executable smoke tests remain to be confirmed.
- Development tag only; no public release.

## 0.1.0 — Initial release
- Component inventory, dashboard, registered devices, manual sensor readings and projects.
- SQLite persistence and Windows executable packaging.
