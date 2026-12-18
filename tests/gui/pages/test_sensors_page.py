"""
CircuitVault v0.5.0 - Sensors Page Tests
File: tests/gui/test_sensors_page.py

Tests:
    - Page initialization
    - Empty database handling
    - Device and sensor loading
    - Table configuration
    - Device filtering
    - Sensor filtering
    - Sensor configuration
    - Sensor editing
    - Sensor removal
    - Manual sensor readings
    - Reading validation
    - Reading deletion
    - Acquisition initialization
    - Acquisition cancellation
    - Acquisition control states
    - Acquisition result handling
    - Acquisition session history
    - Background refresh
    - Sensor plot integration
    - CSV export
    - Error handling
    - Change notification signals
    - Database integrity
    - Safe application shutdown

Uses a real temporary SQLite database and SensorService.
Acquisition controllers and modal dialogs are simulated.
No physical sensors or external network connections required.

Based on the supplied SensorsPage implementation.
Runtime verification pending.
"""

import csv

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from PySide6.QtCore import Qt, QObject, Signal

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QMessageBox,
    QFileDialog,
)

import app.pages.sensors_page as module

from database.database import DatabaseManager
from database.migrations import CURRENT_SCHEMA_VERSION

from models.sensor import Sensor
from models.sensor_reading import SensorReading

from models.acquisition_session import (
    AcquisitionConfig,
    AcquisitionStatus,
)

from services.sensor_service import SensorService


# ============================================================
# SIMULATED ACQUISITION CONTROLLER
# ============================================================

class FakeAcquisitionController(QObject):
    """Simulate acquisition without opening hardware connections."""

    reading_received = Signal(object)
    status_changed = Signal(str)
    result_ready = Signal(object)
    failed = Signal(str)
    running_changed = Signal(bool)
    finished = Signal()

    def __init__(self, service, parent=None):

        super().__init__(parent)

        self.service = service
        self.is_running = False

        self.start = Mock(
            side_effect=self._start
        )

        self.cancel = Mock(
            side_effect=self._cancel
        )

        self.shutdown = Mock(
            return_value=True
        )

    def _start(self, config):

        self.is_running = True

        self.running_changed.emit(True)

        self.status_changed.emit(
            "Acquisition running"
        )

    def _cancel(self):

        self.is_running = False

        self.running_changed.emit(False)

    def complete(self, result):

        self.is_running = False

        self.result_ready.emit(result)

        self.running_changed.emit(False)

        self.finished.emit()


# ============================================================
# DATABASE FIXTURE
# ============================================================

@pytest.fixture
def sensors_database(tmp_path):
    """Create an isolated sensor database."""

    database = DatabaseManager(
        tmp_path / "sensors_test.db"
    )

    database.initialize_database()

    return database


# ============================================================
# SENSOR SERVICE FIXTURE
# ============================================================

@pytest.fixture
def sensor_service(sensors_database):
    """Create the real sensor service."""

    return SensorService(
        sensors_database
    )


# ============================================================
# SAMPLE DEVICES
# ============================================================

@pytest.fixture
def sample_devices(sensors_database):
    """Register representative hardware devices."""

    with sensors_database.get_connection() as conn:

        esp32_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES (?, ?)
        """, (
            "ESP32 Test Board",
            "ESP32",
        )).lastrowid

        raspberry_pi_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES (?, ?)
        """, (
            "Raspberry Pi Test Board",
            "Raspberry Pi",
        )).lastrowid

    return {
        "esp32": esp32_id,
        "raspberry_pi": raspberry_pi_id,
    }


# ============================================================
# SAMPLE SENSOR DEFINITIONS
# ============================================================

@pytest.fixture
def sample_sensors(
    sensor_service,
    sample_devices,
):
    """Configure representative sensors."""

    sensor_service.add_sensor(
        Sensor(
            sample_devices["esp32"],
            "Temperature",
            "temperature",
            "C",
            minimum_value=-50,
            maximum_value=100,
        )
    )

    sensor_service.add_sensor(
        Sensor(
            sample_devices["esp32"],
            "Voltage",
            "voltage",
            "V",
            minimum_value=0,
            maximum_value=5,
        )
    )

    sensor_service.add_sensor(
        Sensor(
            sample_devices["raspberry_pi"],
            "Humidity",
            "humidity",
            "%",
            minimum_value=0,
            maximum_value=100,
        )
    )

    return {
        sensor.name: sensor.id
        for sensor in sensor_service.get_sensors()
    }


# ============================================================
# SAMPLE SENSOR READINGS
# ============================================================

@pytest.fixture
def sample_readings(
    sensor_service,
    sample_devices,
    sample_sensors,
):
    """Insert representative manual readings."""

    temperature_id = sensor_service.add_manual_reading(
        SensorReading(
            sample_devices["esp32"],
            "Temperature",
            "temperature",
            25.5,
            "C",
        )
    )

    voltage_id = sensor_service.add_manual_reading(
        SensorReading(
            sample_devices["esp32"],
            "Voltage",
            "voltage",
            3.3,
            "V",
        )
    )

    humidity_id = sensor_service.add_manual_reading(
        SensorReading(
            sample_devices["raspberry_pi"],
            "Humidity",
            "humidity",
            45,
            "%",
        )
    )

    return {
        "temperature": temperature_id,
        "voltage": voltage_id,
        "humidity": humidity_id,
    }


