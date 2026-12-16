# CircuitVault User Guide
Version 0.3.0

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
Dashboard displays inventory value, stock alerts, reorder estimates, categories and recent transactions. Reorder estimates target the minimum quantity, not a purchase order. Devices, Sensors and Projects retain their existing functions; device status reflects recorded observations rather than continuous connectivity.

## Troubleshooting
Use Tools > Database Information or Check Database Integrity. Development logs are in `data/logs/`; packaged Windows logs are under `%LOCALAPPDATA%/CircuitVault/logs/`. If a migration fails, preserve the database and logs before troubleshooting. Do not delete the database to resolve an error.

## Discover and register hardware
1. Open Devices > Discover Devices.
2. Choose Network, USB or Combined. For network discovery select the local interface and confirm authorization. Use only networks you are permitted to inspect.
3. Start discovery and review progress. Network discovery requires advertised mDNS services; USB discovery lists attached serial devices without opening ports.
4. Review device type, address and classification confidence. Unknown classifications are normal when evidence is insufficient.
5. Select a saved observation and register it or associate it with a matching existing device. Review duplicate warnings and confirm identity before saving.
6. Open Discovery History to review previous sessions and observations. Use Refresh to update the registered device table.

Cancel requests cooperative shutdown; wait for completion before closing the application. If no devices appear, verify the selected interface, device advertisement and USB connection. Absence from discovery does not establish offline status. If saving fails, review the error and retry persistence where offered. Live sensor collection is not part of v0.3.0.

## Manual acceptance checklist
- Confirm Raspberry Pi and ESP32 discovery on an authorized network with mDNS enabled.
- Confirm attached USB serial device enumeration.
- Register and associate observations; verify history after restarting.
- Cancel an active scan and verify orderly shutdown.
- Test migration using a backup copy, and verify inventory remains intact.
- Smoke-test the packaged executable if built.

These checks are pending; automated tests alone do not establish hardware compatibility.
