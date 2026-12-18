# CircuitVault — User Guide

**Applies through:** v0.5.0 | **Updated:** 2026-12-18

## Read this first

Use the section corresponding to the capability you want. Earlier sections remain useful, but newer sections supersede outdated instructions. CircuitVault is a development application after its initial release; labels may vary slightly across branches. See [README](../README.md) for dependencies and [TEST_PLAN](TEST_PLAN.md) for acceptance checks.

## v0.1.0

### Start and preserve your data

Activate your virtual environment and run `python main.py` from the repository root after installing requirements. Use Dashboard, Components, Devices, Projects and Sensors from the sidebar. A Windows executable, if built, launches without manually invoking Python.

The source database normally lives at `data/circuitvault.db`; a frozen Windows executable uses `%LOCALAPPDATA%/CircuitVault/circuitvault.db`. Close the app before copying a quiescent database, or use the application's SQLite backup facility where available. Keep dated backups outside the repository. Never distribute your working database.

### Core workflows
- Components: add name, category and optional manufacturer, part number, quantity, location, datasheet and notes. Edit/search/delete as needed.
- Devices: register hardware manually and enter identifying information and address where applicable.
- Projects: create named projects, add component associations and maintain status.
- Sensors: manually record a measurement for a registered device.
- Dashboard: inspect inventory, device and sensor totals.

Deleting records can affect associated project data or measurement history; read confirmation prompts.

## v0.2.0

### Inventory and stock

In Components, select Add Component and enter the required name/category and optional supplier, location, cost and minimum quantity. Use search, filters and sorting to find records. Select a row to edit or delete. Deletion can also remove stock history and project associations.

Select a component and Adjust Stock. Add/remove a quantity or enter the corrected total, supply a reason, review the preview and save. Removal beyond available stock is rejected. Stock History records changes. Minimum zero disables low-stock alerts; zero stock is separately identified.

### CSV import and export

Generate a template through the export UI. **Required headers:** `name,category`. Optional headers: `manufacturer,part_number,quantity,storage_location,datasheet,notes,unit_cost,minimum_quantity,supplier`.

Choose Import CSV and review its preview. Skip ignores duplicates; Update replaces fields (blank optional fields can reset values); Merge adds imported stock; Allow creates separate records. Invalid rows can fail while valid rows are saved. Review results and export errors if offered. Back up before bulk imports. Export all, filtered or selected records, or stock reports. Formula-like text may have a leading apostrophe for safety in spreadsheets.

### Dashboard and database utilities

Dashboard displays value estimates, stock alerts, reorder estimates, categories and recent transactions. Reorder estimates target minimum quantity rather than placing actual orders. Device status represents stored observations, not continuous health monitoring.

Use Tools > Database Information / Check Database Integrity where available. Logs are under `data/logs/` in source mode and `%LOCALAPPDATA%/CircuitVault/logs/` in a Windows frozen build. If migration fails, preserve the database and logs; do not delete the database.

## v0.3.0

### Discover and register hardware
1. Open Devices > Discover Devices.
2. Choose Network, USB or Combined. Select the authorized local interface for a network scan.
3. Start discovery and review progress. Network mode requires advertised mDNS services; USB enumeration requires a visible serial interface.
4. Review names, addresses, observed services and classification confidence. Unknown classifications are normal when evidence is insufficient.
5. Select an observation and explicitly register it or associate it with the matching registered device. Review duplicate warnings.
6. Open Discovery History to check saved sessions/results; Refresh updates the registered-device list.

Request cancellation and allow the worker to finish before closing. If no devices appear, check advertisements, interface and USB connection. Missing observations do not prove offline status. Manual registration remains possible.

### TCP reachability

For a registered network device, use the existing connectivity check against an actual listening port when authorized. A successful connection proves the selected service was reachable, not that the device's identity was verified or that sensor readings are available.

## v0.3.1

### Wi-Fi troubleshooting

1. Confirm the Raspberry Pi or ESP32 is on your authorized local network. Select the Wi-Fi adapter rather than a VPN or loopback interface.
2. Verify the hardware advertises a discoverable DNS-SD service. On a Pi with Avahi, if SSH is already enabled, a diagnostic advertisement can be published with `avahi-publish-service "Raspberry Pi 4B" _ssh._tcp 22`. Keep it running during discovery; use a distinct name for other devices.
3. If Windows prompts for Python/CircuitVault network permission, approve only the appropriate trusted private network. Do not disable firewall protection or allow broad public-network access. If the network is managed, ask its administrator.
4. Retry discovery. If needed run the existing `python -m network.mdns_discovery` diagnostic from the root and select the correct authorized interface.
5. Check the logs for IPv4/IPv6 transport, QU/QM query phases, service announcements and resolution failures. A device can respond to ping or TCP while its mDNS announcements fail to reach the application.
6. If it remains undetected, manually register its known identity and endpoint and use a TCP check.