# ============================================================
# MESSAGE BOX FIXTURE
# ============================================================

@pytest.fixture(autouse=True)
def message_boxes(monkeypatch):
    """Prevent modal message boxes from blocking tests."""

    messages = SimpleNamespace(
        warning=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        information=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        critical=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        question=Mock(
            return_value=QMessageBox.StandardButton.Yes
        ),
    )

    for name in (
        "warning",
        "information",
        "critical",
        "question",
    ):

        monkeypatch.setattr(
            QMessageBox,
            name,
            getattr(messages, name),
        )

    return messages


# ============================================================
# ACQUISITION CONTROLLER PATCH
# ============================================================

@pytest.fixture(autouse=True)
def mock_acquisition_controller(monkeypatch):
    """Replace hardware acquisition with a simulated controller."""

    monkeypatch.setattr(
        module,
        "AcquisitionController",
        FakeAcquisitionController,
    )


# ============================================================
# EMPTY SENSORS PAGE FIXTURE
# ============================================================

@pytest.fixture
def empty_page(
    qtbot,
    sensor_service,
):
    """Create a page without devices or readings."""

    widget = module.SensorsPage(
        sensor_service=sensor_service
    )

    qtbot.addWidget(widget)

    widget._timer.stop()

    yield widget

    widget.controller.shutdown.return_value = True

    widget.shutdown()


# ============================================================
# POPULATED SENSORS PAGE FIXTURE
# ============================================================

@pytest.fixture
def page(
    qtbot,
    sensor_service,
    sample_devices,
    sample_sensors,
    sample_readings,
):
    """Create a populated sensors page."""

    widget = module.SensorsPage(
        sensor_service=sensor_service
    )

    qtbot.addWidget(widget)

    widget._timer.stop()

    yield widget

    widget.controller.shutdown.return_value = True

    widget.shutdown()


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def select_filter(combo_box, value):
    """Select a combo box entry by its stored ID."""

    index = combo_box.findData(value)

    assert index >= 0

    combo_box.setCurrentIndex(index)


def select_table_record(table, record_id):
    """Select a table record by its stored database ID."""

    for row in range(table.rowCount()):

        item = table.item(row, 0)

        if item is None:

            continue

        if item.data(
            Qt.ItemDataRole.UserRole
        ) == record_id:

            table.selectRow(row)

            return

    pytest.fail(
        f"Record {record_id} not found in table."
    )


def displayed_sensor_names(page):
    """Return configured sensor names."""

    return [
        page.sensor_table.item(row, 1).text()
        for row in range(
            page.sensor_table.rowCount()
        )
    ]


def displayed_reading_names(page):
    """Return sensor names from displayed readings."""

    return [
        page.readings_table.item(row, 2).text()
        for row in range(
            page.readings_table.rowCount()
        )
    ]


def mock_dialog(
    monkeypatch,
    dialog_name,
    getter_name,
    data=None,
    accepted=True,
):
    """Simulate an accepted or rejected modal dialog."""

    dialog = Mock()

    dialog.exec.return_value = (
        QDialog.DialogCode.Accepted
        if accepted
        else QDialog.DialogCode.Rejected
    )

    getattr(
        dialog,
        getter_name,
    ).return_value = data

    factory = Mock(
        return_value=dialog
    )

    monkeypatch.setattr(
        module,
        dialog_name,
        factory,
    )

    return factory, dialog


# ============================================================
# PAGE INITIALIZATION
# ============================================================

def test_page_initialization(
    page,
    sensor_service,
):
    """Verify the sensors page initializes successfully."""

    assert page.objectName() == "SensorsPage"

    assert page.service is sensor_service

    assert (
        page.database
        is sensor_service.database
    )

    assert page.export_service is not None
    assert page.controller is not None
    assert page.plot is not None


def test_initial_status(page):
    """Verify the initial status message."""

    assert page.status_label.text().startswith(
        "Ready"
    )


def test_empty_page(empty_page):
    """Verify initialization without registered hardware."""

    assert empty_page.device_filter.count() == 1
    assert empty_page.sensor_filter.count() == 1

    assert empty_page.readings_table.rowCount() == 0
    assert empty_page.sensor_table.rowCount() == 0
    assert empty_page.sessions_table.rowCount() == 0


def test_empty_filter_labels(empty_page):
    """Verify default filter labels."""

    assert (
        empty_page.device_filter.currentText()
        == "All devices"
    )

    assert (
        empty_page.sensor_filter.currentText()
        == "All sensors"
    )


# ============================================================
# TABLE CONFIGURATION
# ============================================================

@pytest.mark.parametrize(
    "table_name, expected_headers",
    [
        (
            "readings_table",
            [
                "Timestamp",
                "Device",
                "Sensor",
                "Metric",
                "Value",
                "Unit",
                "Source",
            ],
        ),
        (
            "sensor_table",
            [
                "Device",
                "Name",
                "Metric",
                "Unit",
                "Minimum",
                "Maximum",
                "Enabled",
            ],
        ),
        (
            "sessions_table",
            [
                "ID",
                "Device",
                "Adapter",
                "Endpoint",
                "Status",
                "Saved",
                "Rejected",
                "Started",
            ],
        ),
    ],
)
def test_table_headers(
    page,
    table_name,
    expected_headers,
):
    """Verify sensor page table headers."""

    table = getattr(
        page,
        table_name,
    )

    assert (
        table.columnCount()
        == len(expected_headers)
    )

    actual_headers = [
        table.horizontalHeaderItem(column).text()
        for column in range(table.columnCount())
    ]

    assert actual_headers == expected_headers


