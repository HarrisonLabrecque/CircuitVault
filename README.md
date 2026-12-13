# CircuitVault

**Development version: 0.2.0**

Desktop electronics component and inventory manager built with Python, PySide6 and SQLite.

## Features
- Component inventory, search, sorting and filtering
- Suppliers, storage locations, minimum stock and estimated inventory valuation
- Stock adjustments and transaction history
- CSV import previews, duplicate policies and exports
- Dashboard analytics, registered devices, manual sensor readings and projects

## Development setup
Use Python 3.10 or later. From the repository root:

```bash
python -m pip install -r requirements.txt
python main.py
python -m pytest tests -v --import-mode=importlib
```

Back up existing databases before migration. Source data is stored in `data/circuitvault.db`; the Windows packaged application uses `%LOCALAPPDATA%/CircuitVault/circuitvault.db`.

## Status
The developer reports that automated tests passed for v0.2.0. Manual verification, migration from a real v0.1.0 backup and packaged executable validation are not independently confirmed. Network discovery is planned for v0.3.0.

Development versions are tagged in Git; no further public releases are planned before v1.0.0. See `docs/RELEASE_POLICY.md`.
