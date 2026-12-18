"""
CircuitVault v0.5.0 - Devices Page Tests
File: tests/gui/test_devices_page.py

Tests:
    - Page initialization
    - Device statistics
    - Device table configuration
    - Device registration
    - Device editing
    - Device removal
    - Dialog cancellation
    - Device searching
    - Device type filtering
    - Connection filtering
    - Status filtering
    - Discovery method filtering
    - Combined filters
    - Device sorting
    - Filter resetting
    - Device selection
    - Toolbar control states
    - Device details
    - Connectivity validation
    - Simulated connectivity verification
    - Discovery service integration
    - Discovery history
    - Change notification signals
    - Safe application shutdown

Uses a real temporary SQLite database and DeviceRepository.
Modal dialogs and discovery operations are simulated.
No physical hardware or external network access required.

Based on the supplied DevicesPage implementation.
Runtime verification pending.
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from PySide6.QtCore import Qt, Signal

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QMessageBox,
    QPlainTextEdit,
)

import app.pages.devices_page as module

from database.database import DatabaseManager
from database.device_repository import DeviceRepository

from models.device import (
    Device,
    DeviceStatus,
)


# ============================================================
# DATABASE FIXTURE
# ============================================================

@pytest.fixture
def devices_database(tmp_path):
    """Create an isolated device database."""

    database = DatabaseManager(
        tmp_path / "devices_test.db"
    )

    database.initialize_database()

    return database


# ============================================================
# DEVICE REPOSITORY FIXTURE
# ============================================================

@pytest.fixture
def device_repository(devices_database):
    """Create a repository using the temporary database."""

    return DeviceRepository(devices_database)


# ============================================================
# DISCOVERY SERVICE FIXTURE
# ============================================================

@pytest.fixture
def discovery_service():
    """Create a simulated discovery service."""

    service = Mock()

    service.is_running = False

    return service


# ============================================================
# MESSAGE BOX FIXTURE
# ============================================================

@pytest.fixture(autouse=True)
def message_boxes(monkeypatch):
    """Prevent modal message boxes from blocking tests."""

    messages = SimpleNamespace(
        critical=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        warning=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        information=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        question=Mock(
            return_value=QMessageBox.StandardButton.Yes
        ),
    )

    for name in (
        "critical",
        "warning",
        "information",
        "question",
    ):

        monkeypatch.setattr(
            QMessageBox,
            name,
            getattr(messages, name),
        )

    return messages


# ============================================================
# SAMPLE DEVICES
# ============================================================

@pytest.fixture
def sample_devices(devices_database):
    """Insert representative device records."""

    with devices_database.get_connection() as conn:

        raspberry_pi_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type,
                manufacturer,
                model,
                hostname,
                ip_address,
                port,
                connection_type,
                discovery_method,
                discovery_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "Raspberry Pi 4B",
            "Raspberry Pi",
            "Raspberry Pi",
            "4B",
            "test-pi.local",
            "192.0.2.10",
            22,
            "Network",
            "mDNS",
            "Online",
        )).lastrowid

        esp32_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type,
                manufacturer,
                connection_type,
                discovery_method,
                discovery_status,
                serial_port
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "ESP32 Development Board",
            "ESP32",
            "Espressif",
            "USB",
            "Serial",
            "Offline",
            "COM3",
        )).lastrowid

        arduino_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type,
                manufacturer,
                connection_type,
                discovery_method,
                discovery_status
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Arduino Uno",
            "Arduino",
            "Arduino",
            "Manual",
            "Manual",
            "Unknown",
        )).lastrowid

    return {
        "raspberry_pi": raspberry_pi_id,
        "esp32": esp32_id,
        "arduino": arduino_id,
    }


# ============================================================
# DEVICES PAGE FIXTURES
# ============================================================

@pytest.fixture
def empty_page(
    qtbot,
    devices_database,
    device_repository,
    discovery_service,
):
    """Create a devices page without registered devices."""

    page = module.DevicesPage(
        database=devices_database,
        device_repository=device_repository,
        discovery_service=discovery_service,
    )

    qtbot.addWidget(page)

    yield page

    discovery_service.is_running = False
    page.shutdown()


@pytest.fixture
def page(
    qtbot,
    devices_database,
    device_repository,
    discovery_service,
    sample_devices,
):
    """Create a populated devices page."""

    widget = module.DevicesPage(
        database=devices_database,
        device_repository=device_repository,
        discovery_service=discovery_service,
    )

    qtbot.addWidget(widget)

    yield widget

    discovery_service.is_running = False
    widget.shutdown()


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def displayed_names(page):
    """Return device names displayed in the table."""

    return [
        page.devices_table.item(row, 1).text()
        for row in range(page.devices_table.rowCount())
    ]


def select_filter(combo_box, value):
    """Select a filter using its stored data."""

    index = combo_box.findData(value)

    assert index >= 0

    combo_box.setCurrentIndex(index)


def mock_device_dialog(
    monkeypatch,
    device=None,
    accepted=True,
):
    """Replace DeviceDialog with a simulated modal dialog."""

    dialog = Mock()

    dialog.exec.return_value = (
        QDialog.DialogCode.Accepted
        if accepted
        else QDialog.DialogCode.Rejected
    )

    dialog.get_device.return_value = device

    factory = Mock(return_value=dialog)

    monkeypatch.setattr(
        module,
        "DeviceDialog",
        factory,
    )

    return factory, dialog


# ============================================================
# PAGE INITIALIZATION
# ============================================================

def test_page_initialization(page):
    """Verify that the devices page initializes."""

    assert page.objectName() == "DevicesPage"
    assert page.database is not None
    assert page.device_repository is not None
    assert page.discovery_service is not None


def test_empty_page(empty_page):
    """Verify initialization without registered devices."""

    assert empty_page.get_device_count() == 0
    assert empty_page.get_filtered_device_count() == 0
    assert empty_page.devices_table.rowCount() == 0

    assert (
        empty_page.record_count_label.text()
        == "Showing 0 of 0 devices"
    )


def test_device_loading(page):
    """Verify registered devices are loaded."""

    assert page.get_device_count() == 3
    assert page.get_filtered_device_count() == 3
    assert page.devices_table.rowCount() == 3

    assert set(displayed_names(page)) == {
        "Arduino Uno",
        "ESP32 Development Board",
        "Raspberry Pi 4B",
    }


# ============================================================
# DEVICE TABLE CONFIGURATION
# ============================================================

def test_table_columns(page):
    """Verify device table column configuration."""

    expected_headers = [
        "ID",
        "Device Name",
        "Device Type",
        "Manufacturer",
        "Model",
        "Connection",
        "Address",
        "Hostname",
        "Discovery Method",
        "Status",
        "Last Seen",
        "Last Discovered",
    ]

    table = page.devices_table

    assert table.columnCount() == 12

    headers = [
        table.horizontalHeaderItem(index).text()
        for index in range(table.columnCount())
    ]

    assert headers == expected_headers


def test_hidden_id_column(page):
    """Verify the internal database ID is hidden."""

    assert page.devices_table.isColumnHidden(0)


def test_table_read_only(page):
    """Verify direct table editing is disabled."""

    assert (
        page.devices_table.editTriggers()
        == QAbstractItemView.EditTrigger.NoEditTriggers
    )


def test_table_selection_configuration(page):
    """Verify single-row selection."""

    table = page.devices_table

    assert (
        table.selectionBehavior()
        == QAbstractItemView.SelectionBehavior.SelectRows
    )

    assert (
        table.selectionMode()
        == QAbstractItemView.SelectionMode.SingleSelection
    )


def test_device_id_storage(page, sample_devices):
    """Verify database IDs are stored in table items."""

    actual_ids = {
        page.devices_table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        for row in range(page.devices_table.rowCount())
    }

    assert actual_ids == set(sample_devices.values())


# ============================================================
# DEVICE STATISTICS
# ============================================================

def test_empty_statistics(empty_page):
    """Verify all statistics are zero on an empty database."""

    cards = (
        empty_page.total_devices_card,
        empty_page.online_devices_card,
        empty_page.offline_devices_card,
        empty_page.unknown_devices_card,
        empty_page.network_devices_card,
        empty_page.usb_devices_card,
        empty_page.manual_devices_card,
        empty_page.discovered_devices_card,
    )

    for card in cards:

        assert card.value_label.text() == "0"


@pytest.mark.parametrize(
    "card_name, expected",
    [
        ("total_devices_card", "3"),
        ("online_devices_card", "1"),
        ("offline_devices_card", "1"),
        ("unknown_devices_card", "1"),
        ("network_devices_card", "1"),
        ("usb_devices_card", "1"),
        ("manual_devices_card", "1"),
        ("discovered_devices_card", "2"),
    ],
)
def test_device_statistics(page, card_name, expected):
    """Verify statistics cards reflect database records."""

    card = getattr(page, card_name)

    assert card.value_label.text() == expected


# ============================================================
# DEVICE SEARCHING
# ============================================================

@pytest.mark.parametrize(
    "query, expected",
    [
        ("raspberry", ["Raspberry Pi 4B"]),
        ("ESP32", ["ESP32 Development Board"]),
        ("arduino", ["Arduino Uno"]),
        ("espressif", ["ESP32 Development Board"]),
        ("test-pi.local", ["Raspberry Pi 4B"]),
        ("192.0.2.10", ["Raspberry Pi 4B"]),
        ("COM3", ["ESP32 Development Board"]),
        ("  raspberry  ", ["Raspberry Pi 4B"]),
        ("nonexistent-device", []),
    ],
)
def test_device_search(page, qtbot, query, expected):
    """Verify case-insensitive device searching."""

    page.search_input.setText(query)

    qtbot.waitUntil(
        lambda: not page.search_timer.isActive(),
        timeout=2000,
    )

    assert displayed_names(page) == expected

    assert (
        page.get_filtered_device_count()
        == len(expected)
    )


def test_search_record_count(page):
    """Verify the record count reflects filtered results."""

    page.search_input.setText("ESP32")

    page.apply_filters()

    assert (
        page.record_count_label.text()
        == "Showing 1 of 3 devices"
    )


# ============================================================
# DEVICE TYPE FILTERING
# ============================================================

@pytest.mark.parametrize(
    "device_type, expected",
    [
        ("Raspberry Pi", "Raspberry Pi 4B"),
        ("ESP32", "ESP32 Development Board"),
        ("Arduino", "Arduino Uno"),
    ],
)
def test_device_type_filter(page, device_type, expected):
    """Verify filtering by device type."""

    select_filter(
        page.device_type_filter,
        device_type,
    )

    assert displayed_names(page) == [expected]


# ============================================================
# CONNECTION FILTERING
# ============================================================

@pytest.mark.parametrize(
    "connection_type, expected",
    [
        ("Network", "Raspberry Pi 4B"),
        ("USB", "ESP32 Development Board"),
        ("Manual", "Arduino Uno"),
    ],
)
def test_connection_filter(
    page,
    connection_type,
    expected,
):
    """Verify filtering by connection type."""

    select_filter(
        page.connection_filter,
        connection_type,
    )

    assert displayed_names(page) == [expected]


# ============================================================
# STATUS FILTERING
# ============================================================

@pytest.mark.parametrize(
    "status, expected",
    [
        ("Online", "Raspberry Pi 4B"),
        ("Offline", "ESP32 Development Board"),
        ("Unknown", "Arduino Uno"),
    ],
)
def test_status_filter(page, status, expected):
    """Verify filtering by recorded device status."""

    select_filter(
        page.status_filter,
        status,
    )

    assert displayed_names(page) == [expected]


# ============================================================
# DISCOVERY METHOD FILTERING
# ============================================================

@pytest.mark.parametrize(
    "method, expected",
    [
        ("mDNS", "Raspberry Pi 4B"),
        ("Serial", "ESP32 Development Board"),
        ("Manual", "Arduino Uno"),
    ],
)
def test_discovery_method_filter(
    page,
    method,
    expected,
):
    """Verify filtering by discovery method."""

    select_filter(
        page.method_filter,
        method,
    )

    assert displayed_names(page) == [expected]


# ============================================================
# COMBINED FILTERS
# ============================================================

def test_combined_filters(page):
    """Verify multiple compatible filters."""

    select_filter(
        page.connection_filter,
        "Network",
    )

    select_filter(
        page.status_filter,
        "Online",
    )

    page.search_input.setText("Raspberry")

    page.apply_filters()

    assert displayed_names(page) == [
        "Raspberry Pi 4B"
    ]


def test_conflicting_filters(page):
    """Verify incompatible filters return no devices."""

    select_filter(
        page.connection_filter,
        "Network",
    )

    select_filter(
        page.status_filter,
        "Offline",
    )

    assert page.get_filtered_device_count() == 0
    assert page.devices_table.rowCount() == 0


# ============================================================
# DEVICE SORTING
# ============================================================

def test_sort_name_ascending(page):
    """Verify ascending alphabetical sorting."""

    page.sort_input.setCurrentText(
        "Name (A-Z)"
    )

    assert displayed_names(page) == [
        "Arduino Uno",
        "ESP32 Development Board",
        "Raspberry Pi 4B",
    ]


def test_sort_name_descending(page):
    """Verify descending alphabetical sorting."""

    page.sort_input.setCurrentText(
        "Name (Z-A)"
    )

    assert displayed_names(page) == [
        "Raspberry Pi 4B",
        "ESP32 Development Board",
        "Arduino Uno",
    ]


def test_sort_manufacturer(page):
    """Verify sorting by manufacturer."""

    page.sort_input.setCurrentText(
        "Manufacturer"
    )

    manufacturers = [
        page.devices_table.item(row, 3).text()
        for row in range(
            page.devices_table.rowCount()
        )
    ]

    assert manufacturers == sorted(
        manufacturers,
        key=str.casefold,
    )


# ============================================================
# FILTER RESETTING
# ============================================================

def test_clear_filters(page):
    """Verify all filters return to their defaults."""

    page.search_input.setText("ESP32")

    select_filter(
        page.connection_filter,
        "USB",
    )

    select_filter(
        page.status_filter,
        "Offline",
    )

    page.sort_input.setCurrentText(
        "Name (Z-A)"
    )

    page.clear_filters_button.click()

    assert page.search_input.text() == ""

    assert page.device_type_filter.currentIndex() == 0
    assert page.connection_filter.currentIndex() == 0
    assert page.status_filter.currentIndex() == 0
    assert page.method_filter.currentIndex() == 0
    assert page.sort_input.currentIndex() == 0

    assert page.get_filtered_device_count() == 3


# ============================================================
# DEVICE SELECTION
# ============================================================

def test_no_initial_selection(page):
    """Verify no device is selected initially."""

    assert page.get_selected_device_id() is None
    assert page.get_selected_device() is None


def test_select_device(page, sample_devices):
    """Verify selection using a database ID."""

    device_id = sample_devices["raspberry_pi"]

    assert page.select_device(device_id) is True

    assert page.get_selected_device_id() == device_id

    selected = page.get_selected_device()

    assert selected is not None
    assert selected.name == "Raspberry Pi 4B"


def test_select_unknown_device(page):
    """Verify invalid device selection is rejected."""

    assert page.select_device(999999) is False


def test_selection_preserved_after_refresh(
    page,
    sample_devices,
):
    """Verify refresh preserves the selected device."""

    device_id = sample_devices["esp32"]

    page.select_device(device_id)

    page.refresh_page()

    assert page.get_selected_device_id() == device_id


def test_selection_removed_by_filter(
    page,
    sample_devices,
):
    """Verify hidden devices are no longer selected."""

    page.select_device(
        sample_devices["raspberry_pi"]
    )

    select_filter(
        page.connection_filter,
        "USB",
    )

    assert page.get_selected_device_id() is None


# ============================================================
# TOOLBAR CONTROL STATES
# ============================================================

def test_controls_without_selection(page):
    """Verify selection-dependent controls are disabled."""

    assert page.add_button.isEnabled()
    assert page.discover_button.isEnabled()

    assert not page.edit_button.isEnabled()
    assert not page.remove_button.isEnabled()
    assert not page.details_button.isEnabled()
    assert not page.connectivity_button.isEnabled()


def test_controls_with_selection(
    page,
    sample_devices,
):
    """Verify selecting a device enables its controls."""

    page.select_device(
        sample_devices["raspberry_pi"]
    )

    assert page.edit_button.isEnabled()
    assert page.remove_button.isEnabled()
    assert page.details_button.isEnabled()
    assert page.connectivity_button.isEnabled()


def test_controls_during_discovery(
    page,
    sample_devices,
    discovery_service,
):
    """Verify editing is restricted during discovery."""

    page.select_device(
        sample_devices["raspberry_pi"]
    )

    discovery_service.is_running = True

    page.update_controls()

    assert not page.add_button.isEnabled()
    assert not page.edit_button.isEnabled()
    assert not page.remove_button.isEnabled()
    assert not page.connectivity_button.isEnabled()
    assert not page.discover_button.isEnabled()

    assert page.details_button.isEnabled()


# ============================================================
# DEVICE REGISTRATION
# ============================================================

def test_add_device(
    empty_page,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify registration through an accepted device dialog."""

    device = Device(
        name="Test Microcontroller",
        device_type="ESP32",
    )

    mock_device_dialog(
        monkeypatch,
        device=device,
    )

    with qtbot.waitSignal(
        empty_page.devices_changed,
        timeout=1000,
    ):

        empty_page.add_button.click()

    assert empty_page.get_device_count() == 1

    assert displayed_names(empty_page) == [
        "Test Microcontroller"
    ]

    assert (
        empty_page.get_selected_device().name
        == "Test Microcontroller"
    )

    message_boxes.critical.assert_not_called()