@pytest.mark.parametrize(
    "table_name",
    [
        "readings_table",
        "sensor_table",
        "sessions_table",
    ],
)
def test_table_configuration(
    page,
    table_name,
):
    """Verify read-only single-row selection."""

    table = getattr(
        page,
        table_name,
    )

    assert (
        table.editTriggers()
        == QAbstractItemView.EditTrigger.NoEditTriggers
    )

    assert (
        table.selectionBehavior()
        == QAbstractItemView.SelectionBehavior.SelectRows
    )

    assert (
        table.selectionMode()
        == QAbstractItemView.SelectionMode.SingleSelection
    )

    assert table.alternatingRowColors()


# ============================================================
# DEVICE AND SENSOR LOADING
# ============================================================

def test_device_loading(page):
    """Verify registered devices populate the filter."""

    assert len(page._devices) == 2

    assert page.device_filter.count() == 3


def test_sensor_loading(page):
    """Verify configured sensors are displayed."""

    assert len(page._sensors) == 3

    assert page.sensor_table.rowCount() == 3

    assert page.sensor_filter.count() == 4

    assert set(displayed_sensor_names(page)) == {
        "Temperature",
        "Voltage",
        "Humidity",
    }


def test_reading_loading(page):
    """Verify stored readings are displayed."""

    assert len(page._readings) == 3

    assert page.readings_table.rowCount() == 3

    assert set(displayed_reading_names(page)) == {
        "Temperature",
        "Voltage",
        "Humidity",
    }


def test_sensor_id_storage(
    page,
    sample_sensors,
):
    """Verify sensor database IDs are stored in table items."""

    actual_ids = {
        page.sensor_table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        for row in range(
            page.sensor_table.rowCount()
        )
    }

    assert actual_ids == set(
        sample_sensors.values()
    )


def test_reading_id_storage(
    page,
    sample_readings,
):
    """Verify reading IDs are stored in table items."""

    actual_ids = {
        page.readings_table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )
        for row in range(
            page.readings_table.rowCount()
        )
    }

    assert actual_ids == set(
        sample_readings.values()
    )


# ============================================================
# SENSOR TABLE CONTENTS
# ============================================================

def test_sensor_table_contents(
    page,
    sample_sensors,
):
    """Verify configured sensor information."""

    select_table_record(
        page.sensor_table,
        sample_sensors["Temperature"],
    )

    row = page.sensor_table.currentRow()

    table = page.sensor_table

    assert table.item(row, 0).text() == "ESP32 Test Board"
    assert table.item(row, 1).text() == "Temperature"
    assert table.item(row, 2).text() == "temperature"
    assert table.item(row, 3).text() == "C"

    assert float(
        table.item(row, 4).text()
    ) == -50

    assert float(
        table.item(row, 5).text()
    ) == 100

    assert table.item(row, 6).text() == "Yes"


def test_reading_table_contents(
    page,
    sample_readings,
):
    """Verify stored reading information."""

    select_table_record(
        page.readings_table,
        sample_readings["temperature"],
    )

    row = page.readings_table.currentRow()

    table = page.readings_table

    assert table.item(row, 0).text()
    assert table.item(row, 1).text() == "ESP32 Test Board"
    assert table.item(row, 2).text() == "Temperature"
    assert table.item(row, 3).text() == "temperature"
    assert table.item(row, 4).text() == "25.5"
    assert table.item(row, 5).text() == "C"
    assert table.item(row, 6).text() == "Manual"


# ============================================================
# DEVICE FILTERING
# ============================================================

def test_filter_esp32(
    page,
    sample_devices,
):
    """Verify filtering sensors and readings by ESP32."""

    select_filter(
        page.device_filter,
        sample_devices["esp32"],
    )

    assert page.sensor_table.rowCount() == 2
    assert page.readings_table.rowCount() == 2

    assert set(displayed_sensor_names(page)) == {
        "Temperature",
        "Voltage",
    }


def test_filter_raspberry_pi(
    page,
    sample_devices,
):
    """Verify filtering by Raspberry Pi."""

    select_filter(
        page.device_filter,
        sample_devices["raspberry_pi"],
    )

    assert page.sensor_table.rowCount() == 1
    assert page.readings_table.rowCount() == 1

    assert displayed_sensor_names(page) == [
        "Humidity"
    ]

    assert displayed_reading_names(page) == [
        "Humidity"
    ]


def test_clear_device_filter(
    page,
    sample_devices,
):
    """Verify clearing the device filter restores all records."""

    select_filter(
        page.device_filter,
        sample_devices["esp32"],
    )

    page.device_filter.setCurrentIndex(0)

    assert page.sensor_table.rowCount() == 3
    assert page.readings_table.rowCount() == 3


# ============================================================
# SENSOR FILTERING
# ============================================================

@pytest.mark.parametrize(
    "sensor_name",
    [
        "Temperature",
        "Voltage",
        "Humidity",
    ],
)
def test_sensor_filter(
    page,
    sample_sensors,
    sensor_name,
):
    """Verify filtering readings by sensor ID."""

    select_filter(
        page.sensor_filter,
        sample_sensors[sensor_name],
    )

    assert page.readings_table.rowCount() == 1

    assert displayed_reading_names(page) == [
        sensor_name
    ]


