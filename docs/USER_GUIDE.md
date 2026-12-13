# CircuitVault User Guide
Version 0.2.0

## Start
Run `python main.py` from the project root after installing requirements. Back up your database with the application closed before upgrading.

## Inventory
Open Components. Select Add Component and enter name and category, optionally manufacturer, part number, supplier, location, datasheet reference, quantity, minimum quantity and unit cost. Save. Use search, filters and sorting to find records. Select a row to edit or delete. Deletion can also remove stock history and project associations.

## Stock management
Select a component and choose Adjust Stock. Add or remove a quantity, or enter a corrected total. Provide a reason, review the preview and save. Removing more than available is rejected. Stock History shows recorded changes. A minimum of zero disables threshold alerts; zero stock is shown separately.

## CSV import and export
Generate a template from the Export menu. Required headers: `name,category`. Optional headers: `manufacturer,part_number,quantity,storage_location,datasheet,notes,unit_cost,minimum_quantity,supplier`.

Choose Import CSV and review the preview. Skip ignores duplicates; Update replaces their fields (blank optional fields may reset values); Merge adds imported quantities; Allow creates separate records. Invalid rows can fail while valid rows are saved. Review the result and export errors if needed. Back up before bulk imports. Export supports all, filtered or selected records and stock reports. Formula-like text may be prefixed with an apostrophe for spreadsheet safety.

## Dashboard and other pages
Dashboard displays inventory value, stock alerts, reorder estimates, categories and recent transactions. Reorder estimates target the minimum quantity, not a purchase order. Devices, Sensors and Projects retain their existing functions; device status is stored rather than live discovery.

## Troubleshooting
Use Tools > Database Information or Check Database Integrity. Development logs are in `data/logs/`; packaged Windows logs are under `%LOCALAPPDATA%/CircuitVault/logs/`. If a migration fails, preserve the database and logs before troubleshooting. Do not delete the database to resolve an error.