USB enumeration only identifies hardware that exposes a supported serial port. A Raspberry Pi connected via a power-only cable, or a board not configured for a USB serial/gadget interface, is not guaranteed to be enumerated. Check the actual device and cable. The improved discovery dialog can be resized to inspect result columns and controls.

## v0.4.0

### Upgrade the development project

1. Close CircuitVault, commit/back up source and make a pre-upgrade SQLite backup. Do not overwrite it.
2. Review the v0.4 patch relative to the existing complete project; this is not a standalone app. Keep the previous inventory, projects, network and discovery modules.
3. Activate the existing virtual environment. Install current requirements and any unmerged v0.4 dependency additions (Matplotlib). If the supplied supplemental file exists:

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-v040.txt
python -m pytest tests/test_v040_sensor_pipeline.py -v
python -m pytest tests -v --tb=short
python main.py
```

4. Confirm the database reaches schema 4. Compare known component quantities, registered devices, projects and older sensor readings. Legacy readings should remain visible with Manual source.
5. If migration fails, capture logs; don't manually change the schema version. Older v0.3.x software needs the pre-upgrade schema 3 backup, not the upgraded database.

### Configure a sensor

A device must already be registered (manually or from discovery).

1. Open Sensors and choose **Configure sensor**.
2. Select the registered device. Enter name, metric and unit exactly as the publisher sends them.
3. Enter optional minimum/maximum values, description and an enabled state.
4. Save and inspect the **Configured sensors** tab.

Example configuration: Name temperature, Metric temperature, Unit C, Minimum -20, Maximum 80, Enabled. These limits are example application checks, not hardware safety ratings.

Use Edit selected sensor for description/bounds/enabled changes. Once readings exist, changing the device/name/metric/unit is not allowed; create a new definition. Removing a sensor definition keeps its historic readings but clears their sensor link. Deleting a registered device can remove its associated data.

### Manual readings

Choose **Manual reading**, select the device, select a configured sensor or provide a legacy-style name/metric/unit, enter a finite value and save. A matching configured sensor must satisfy its enabled state, unit and bounds. The **Readings** tab records Manual as its source.

### Publish the telemetry format

CircuitVault is the receiver. A separately implemented device publisher must already send one UTF-8 measurement per newline. Choose JSON or CSV to match the device.

**JSON**
```json
{"sensor_name":"temperature","metric":"temperature","value":22.5,"unit":"C"}
```

**CSV** (no header)
```text
temperature,temperature,22.5,C
```

A newline must follow each record. Maximum frame length is 8192 bytes before the newline. Supply an optional ISO-8601 timestamp (JSON timestamp or fifth CSV field); for example `2026-12-18T14:00:00Z`. Without a timestamp the receiver uses receipt time. Timezone-naive times are interpreted as UTC. Unsupported values or mismatched definitions are rejected.

### Start serial acquisition
1. Confirm that the device appears as a serial port (e.g. COM5, example only), and its firmware emits the supported format.
2. Close other serial monitors that may be using that port. Some boards reset when the serial port opens.
3. Select **Start acquisition**, choose the device and **Serial**, enter the actual port, baud rate, format and minimum interval (seconds).
4. Confirm that you are authorized to read the telemetry and start. Check status and saved/rejected counts.

### Start TCP acquisition
1. Ensure the Pi or other registered device has a separate telemetry server already running and sending the supported frames.
2. Select **Start acquisition** > **TCP**. Enter the actual hostname/IP and telemetry port, not a discovery service port unless it genuinely carries that protocol.
3. Set the format and interval, confirm authorization, and start.

The dialog's example TCP port is 8765. CircuitVault does not create that server on your Pi, and SSH port 22 is not a CircuitVault telemetry stream. A successful ping or TCP reachability check does not mean data is being published. Use only a trusted authorized local network; TCP telemetry is unencrypted and unauthenticated.

### Observe, export and stop
- The Readings tab shows timestamp, device, name, metric, value, unit and source. Filter by device and sensor.
- The plot displays a single series from up to 500 recent matching records; choose one sensor for a consistent graph. The history display is bounded, not a deletion of older measurements.
- The Sessions tab displays recent runs with adapter, endpoint, state, saved/rejected counts and start time. Dashboard summarizes sensor definitions, stored readings and run counts.
- The interval limits processing speed; it does not configure the publisher or guarantee a sampling frequency. Configure the publisher at a compatible rate.
- Choose **Stop acquisition** and wait for completion before changing definitions or closing CircuitVault. If a close is deferred, try again after the worker finishes.
- Choose **Export CSV** and a destination. Exports the latest 10,000 matching readings at most, with timestamps and provenance. Use a new file or explicitly confirm overwrite in your file chooser.
- Session counters are historical acquisition results. Deleting a reading does not decrement those totals.

### Troubleshooting

| Symptom | What to check |
|---|---|
| No sensor readings | Publisher running? Using newline termination? Correct format, selected device, exact name/metric/unit? |
| TCP connection fails | Correct host/telemetry port? Is the server listening and reachable? Appropriate private-network permission? |
| TCP connects but no data | The service must emit supported measurement frames; SSH/reachability alone is insufficient. |
| Serial device missing/busy | Data-capable cable, device driver, correct COM port and no competing serial monitor. |
| Rejected frames increase | Inspect status/logs for invalid JSON/CSV, unknown/disabled sensor, unit mismatch, bounds or invalid numeric values. |
| Plot empty | Verify stored rows and the filter; install Matplotlib in the active environment. |
| UI not closing immediately | Request stop and allow connection/read/cleanup to finish; do not force-kill the program. |
| Historical session stuck Running | An unexpected exit may leave it recorded as Running. No automatic recovery is available yet. |
| Test expects schema 3 | Current schema is 4; preserve old-schema fixtures but update current-schema assertions. |
| Qt property error in navigation tests | Use the real upgraded page or a test double accepting its actual injected dependencies, not plain QWidget. |

### TerraCore / ROS 2

Native ROS 2 subscriptions are not implemented. A separately written TerraCore TCP publisher can target the documented telemetry format. No `rclpy` install is required for this version.

### Acceptance

Before tagging, follow [the v0.4.0 test plan](TEST_PLAN.md#v040), including real serial/TCP publishers, GUI responsiveness, old data migration and packaging. Circuit designer/simulator features belong to planned future milestones.

## v0.5.0

### Local monitoring

1. Use Monitoring in CircuitVault (Ctrl+6).
2. Open Settings. Select This computer, choose a delay and optionally enter CPU, memory, disk, hottest-sensor or GPU temperature upper limits. Blank fields disable their warnings. Settings save thresholds per target. After restart the source and delay return to local and five seconds.
3. Choose Start. The latest table shows all available counters. The graph displays the selected metric for up to 180 recent samples. Amber points indicate threshold crossings or readings still above the limit. Warnings are visual only.
4. Choose Stop and wait for the worker to finish before closing. If a close request is deferred, close again after collection ends.
5. Pick a session from the 100 most recent sessions. Export CSV to a new file to save the complete selected session. Each record contains session ID, target, UTC capture time, metric, value, unit and warning flag. The database keeps older sessions until you manage them separately.

Network and disk rates need a second sample. A dash or Unavailable means that no value was returned. The temperature card reports the hottest exposed sensor. On Windows psutil may expose no temperature. NVIDIA GPU support uses the optional nvidia-ml-py package, installed drivers and GPU index 0.

### Raspberry Pi or other trusted Linux host

Use an existing SSH alias such as `my-pi` with a configured user and key. Verify the host key through your normal trusted setup. The application will fail if the host is unknown or requires an interactive password. On the Pi, ensure Python 3.10+ and psutil are available to python3. On Ubuntu you can use `sudo apt install python3-psutil` if needed.

From the extracted package root, use OpenSSH in a terminal to copy the dedicated agent ZIP to your own host. Replace my-pi with the configured alias.

```bash
scp CircuitVault-Pi-agent.zip my-pi:~/
ssh my-pi
mkdir -p ~/circuitvault
python3 -m zipfile -e ~/CircuitVault-Pi-agent.zip ~/circuitvault
python3 ~/circuitvault/agent/circuitvault_agent.py
exit
```

The command should print one JSON object containing system and metrics. Use a dedicated directory for these files. The desktop runs that command once per sampling cycle. No background daemon is required.

In Settings choose Remote SSH agent, enter the same host alias, choose a delay, confirm permission, save and start. The username belongs in your SSH configuration. Enter only the alias or IPv4 address. Try a 10–30 second delay for remote collection. On failure inspect the status line and test the same SSH command manually. Remote fields are independent of the Devices page. Thresholds use the alias, so use a consistent name.

### Troubleshooting

- A failed SSH request ends its session. Check the host key, SSH key access, Python environment and installed agent, then restart.
- Missing measurements can reflect hardware or driver support. Confirm a graph metric exists in the table.
- Failed exports can mean a filename already exists. Use a fresh file.
- The display is bounded and the database continues to grow. Choose a suitable delay and periodically back up the database.
- A previous Running entry after a crash is a historical record. Check the current controls before assuming collection is active.