def test_clear_sensor_filter(
    page,
    sample_sensors,
):
    """Verify clearing the sensor filter restores readings."""

    select_filter(
        page.sensor_filter,
        sample_sensors["Temperature"],
    )

    assert page.readings_table.rowCount() == 1

    page.sensor_filter.setCurrentIndex(0)

    assert page.readings_table.rowCount() == 3


def test_combined_device_sensor_filter(
    page,
    sample_devices,
    sample_sensors,
):
    """Verify compatible device and sensor filters."""

    select_filter(
        page.device_filter,
        sample_devices["esp32"],
    )

    select_filter(
        page.sensor_filter,
        sample_sensors["Voltage"],
    )

    assert page.readings_table.rowCount() == 1

    assert displayed_reading_names(page) == [
        "Voltage"
    ]


def test_device_change_resets_invalid_sensor(
    page,
    sample_devices,
    sample_sensors,
):
    """Verify switching devices removes incompatible filters."""

    select_filter(
        page.sensor_filter,
        sample_sensors["Temperature"],
    )

    select_filter(
        page.device_filter,
        sample_devices["raspberry_pi"],
    )

    assert page.sensor_filter.currentData() is None

    assert displayed_reading_names(page) == [
        "Humidity"
    ]


# ============================================================
# SUMMARY STATISTICS
# ============================================================

def test_empty_summary(empty_page):
    """Verify empty database summary statistics."""

    text = empty_page.summary_label.text()

    assert "Configured: 0" in text
    assert "Stored readings: 0" in text
    assert "Acquisition saved: 0" in text
    assert "Rejected: 0" in text


def test_populated_summary(page):
    """Verify summary statistics reflect stored data."""

    text = page.summary_label.text()

    assert "Configured: 3" in text
    assert "Stored readings: 3" in text
    assert "Acquisition saved: 0" in text
    assert "Rejected: 0" in text


# ============================================================
# CONTROL STATES
# ============================================================

def test_controls_without_devices(empty_page):
    """Verify hardware-dependent controls are disabled."""

    buttons = (
        empty_page.add_button,
        empty_page.edit_button,
        empty_page.delete_sensor_button,
        empty_page.manual_button,
        empty_page.start_button,
        empty_page.delete_reading_button,
        empty_page.stop_button,
    )

    for button in buttons:

        assert not button.isEnabled()


def test_controls_when_idle(page):
    """Verify controls are available when acquisition is idle."""

    buttons = (
        page.add_button,
        page.edit_button,
        page.delete_sensor_button,
        page.manual_button,
        page.start_button,
        page.delete_reading_button,
    )

    for button in buttons:

        assert button.isEnabled()

    assert not page.stop_button.isEnabled()


def test_controls_during_acquisition(page):
    """Verify editing is disabled during acquisition."""

    page.controller.is_running = True

    page.controller.running_changed.emit(True)

    buttons = (
        page.add_button,
        page.edit_button,
        page.delete_sensor_button,
        page.manual_button,
        page.start_button,
        page.delete_reading_button,
    )

    for button in buttons:

        assert not button.isEnabled()

    assert page.stop_button.isEnabled()


# ============================================================
# SENSOR CONFIGURATION
# ============================================================

