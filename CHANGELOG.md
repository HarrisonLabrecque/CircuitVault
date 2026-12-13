# Changelog

## Unreleased
- Planned: network device discovery (v0.3.0).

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