def test_add_device_cancelled(
    empty_page,
    monkeypatch,
):
    """Verify cancelling registration changes nothing."""

    _, dialog = mock_device_dialog(
        monkeypatch,
        accepted=False,
    )

    empty_page.add_button.click()

    assert empty_page.get_device_count() == 0

    dialog.get_device.assert_not_called()


# ============================================================
# DEVICE EDITING
# ============================================================

def test_edit_device(
    page,
    sample_devices,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify device changes are saved."""

    device_id = sample_devices["raspberry_pi"]

    page.select_device(device_id)

    updated_device = page.get_selected_device()

    updated_device.name = "Updated Raspberry Pi"

    mock_device_dialog(
        monkeypatch,
        device=updated_device,
    )

    with qtbot.waitSignal(
        page.devices_changed,
        timeout=1000,
    ):

        page.edit_button.click()

    stored = page.device_repository.get_device(
        device_id
    )

    assert stored.name == "Updated Raspberry Pi"

    assert "Updated Raspberry Pi" in displayed_names(
        page
    )

    assert page.get_selected_device_id() == device_id

    message_boxes.critical.assert_not_called()


def test_edit_device_cancelled(
    page,
    sample_devices,
    monkeypatch,
):
    """Verify cancelling an edit preserves the record."""

    device_id = sample_devices["raspberry_pi"]

    page.select_device(device_id)

    _, dialog = mock_device_dialog(
        monkeypatch,
        accepted=False,
    )

    page.edit_button.click()

    stored = page.device_repository.get_device(
        device_id
    )

    assert stored.name == "Raspberry Pi 4B"

    dialog.get_device.assert_not_called()


# ============================================================
# DEVICE REMOVAL
# ============================================================

def test_remove_device(
    page,
    sample_devices,
    qtbot,
    message_boxes,
):
    """Verify confirmed removal deletes the device."""

    device_id = sample_devices["esp32"]

    page.select_device(device_id)

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.Yes
    )

    with qtbot.waitSignal(
        page.devices_changed,
        timeout=1000,
    ):

        page.remove_button.click()

    assert page.get_device_count() == 2

    assert (
        page.device_repository.get_device(device_id)
        is None
    )

    assert (
        "ESP32 Development Board"
        not in displayed_names(page)
    )

    message_boxes.critical.assert_not_called()


def test_remove_device_cancelled(
    page,
    sample_devices,
    message_boxes,
):
    """Verify declining removal preserves the device."""

    device_id = sample_devices["esp32"]

    page.select_device(device_id)

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.No
    )

    page.remove_button.click()

    assert page.get_device_count() == 3

    assert (
        page.device_repository.get_device(device_id)
        is not None
    )


# ============================================================
# DEVICE DETAILS
# ============================================================

def test_device_details(
    page,
    sample_devices,
    monkeypatch,
    message_boxes,
):
    """Verify the details dialog displays device information."""

    page.select_device(
        sample_devices["raspberry_pi"]
    )

    captured = {}

    def inspect_dialog(dialog):

        captured["title"] = dialog.windowTitle()

        details = dialog.findChild(
            QPlainTextEdit
        )

        assert details is not None

        captured["text"] = details.toPlainText()
        captured["read_only"] = details.isReadOnly()

        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(
        QDialog,
        "exec",
        inspect_dialog,
    )

    page.details_button.click()

    assert captured["title"] == "Device Details"
    assert captured["read_only"] is True

    assert "Raspberry Pi 4B" in captured["text"]
    assert "test-pi.local" in captured["text"]
    assert "192.0.2.10" in captured["text"]

    message_boxes.warning.assert_not_called()


# ============================================================
# DEVICE STATUS LABELS
# ============================================================

@pytest.mark.parametrize(
    "status",
    list(DeviceStatus),
)
def test_status_label(qtbot, status):
    """Verify recorded status label formatting."""

    label = module.DevicesPage.create_status_label(
        status
    )

    qtbot.addWidget(label)

    assert label.text() == status.value

    assert label.objectName() == "DeviceStatus"

    assert (
        label.property("deviceStatus")
        == status.value.lower()
    )


# ============================================================
# CONNECTIVITY VALIDATION
# ============================================================

def test_connectivity_without_endpoint(
    page,
    sample_devices,
    message_boxes,
    monkeypatch,
):
    """Verify missing network information is handled."""

    page.select_device(
        sample_devices["arduino"]
    )

    factory = Mock()

    monkeypatch.setattr(
        module,
        "ConnectivityDialog",
        factory,
    )

    page.connectivity_button.click()

    message_boxes.information.assert_called_once()

    factory.assert_not_called()


def test_connectivity_status_update(
    page,
    sample_devices,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify a simulated connectivity result updates status."""

    device_id = sample_devices["raspberry_pi"]

    page.select_device(device_id)

    dialog = Mock()

    dialog.result = SimpleNamespace(
        status=DeviceStatus("Unknown")
    )

    monkeypatch.setattr(
        module,
        "ConnectivityDialog",
        Mock(return_value=dialog),
    )

    with qtbot.waitSignal(
        page.devices_changed,
        timeout=1000,
    ):

        page.connectivity_button.click()

    stored = page.device_repository.get_device(
        device_id
    )

    assert stored.discovery_status.value == "Unknown"

    dialog.exec.assert_called_once()
    dialog.deleteLater.assert_called_once()

    message_boxes.warning.assert_not_called()


# ============================================================
# DISCOVERY SERVICE CONFIGURATION
# ============================================================

def test_discovery_service_unavailable(
    qtbot,
    devices_database,
    device_repository,
    message_boxes,
):
    """Verify discovery is disabled without its service."""

    widget = module.DevicesPage(
        database=devices_database,
        device_repository=device_repository,
        discovery_service=None,
    )

    qtbot.addWidget(widget)

    assert not widget.discover_button.isEnabled()

    widget.open_discovery_dialog()

    message_boxes.warning.assert_called_once()

    assert widget.shutdown() is True


def test_replace_discovery_service(page):
    """Verify the discovery service can be replaced."""

    replacement = Mock()

    replacement.is_running = False

    page.set_discovery_service(replacement)

    assert page.discovery_service is replacement

    assert page.discover_button.isEnabled()


def test_discovery_already_running(
    page,
    discovery_service,
    message_boxes,
    monkeypatch,
):
    """Verify concurrent discovery requests are rejected."""

    discovery_service.is_running = True

    factory = Mock()

    monkeypatch.setattr(
        module,
        "DiscoveryDialog",
        factory,
    )

    page.open_discovery_dialog()

    message_boxes.information.assert_called_once()

    factory.assert_not_called()


# ============================================================
# SIMULATED DISCOVERY DIALOG
# ============================================================

def test_open_discovery_dialog(
    page,
    discovery_service,
    monkeypatch,
    message_boxes,
):
    """Verify discovery dialog integration without scanning."""

    class FakeDiscoveryDialog(QDialog):

        devices_changed = Signal()
        discovery_completed = Signal(object)
        discovery_finished = Signal()

        def __init__(
            self,
            discovery_service,
            parent=None,
        ):

            super().__init__(parent)

            self.discovery_service = discovery_service

        def exec(self):

            return QDialog.DialogCode.Accepted

    factory = Mock(
        side_effect=FakeDiscoveryDialog
    )

    monkeypatch.setattr(
        module,
        "DiscoveryDialog",
        factory,
    )

    page.discover_button.click()

    factory.assert_called_once_with(
        discovery_service=discovery_service,
        parent=page,
    )

    assert page._discovery_dialog is None

    message_boxes.critical.assert_not_called()


def test_discovery_completed_signal(page, qtbot):
    """Verify completed discovery emits its result."""

    result = SimpleNamespace(
        devices=[],
        records=[],
        errors=[],
    )

    with qtbot.waitSignal(
        page.discovery_completed,
        timeout=1000,
    ) as blocker:

        page.on_discovery_completed(result)

    assert blocker.args == [result]


# ============================================================
# DISCOVERY HISTORY
# ============================================================

def test_empty_discovery_history(
    qtbot,
    devices_database,
    message_boxes,
):
    """Verify history initializes without discovery sessions."""

    dialog = module.DiscoveryHistoryDialog(
        database=devices_database
    )

    qtbot.addWidget(dialog)

    assert dialog.sessions_table.rowCount() == 0
    assert dialog.records_table.rowCount() == 0

    assert dialog.sessions_table.columnCount() == 8
    assert dialog.records_table.columnCount() == 8

    message_boxes.warning.assert_not_called()


def test_discovery_history_sessions(
    qtbot,
    devices_database,
    message_boxes,
):
    """Verify recorded discovery sessions are displayed."""

    with devices_database.get_connection() as conn:

        session_id = conn.execute("""
            INSERT INTO discovery_sessions (
                discovery_type,
                interface_name,
                status,
                devices_found
            )
            VALUES (?, ?, ?, ?)
        """, (
            "Network",
            "Test Interface",
            "Completed",
            1,
        )).lastrowid

        conn.execute("""
            INSERT INTO discovery_records (
                session_id,
                device_name,
                device_type,
                connection_type,
                discovery_method,
                ip_address,
                classification_confidence
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            "Discovered Test Device",
            "Raspberry Pi",
            "Network",
            "mDNS",
            "192.0.2.20",
            0.95,
        ))

    dialog = module.DiscoveryHistoryDialog(
        database=devices_database
    )

    qtbot.addWidget(dialog)

    assert dialog.sessions_table.rowCount() == 1

    dialog.sessions_table.selectRow(0)

    dialog.load_selected_session()

    assert dialog.records_table.rowCount() == 1

    assert (
        dialog.sessions_table.item(0, 0).text()
        == str(session_id)
    )

    assert (
        dialog.records_table.item(0, 1).text()
        == "Discovered Test Device"
    )

    assert (
        dialog.records_table.item(0, 6).text()
        == "95.0%"
    )

    assert (
        dialog.records_table.item(0, 7).text()
        == "No"
    )

    message_boxes.warning.assert_not_called()


# ============================================================
# CHANGE NOTIFICATION
# ============================================================

def test_devices_changed_signal(page, qtbot):
    """Verify change notifications emit the expected signal."""

    with qtbot.waitSignal(
        page.devices_changed,
        timeout=1000,
    ):

        page.notify_devices_changed()


# ============================================================
# PAGE REFRESH
# ============================================================

def test_refresh_after_database_change(
    page,
    devices_database,
):
    """Verify externally added records appear after refresh."""

    with devices_database.get_connection() as conn:

        conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES (?, ?)
        """, (
            "Additional Device",
            "Unknown",
        ))

    page.refresh_button.click()

    assert page.get_device_count() == 4

    assert "Additional Device" in displayed_names(
        page
    )

    assert page.total_devices_card.value_label.text() == "4"


def test_refresh_preserves_filters(page):
    """Verify refreshing does not reset active filters."""

    select_filter(
        page.device_type_filter,
        "ESP32",
    )

    page.refresh_page()

    assert (
        page.device_type_filter.currentData()
        == "ESP32"
    )

    assert displayed_names(page) == [
        "ESP32 Development Board"
    ]


# ============================================================
# DATABASE INTEGRITY
# ============================================================

def test_database_integrity(page):
    """Verify page initialization preserves database integrity."""

    assert page.database.check_database_integrity() is True

    assert page.database.check_foreign_key_integrity() == []


# ============================================================
# SAFE APPLICATION SHUTDOWN
# ============================================================

def test_shutdown_when_idle(page):
    """Verify an idle devices page shuts down safely."""

    assert page.shutdown() is True

    assert not page.search_timer.isActive()


def test_shutdown_stops_search_timer(page):
    """Verify pending search operations are stopped."""

    page.search_input.setText("Raspberry")

    assert page.search_timer.isActive()

    assert page.shutdown() is True

    assert not page.search_timer.isActive()


def test_shutdown_during_discovery(
    page,
    discovery_service,
):
    """Verify active discovery receives cancellation."""

    discovery_service.is_running = True

    assert page.shutdown() is False

    discovery_service.cancel_discovery.assert_called_once()

    discovery_service.is_running = False

    assert page.shutdown() is True


# ============================================================
# END OF CIRCUITVAULT DEVICES PAGE TESTS
#
# NEXT SCRIPT: tests/gui/test_projects_page.py
# ============================================================