def test_add_sensor(
    page,
    sample_devices,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify a new sensor can be configured."""

    sensor = Sensor(
        sample_devices["esp32"],
        "Current",
        "current",
        "A",
        minimum_value=0,
        maximum_value=10,
    )

    mock_dialog(
        monkeypatch,
        "SensorDialog",
        "get_sensor",
        data=sensor,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.add_button.click()

    assert page.database.get_sensor_count() == 4

    assert "Current" in displayed_sensor_names(page)

    message_boxes.warning.assert_not_called()


def test_add_sensor_cancelled(
    page,
    monkeypatch,
):
    """Verify cancelling sensor configuration changes nothing."""

    _, dialog = mock_dialog(
        monkeypatch,
        "SensorDialog",
        "get_sensor",
        accepted=False,
    )

    page.add_button.click()

    assert page.database.get_sensor_count() == 3

    dialog.get_sensor.assert_not_called()


def test_add_sensor_error(
    page,
    sample_devices,
    monkeypatch,
    message_boxes,
):
    """Verify sensor configuration errors are displayed."""

    sensor = Sensor(
        sample_devices["esp32"],
        "Current",
        "current",
        "A",
    )

    mock_dialog(
        monkeypatch,
        "SensorDialog",
        "get_sensor",
        data=sensor,
    )

    monkeypatch.setattr(
        page.service,
        "add_sensor",
        Mock(
            side_effect=ValueError(
                "Invalid sensor configuration."
            )
        ),
    )

    page.add_button.click()

    message_boxes.warning.assert_called_once()

    assert (
        "Invalid sensor configuration"
        in message_boxes.warning.call_args.args[2]
    )


# ============================================================
# SENSOR EDITING
# ============================================================

def test_edit_sensor(
    page,
    sample_sensors,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify sensor limits can be updated."""

    sensor_id = sample_sensors["Temperature"]

    select_table_record(
        page.sensor_table,
        sensor_id,
    )

    sensor = page.service.repository.get_sensor(
        sensor_id
    )

    sensor.maximum_value = 120

    mock_dialog(
        monkeypatch,
        "SensorDialog",
        "get_sensor",
        data=sensor,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.edit_button.click()

    stored = page.service.repository.get_sensor(
        sensor_id
    )

    assert stored.maximum_value == 120

    message_boxes.warning.assert_not_called()


def test_edit_sensor_cancelled(
    page,
    sample_sensors,
    monkeypatch,
):
    """Verify cancelling editing preserves sensor data."""

    sensor_id = sample_sensors["Temperature"]

    select_table_record(
        page.sensor_table,
        sensor_id,
    )

    _, dialog = mock_dialog(
        monkeypatch,
        "SensorDialog",
        "get_sensor",
        accepted=False,
    )

    page.edit_button.click()

    stored = page.service.repository.get_sensor(
        sensor_id
    )

    assert stored.maximum_value == 100

    dialog.get_sensor.assert_not_called()


def test_edit_without_selection(
    page,
    message_boxes,
):
    """Verify editing requires a selected sensor."""

    page.sensor_table.clearSelection()

    page.sensor_table.setCurrentCell(
        -1,
        -1,
    )

    page.edit_sensor()

    message_boxes.warning.assert_called_once()

    assert (
        message_boxes.warning.call_args.args[2]
        == "Select a configured sensor."
    )


# ============================================================
# SENSOR REMOVAL
# ============================================================

def test_remove_sensor(
    page,
    sample_sensors,
    sample_readings,
    qtbot,
    message_boxes,
):
    """Verify removal preserves historical readings."""

    sensor_id = sample_sensors["Temperature"]

    select_table_record(
        page.sensor_table,
        sensor_id,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.delete_sensor_button.click()

    assert page.database.get_sensor_count() == 2

    assert (
        page.service.repository.get_sensor(sensor_id)
        is None
    )

    assert page.database.get_sensor_reading_count() == 3

    reading = page.service.repository.get_reading(
        sample_readings["temperature"]
    )

    assert reading is not None
    assert reading.sensor_id is None

    message_boxes.warning.assert_not_called()


def test_remove_sensor_cancelled(
    page,
    sample_sensors,
    message_boxes,
):
    """Verify declining removal preserves the sensor."""

    select_table_record(
        page.sensor_table,
        sample_sensors["Temperature"],
    )

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.No
    )

    page.delete_sensor_button.click()

    assert page.database.get_sensor_count() == 3


def test_remove_sensor_without_selection(
    page,
    message_boxes,
):
    """Verify sensor removal requires selection."""

    page.sensor_table.clearSelection()

    page.sensor_table.setCurrentCell(
        -1,
        -1,
    )

    page.remove_sensor()

    message_boxes.warning.assert_called_once()

    message_boxes.question.assert_not_called()


# ============================================================
# MANUAL SENSOR READINGS
# ============================================================

def test_add_manual_reading(
    page,
    sample_devices,
    qtbot,
    monkeypatch,
    message_boxes,
):
    """Verify manual readings are stored and displayed."""

    reading = SensorReading(
        sample_devices["esp32"],
        "Temperature",
        "temperature",
        30,
        "C",
    )

    mock_dialog(
        monkeypatch,
        "ManualReadingDialog",
        "get_reading",
        data=reading,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.manual_button.click()

    assert page.database.get_sensor_reading_count() == 4

    assert page.readings_table.rowCount() == 4

    assert any(
        stored.value == 30
        and stored.sensor_name == "Temperature"
        for stored in page._readings
    )

    message_boxes.warning.assert_not_called()


def test_manual_reading_cancelled(
    page,
    monkeypatch,
):
    """Verify cancelling manual entry changes nothing."""

    _, dialog = mock_dialog(
        monkeypatch,
        "ManualReadingDialog",
        "get_reading",
        accepted=False,
    )

    page.manual_button.click()

    assert page.database.get_sensor_reading_count() == 3

    dialog.get_reading.assert_not_called()


@pytest.mark.parametrize(
    "value, unit",
    [
        (150, "C"),
        (-100, "C"),
        (25, "F"),
    ],
)
def test_invalid_manual_reading(
    page,
    sample_devices,
    monkeypatch,
    message_boxes,
    value,
    unit,
):
    """Verify invalid readings produce a warning."""

    reading = SensorReading(
        sample_devices["esp32"],
        "Temperature",
        "temperature",
        value,
        unit,
    )

    mock_dialog(
        monkeypatch,
        "ManualReadingDialog",
        "get_reading",
        data=reading,
    )

    page.manual_button.click()

    message_boxes.warning.assert_called_once()

    assert page.database.get_sensor_reading_count() == 3


# ============================================================
# READING DELETION
# ============================================================

def test_remove_reading(
    page,
    sample_readings,
    qtbot,
    message_boxes,
):
    """Verify confirmed deletion removes a stored reading."""

    reading_id = sample_readings["temperature"]

    select_table_record(
        page.readings_table,
        reading_id,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.delete_reading_button.click()

    assert page.database.get_sensor_reading_count() == 2

    assert (
        page.service.repository.get_reading(reading_id)
        is None
    )

    assert page.readings_table.rowCount() == 2

    message_boxes.warning.assert_not_called()


def test_remove_reading_cancelled(
    page,
    sample_readings,
    message_boxes,
):
    """Verify declining deletion preserves readings."""

    select_table_record(
        page.readings_table,
        sample_readings["temperature"],
    )

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.No
    )

    page.delete_reading_button.click()

    assert page.database.get_sensor_reading_count() == 3


def test_remove_reading_without_selection(
    page,
    message_boxes,
):
    """Verify reading deletion requires selection."""

    page.readings_table.clearSelection()

    page.readings_table.setCurrentCell(
        -1,
        -1,
    )

    page.remove_reading()

    message_boxes.warning.assert_called_once()

    assert (
        message_boxes.warning.call_args.args[2]
        == "Select a reading."
    )

    message_boxes.question.assert_not_called()


# ============================================================
# ACQUISITION INITIALIZATION
# ============================================================

def test_start_acquisition(
    page,
    sample_devices,
    monkeypatch,
    message_boxes,
):
    """Verify acquisition starts with a valid configuration."""

    config = AcquisitionConfig(
        sample_devices["esp32"],
        "TCP",
        "127.0.0.1",
        port=8765,
        sampling_interval=1.0,
    )

    mock_dialog(
        monkeypatch,
        "AcquisitionDialog",
        "get_config",
        data=config,
    )

    page.start_button.click()

    page.controller.start.assert_called_once_with(
        config
    )

    assert page.controller.is_running

    assert (
        page.device_filter.currentData()
        == sample_devices["esp32"]
    )

    assert page.sensor_filter.currentData() is None

    assert page.stop_button.isEnabled()
    assert not page.start_button.isEnabled()

    message_boxes.warning.assert_not_called()


def test_start_acquisition_cancelled(
    page,
    monkeypatch,
):
    """Verify cancelling configuration prevents acquisition."""

    _, dialog = mock_dialog(
        monkeypatch,
        "AcquisitionDialog",
        "get_config",
        accepted=False,
    )

    page.start_button.click()

    page.controller.start.assert_not_called()

    dialog.get_config.assert_not_called()

    assert not page.controller.is_running


def test_acquisition_without_configured_sensors(
    page,
    sensors_database,
    monkeypatch,
    message_boxes,
):
    """Verify acquisition requires an enabled sensor."""

    with sensors_database.get_connection() as conn:

        device_id = conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES (?, ?)
        """, (
            "Unconfigured Device",
            "ESP32",
        )).lastrowid

    page.refresh_page()

    config = AcquisitionConfig(
        device_id,
        "TCP",
        "127.0.0.1",
        port=8765,
    )

    mock_dialog(
        monkeypatch,
        "AcquisitionDialog",
        "get_config",
        data=config,
    )

    page.start_button.click()

    page.controller.start.assert_not_called()

    message_boxes.warning.assert_called_once()

    assert (
        "Configure at least one enabled sensor"
        in message_boxes.warning.call_args.args[2]
    )


def test_acquisition_start_error(
    page,
    sample_devices,
    monkeypatch,
    message_boxes,
):
    """Verify acquisition startup errors are displayed."""

    config = AcquisitionConfig(
        sample_devices["esp32"],
        "TCP",
        "127.0.0.1",
        port=8765,
    )

    mock_dialog(
        monkeypatch,
        "AcquisitionDialog",
        "get_config",
        data=config,
    )

    page.controller.start.side_effect = (
        RuntimeError(
            "Simulated acquisition failure."
        )
    )

    page.start_button.click()

    message_boxes.warning.assert_called_once()

    assert (
        "Simulated acquisition failure"
        in message_boxes.warning.call_args.args[2]
    )


# ============================================================
# ACQUISITION CANCELLATION
# ============================================================

def test_stop_acquisition(page):
    """Verify stopping acquisition requests cancellation."""

    page.controller.is_running = True

    page.update_controls()

    page.stop_button.click()

    page.controller.cancel.assert_called_once()

    assert (
        page.status_label.text()
        == "Stopping acquisition..."
    )


# ============================================================
# ACQUISITION STATUS SIGNALS
# ============================================================

def test_status_changed_signal(page):
    """Verify controller status messages update the page."""

    page.controller.status_changed.emit(
        "Waiting for sensor data"
    )

    assert (
        page.status_label.text()
        == "Waiting for sensor data"
    )


def test_reading_received_signal(page):
    """Verify incoming readings schedule a refresh."""

    page._dirty = False

    page.controller.reading_received.emit(
        object()
    )

    assert page._dirty is True


def test_acquisition_failure_signal(page):
    """Verify acquisition failures update the status."""

    page.controller.failed.emit(
        "Connection unavailable"
    )

    assert (
        page.status_label.text()
        == "Acquisition error: Connection unavailable"
    )

    assert page._dirty is True


# ============================================================
# ACQUISITION RESULTS
# ============================================================

def test_acquisition_result(page):
    """Verify completed acquisition statistics are displayed."""

    result = SimpleNamespace(
        status=AcquisitionStatus.COMPLETED,
        readings_saved=10,
        readings_rejected=2,
        error_message=None,
    )

    page.controller.result_ready.emit(
        result
    )

    text = page.status_label.text()

    assert "Completed" in text
    assert "10 saved" in text
    assert "2 rejected" in text

    assert page._dirty is True


def test_failed_acquisition_result(page):
    """Verify failed acquisition results display errors."""

    result = SimpleNamespace(
        status=AcquisitionStatus.FAILED,
        readings_saved=0,
        readings_rejected=0,
        error_message="Simulated connection error",
    )

    page.controller.result_ready.emit(
        result
    )

    text = page.status_label.text()

    assert "Failed" in text

    assert "Simulated connection error" in text


def test_acquisition_finished(
    page,
    qtbot,
):
    """Verify completion refreshes the page and controls."""

    page.controller.is_running = True

    page.update_controls()

    result = SimpleNamespace(
        status=AcquisitionStatus.COMPLETED,
        readings_saved=3,
        readings_rejected=0,
        error_message=None,
    )

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.controller.complete(result)

    assert not page.controller.is_running

    assert page.start_button.isEnabled()

    assert not page.stop_button.isEnabled()

    assert page._dirty is False


# ============================================================
# ACQUISITION SESSION HISTORY
# ============================================================

def test_empty_session_history(page):
    """Verify session history is initially empty."""

    assert page.sessions_table.rowCount() == 0


def test_session_history(
    page,
    sample_devices,
):
    """Verify stored acquisition sessions are displayed."""

    config = AcquisitionConfig(
        sample_devices["esp32"],
        "TCP",
        "127.0.0.1",
        port=8765,
    )

    session = (
        page.service.acquisition_repository.create_session(
            config
        )
    )

    page.service.acquisition_repository.finish_session(
        session.id,
        "Completed",
    )

    page.refresh_sessions()

    assert page.sessions_table.rowCount() == 1

    table = page.sessions_table

    assert table.item(0, 0).text() == str(session.id)

    assert (
        table.item(0, 1).text()
        == "ESP32 Test Board"
    )

    assert table.item(0, 2).text() == "TCP"

    assert table.item(0, 4).text() == "Completed"

    assert table.item(0, 5).text() == "0"

    assert table.item(0, 6).text() == "0"


# ============================================================
# BACKGROUND REFRESH
# ============================================================

def test_flush_updates_when_dirty(
    page,
    qtbot,
    monkeypatch,
):
    """Verify dirty data triggers a complete refresh."""

    refresh_readings = Mock()

    refresh_sessions = Mock()

    refresh_summary = Mock()

    monkeypatch.setattr(
        page,
        "refresh_readings",
        refresh_readings,
    )

    monkeypatch.setattr(
        page,
        "refresh_sessions",
        refresh_sessions,
    )

    monkeypatch.setattr(
        page,
        "refresh_summary",
        refresh_summary,
    )

    page._dirty = True

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page.flush_updates()

    refresh_readings.assert_called_once()

    refresh_sessions.assert_called_once()

    refresh_summary.assert_called_once()

    assert page._dirty is False


def test_flush_updates_when_idle(
    page,
    monkeypatch,
):
    """Verify unnecessary refresh operations are avoided."""

    refresh = Mock()

    monkeypatch.setattr(
        page,
        "refresh_readings",
        refresh,
    )

    page._dirty = False

    page.controller.is_running = False

    page.flush_updates()

    refresh.assert_not_called()


def test_flush_updates_during_acquisition(
    page,
    monkeypatch,
):
    """Verify active acquisition refreshes displayed data."""

    refresh = Mock()

    monkeypatch.setattr(
        page,
        "refresh_readings",
        refresh,
    )

    page._dirty = False

    page.controller.is_running = True

    page.flush_updates()

    refresh.assert_called_once()


def test_flush_updates_error(
    page,
    monkeypatch,
):
    """Verify background refresh errors are handled."""

    monkeypatch.setattr(
        page,
        "refresh_readings",
        Mock(
            side_effect=RuntimeError(
                "Simulated refresh failure"
            )
        ),
    )

    page._dirty = True

    page.flush_updates()

    assert (
        page.status_label.text()
        == "Refresh failed: Simulated refresh failure"
    )


# ============================================================
# SENSOR PLOT INTEGRATION
# ============================================================

def test_plot_initialization(page):
    """Verify the real sensor plot is initialized."""

    assert isinstance(
        page.plot,
        module.SensorPlot,
    )


def test_plot_receives_readings(
    page,
    monkeypatch,
):
    """Verify refreshing forwards readings to the plot."""

    set_readings = Mock()

    monkeypatch.setattr(
        page.plot,
        "set_readings",
        set_readings,
    )

    page.refresh_readings()

    set_readings.assert_called_once_with(
        page._readings
    )

    assert len(page._readings) == 3


def test_plot_receives_filtered_readings(
    page,
    sample_sensors,
    monkeypatch,
):
    """Verify the plot receives only filtered readings."""

    set_readings = Mock()

    monkeypatch.setattr(
        page.plot,
        "set_readings",
        set_readings,
    )

    select_filter(
        page.sensor_filter,
        sample_sensors["Temperature"],
    )

    set_readings.assert_called_once_with(
        page._readings
    )

    assert len(page._readings) == 1

    assert (
        page._readings[0].sensor_name
        == "Temperature"
    )


# ============================================================
# CSV EXPORT
# ============================================================

def test_export_csv(
    page,
    tmp_path,
    monkeypatch,
    message_boxes,
):
    """Verify stored readings are exported to CSV."""

    path = tmp_path / "sensor_readings.csv"

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        Mock(
            return_value=(
                str(path),
                "CSV files (*.csv)",
            )
        ),
    )

    page.export_button.click()

    assert path.exists()

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:

        rows = list(
            csv.DictReader(handle)
        )

    assert len(rows) == 3

    assert {
        row["sensor_name"]
        for row in rows
    } == {
        "Temperature",
        "Voltage",
        "Humidity",
    }

    message_boxes.information.assert_called_once()

    message_boxes.warning.assert_not_called()


def test_export_filtered_csv(
    page,
    sample_sensors,
    tmp_path,
    monkeypatch,
):
    """Verify CSV export respects the active sensor filter."""

    select_filter(
        page.sensor_filter,
        sample_sensors["Temperature"],
    )

    path = tmp_path / "filtered_readings.csv"

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        Mock(
            return_value=(
                str(path),
                "CSV files (*.csv)",
            )
        ),
    )

    page.export_button.click()

    assert path.exists()

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:

        rows = list(
            csv.DictReader(handle)
        )

    assert len(rows) == 1

    assert rows[0]["sensor_name"] == "Temperature"


def test_export_cancelled(
    page,
    monkeypatch,
):
    """Verify cancelling export does not write a file."""

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        Mock(
            return_value=("", "")
        ),
    )

    exporter = Mock()

    monkeypatch.setattr(
        page.export_service,
        "export_readings",
        exporter,
    )

    page.export_button.click()

    exporter.assert_not_called()


def test_export_error(
    page,
    tmp_path,
    monkeypatch,
    message_boxes,
):
    """Verify export errors are displayed."""

    path = tmp_path / "readings.csv"

    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        Mock(
            return_value=(
                str(path),
                "CSV files (*.csv)",
            )
        ),
    )

    monkeypatch.setattr(
        page.export_service,
        "export_readings",
        Mock(
            side_effect=PermissionError(
                "Unable to write CSV file."
            )
        ),
    )

    page.export_button.click()

    message_boxes.warning.assert_called_once()

    assert (
        "Unable to write CSV file"
        in message_boxes.warning.call_args.args[2]
    )


# ============================================================
# PAGE REFRESH
# ============================================================

def test_refresh_after_new_reading(
    page,
    sample_devices,
):
    """Verify newly stored readings appear after refresh."""

    page.service.add_manual_reading(
        SensorReading(
            sample_devices["esp32"],
            "Temperature",
            "temperature",
            28,
            "C",
        )
    )

    page.refresh_page()

    assert page.readings_table.rowCount() == 4

    assert "Stored readings: 4" in (
        page.summary_label.text()
    )


def test_refresh_preserves_device_filter(
    page,
    sample_devices,
):
    """Verify refreshing preserves the selected device."""

    device_id = sample_devices["esp32"]

    select_filter(
        page.device_filter,
        device_id,
    )

    page.refresh_page()

    assert (
        page.device_filter.currentData()
        == device_id
    )

    assert page.readings_table.rowCount() == 2


def test_refresh_preserves_sensor_filter(
    page,
    sample_sensors,
):
    """Verify refreshing preserves the selected sensor."""

    sensor_id = sample_sensors["Temperature"]

    select_filter(
        page.sensor_filter,
        sensor_id,
    )

    page.refresh_page()

    assert (
        page.sensor_filter.currentData()
        == sensor_id
    )

    assert page.readings_table.rowCount() == 1


def test_refresh_preserves_sensor_selection(
    page,
    sample_sensors,
):
    """Verify refreshing restores the selected sensor record."""

    sensor_id = sample_sensors["Temperature"]

    select_table_record(
        page.sensor_table,
        sensor_id,
    )

    page.refresh_page()

    assert (
        page._selected(page.sensor_table)
        == sensor_id
    )


# ============================================================
# CHANGE NOTIFICATION SIGNAL
# ============================================================

def test_sensor_readings_changed_signal(
    page,
    qtbot,
):
    """Verify change notifications emit the expected signal."""

    with qtbot.waitSignal(
        page.sensor_readings_changed,
        timeout=1000,
    ):

        page._changed()


# ============================================================
# DATABASE SCHEMA AND INTEGRITY
# ============================================================

def test_database_schema(page):
    """Verify the sensors page uses schema version 5."""

    assert CURRENT_SCHEMA_VERSION == 5

    assert (
        page.database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


def test_database_integrity(page):
    """Verify database integrity after initialization."""

    assert page.database.check_database_integrity() is True

    assert (
        page.database.check_foreign_key_integrity()
        == []
    )


# ============================================================
# REFRESH TIMER
# ============================================================

def test_refresh_timer_interval(page):
    """Verify the background refresh interval."""

    assert page._timer.interval() == 1000


# ============================================================
# SAFE APPLICATION SHUTDOWN
# ============================================================

def test_shutdown_when_idle(page):
    """Verify an idle sensors page shuts down successfully."""

    page.controller.shutdown.return_value = True

    page._timer.start()

    assert page.shutdown() is True

    page.controller.shutdown.assert_called_once()

    assert not page._timer.isActive()


def test_shutdown_during_acquisition(page):
    """Verify shutdown waits for acquisition cleanup."""

    page.controller.shutdown.return_value = False

    page._timer.start()

    assert page.shutdown() is False

    assert (
        page.status_label.text()
        == (
            "Stopping acquisition; close "
            "CircuitVault again when finished."
        )
    )

    assert page._timer.isActive()


def test_shutdown_after_acquisition_finishes(page):
    """Verify shutdown succeeds after acquisition finishes."""

    page.controller.shutdown.return_value = False

    assert page.shutdown() is False

    page.controller.shutdown.return_value = True

    assert page.shutdown() is True

    assert not page._timer.isActive()


