"""
CircuitVault - Devices Page
Version: 0.3.0
File: app/pages/devices_page.py

Responsibilities:
    - Display registered hardware
    - Register, edit and remove devices
    - Search, filter and sort devices
    - Launch network and USB discovery
    - Display device statistics and recorded status
    - View discovery history
    - Integrate device repository and discovery service

Integration note:
    Assumes DeviceRepository exposes add_device, update_device,
    delete_device, get_device and get_all_devices.
    Runtime integration testing remains pending.
"""

import logging

from typing import Optional

from PySide6.QtCore import Qt, Signal, Slot, QTimer

from PySide6.QtWidgets import (
    QWidget,
    QDialog,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QMessageBox,
    QPlainTextEdit,
)

from database.database import DatabaseManager

from database.device_repository import (
    DeviceRepository,
    DuplicateDeviceError,
)

from models.device import (
    Device,
    DeviceType,
    DeviceStatus,
    ConnectionType,
    DiscoveryMethod,
)

from services.discovery_service import DiscoveryService

from app.dialogs.device_dialog import DeviceDialog
from app.dialogs.discovery_dialog import DiscoveryDialog
from app.dialogs.connectivity_dialog import ConnectivityDialog


LOGGER = logging.getLogger(__name__)


# ============================================================
# DEVICE STATISTICS CARD
# ============================================================

class DeviceCard(QWidget):
    """Reusable device statistics card."""

    def __init__(
        self,
        title: str,
        description: str = "",
        status: str = "normal",
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.setObjectName("DashboardCard")
        self.setProperty("cardStatus", status)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")

        self.value_label = QLabel("0")
        self.value_label.setObjectName("CardValue")

        self.description_label = QLabel(description)
        self.description_label.setObjectName(
            "CardDescription"
        )
        self.description_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.description_label)

    def set_value(self, value) -> None:

        self.value_label.setText(str(value))


# ============================================================
# DISCOVERY HISTORY DIALOG
# ============================================================

class DiscoveryHistoryDialog(QDialog):
    """Display previously recorded discovery sessions."""

    def __init__(
        self,
        database: DatabaseManager,
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.database = database

        self._sessions = []
        self._records = []

        self.setObjectName("DiscoveryHistoryDialog")
        self.setWindowTitle("Discovery History")
        self.setMinimumSize(850, 600)
        self.resize(1050, 720)

        self.setup_ui()
        self.refresh_history()

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Discovery History")
        title.setObjectName("PageTitle")

        description = QLabel(
            "Review previous network and USB discovery "
            "sessions and their recorded observations."
        )

        description.setObjectName("PageDescription")
        description.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(description)

        self.sessions_table = QTableWidget()

        self.sessions_table.setColumnCount(8)

        self.sessions_table.setHorizontalHeaderLabels([
            "Session ID",
            "Discovery Type",
            "Interface",
            "Started At",
            "Completed At",
            "Status",
            "Observations",
            "Error",
        ])

        self.configure_table(self.sessions_table)

        self.sessions_table.itemSelectionChanged.connect(
            self.load_selected_session
        )

        sessions_group = QGroupBox("Recent Sessions")
        sessions_layout = QVBoxLayout(sessions_group)
        sessions_layout.addWidget(self.sessions_table)

        layout.addWidget(sessions_group, 1)

        self.records_table = QTableWidget()

        self.records_table.setColumnCount(8)

        self.records_table.setHorizontalHeaderLabels([
            "Record ID",
            "Device Name",
            "Device Type",
            "Connection",
            "Method",
            "Address",
            "Confidence",
            "Registered",
        ])

        self.configure_table(self.records_table)

        records_group = QGroupBox("Session Observations")
        records_layout = QVBoxLayout(records_group)
        records_layout.addWidget(self.records_table)

        layout.addWidget(records_group, 1)

        buttons = QHBoxLayout()

        refresh_button = QPushButton("Refresh")
        refresh_button.setObjectName("SecondaryButton")

        refresh_button.clicked.connect(
            self.refresh_history
        )

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        buttons.addWidget(refresh_button)
        buttons.addStretch()
        buttons.addWidget(close_button)

        layout.addLayout(buttons)

    @staticmethod
    def configure_table(table: QTableWidget) -> None:

        table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        table.setAlternatingRowColors(True)

        table.verticalHeader().setVisible(False)

        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        table.horizontalHeader().setStretchLastSection(
            True
        )

    def refresh_history(self) -> None:

        try:

            self._sessions = (
                self.database.get_recent_discovery_sessions(
                    limit=100
                )
            )

            self.sessions_table.setRowCount(0)
            self.records_table.setRowCount(0)

            for session in self._sessions:

                row = self.sessions_table.rowCount()
                self.sessions_table.insertRow(row)

                values = (
                    session["id"],
                    session["discovery_type"],
                    session.get("interface_name") or "—",
                    session["started_at"],
                    session.get("completed_at") or "—",
                    session["status"],
                    session["devices_found"],
                    session.get("error_message") or "",
                )

                for column, value in enumerate(values):

                    item = QTableWidgetItem(str(value))

                    self.sessions_table.setItem(
                        row,
                        column,
                        item,
                    )

            if self.sessions_table.rowCount():

                self.sessions_table.selectRow(0)

        except Exception as error:

            LOGGER.exception(
                "Unable to load discovery history."
            )

            QMessageBox.warning(
                self,
                "Discovery History Error",
                str(error),
            )

    def load_selected_session(self) -> None:

        row = self.sessions_table.currentRow()

        self.records_table.setRowCount(0)

        if row < 0:
            return

        item = self.sessions_table.item(row, 0)

        if item is None:
            return

        session_id = int(item.text())

        try:

            with self.database.get_connection() as connection:

                records = connection.execute(
                    """
                    SELECT *
                    FROM discovery_records
                    WHERE session_id = ?
                    ORDER BY discovered_at DESC, id DESC
                    """,
                    (session_id,),
                ).fetchall()

            self._records = [
                dict(record)
                for record in records
            ]

            for record in self._records:

                row = self.records_table.rowCount()

                self.records_table.insertRow(row)

                address = (
                    record.get("serial_port")
                    or record.get("ip_address")
                    or record.get("hostname")
                    or "—"
                )

                confidence = (
                    record.get(
                        "classification_confidence",
                        0.0,
                    ) * 100
                )

                values = (
                    record["id"],
                    record["device_name"],
                    record["device_type"],
                    record["connection_type"],
                    record["discovery_method"],
                    address,
                    f"{confidence:.1f}%",
                    (
                        "Yes"
                        if record.get(
                            "registered_device_id"
                        ) is not None
                        else "No"
                    ),
                )

                for column, value in enumerate(values):

                    self.records_table.setItem(
                        row,
                        column,
                        QTableWidgetItem(str(value)),
                    )

        except Exception as error:

            LOGGER.exception(
                "Unable to load discovery records."
            )

            QMessageBox.warning(
                self,
                "Discovery Records Error",
                str(error),
            )


# ============================================================
# DEVICES PAGE
# ============================================================

class DevicesPage(QWidget):
    """Manage registered network, USB and manual devices."""

    devices_changed = Signal()
    discovery_completed = Signal(object)

    SORT_OPTIONS = {
        "Name (A-Z)": ("name", False),
        "Name (Z-A)": ("name", True),
        "Device Type": ("device_type", False),
        "Manufacturer": ("manufacturer", False),
        "Connection Type": ("connection_type", False),
        "Recently Discovered": ("last_discovered", True),
        "Recently Added": ("created_at", True),
    }

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        database: Optional[DatabaseManager] = None,
        device_repository: Optional[DeviceRepository] = None,
        discovery_service: Optional[DiscoveryService] = None,
    ):

        super().__init__(parent)

        self.database = database or DatabaseManager()

        if database is None:

            self.database.initialize_database()

        self.device_repository = (
            device_repository
            or DeviceRepository(self.database)
        )

        # Inject the shared DiscoveryService from MainWindow.
        # Inventory management remains available without it.

        self.discovery_service = discovery_service

        self._devices: list[Device] = []
        self._filtered_devices: list[Device] = []

        self._discovery_dialog = None

        self.setObjectName("DevicesPage")

        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(250)

        self.search_timer.timeout.connect(
            self.apply_filters
        )

        self.setup_ui()
        self.connect_signals()
        self.refresh_page()

    # ========================================================
    # USER INTERFACE
    # ========================================================

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)

        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        layout.addLayout(
            self.create_header()
        )

        layout.addWidget(
            self.create_statistics_section()
        )

        layout.addWidget(
            self.create_toolbar()
        )

        layout.addWidget(
            self.create_filter_section()
        )

        layout.addWidget(
            self.create_device_table(),
            1,
        )

        layout.addLayout(
            self.create_footer()
        )

    # ========================================================
    # PAGE HEADER
    # ========================================================

    def create_header(self) -> QHBoxLayout:

        layout = QHBoxLayout()

        information = QVBoxLayout()

        title = QLabel("Devices")
        title.setObjectName("PageTitle")

        description = QLabel(
            "Manage registered hardware and discover "
            "devices on authorized local networks or "
            "through USB serial connections."
        )

        description.setObjectName("PageDescription")
        description.setWordWrap(True)

        information.addWidget(title)
        information.addWidget(description)

        layout.addLayout(information, 1)

        self.discover_button = QPushButton(
            "Discover Devices"
        )

        self.discover_button.setObjectName(
            "PrimaryButton"
        )

        layout.addWidget(self.discover_button)

        return layout

    # ========================================================
    # STATISTICS SECTION
    # ========================================================

    def create_statistics_section(self) -> QWidget:

        widget = QWidget()

        layout = QGridLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.total_devices_card = DeviceCard(
            "Total Devices",
            "Registered hardware",
        )

        self.online_devices_card = DeviceCard(
            "Online",
            "Last recorded as online",
            "success",
        )

        self.offline_devices_card = DeviceCard(
            "Offline",
            "Last recorded as offline",
            "danger",
        )

        self.unknown_devices_card = DeviceCard(
            "Unknown",
            "Presence not established",
            "warning",
        )

        self.network_devices_card = DeviceCard(
            "Network Devices",
            "Network-connected hardware",
        )

        self.usb_devices_card = DeviceCard(
            "USB Devices",
            "USB serial hardware",
        )

        self.manual_devices_card = DeviceCard(
            "Manual Devices",
            "Manually configured connections",
        )

        self.discovered_devices_card = DeviceCard(
            "Discovered Devices",
            "Previously observed hardware",
        )

        cards = [
            self.total_devices_card,
            self.online_devices_card,
            self.offline_devices_card,
            self.unknown_devices_card,
            self.network_devices_card,
            self.usb_devices_card,
            self.manual_devices_card,
            self.discovered_devices_card,
        ]

        for index, card in enumerate(cards):

            layout.addWidget(
                card,
                index // 4,
                index % 4,
            )

        for column in range(4):

            layout.setColumnStretch(column, 1)

        return widget

    # ========================================================
    # TOOLBAR
    # ========================================================

    def create_toolbar(self) -> QWidget:

        widget = QWidget()

        widget.setObjectName("DevicesToolbar")

        layout = QHBoxLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)

        self.add_button = QPushButton("Add Device")
        self.add_button.setObjectName("PrimaryButton")

        self.edit_button = QPushButton("Edit Device")
        self.edit_button.setObjectName("SecondaryButton")

        self.remove_button = QPushButton("Remove Device")
        self.remove_button.setObjectName("DangerButton")

        self.details_button = QPushButton("View Details")
        self.details_button.setObjectName("SecondaryButton")

        self.connectivity_button = QPushButton("Check Connectivity")
        self.connectivity_button.setObjectName("SecondaryButton")

        self.history_button = QPushButton(
            "Discovery History"
        )

        self.history_button.setObjectName(
            "SecondaryButton"
        )

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName(
            "SecondaryButton"
        )

        layout.addWidget(self.add_button)
        layout.addWidget(self.edit_button)
        layout.addWidget(self.remove_button)
        layout.addWidget(self.details_button)
        layout.addWidget(self.connectivity_button)
        layout.addStretch()
        layout.addWidget(self.history_button)
        layout.addWidget(self.refresh_button)

        return widget

    # ========================================================
    # FILTER SECTION
    # ========================================================

    def create_filter_section(self) -> QGroupBox:

        group = QGroupBox("Search and Filters")

        group.setObjectName("DeviceFilters")

        layout = QGridLayout(group)

        self.search_input = QLineEdit()

        self.search_input.setPlaceholderText(
            "Search devices, manufacturers, hostnames, "
            "IP addresses or serial numbers..."
        )

        self.search_input.setClearButtonEnabled(True)

        self.device_type_filter = QComboBox()

        self.device_type_filter.addItem(
            "All Device Types",
            None,
        )

        for device_type in DeviceType:

            self.device_type_filter.addItem(
                device_type.value,
                device_type.value,
            )

        self.connection_filter = QComboBox()

        self.connection_filter.addItem(
            "All Connections",
            None,
        )

        for connection_type in ConnectionType:

            self.connection_filter.addItem(
                connection_type.value,
                connection_type.value,
            )

        self.status_filter = QComboBox()

        self.status_filter.addItem(
            "All Statuses",
            None,
        )

        for status in DeviceStatus:

            self.status_filter.addItem(
                status.value,
                status.value,
            )

        self.method_filter = QComboBox()

        self.method_filter.addItem(
            "All Discovery Methods",
            None,
        )

        for method in DiscoveryMethod:

            self.method_filter.addItem(
                method.value,
                method.value,
            )

        self.sort_input = QComboBox()

        self.sort_input.addItems(
            list(self.SORT_OPTIONS)
        )

        self.clear_filters_button = QPushButton(
            "Clear Filters"
        )

        self.clear_filters_button.setObjectName(
            "SecondaryButton"
        )

        layout.addWidget(QLabel("Search"), 0, 0)

        layout.addWidget(
            self.search_input,
            0,
            1,
            1,
            5,
        )

        layout.addWidget(QLabel("Device Type"), 1, 0)
        layout.addWidget(self.device_type_filter, 1, 1)

        layout.addWidget(QLabel("Connection"), 1, 2)
        layout.addWidget(self.connection_filter, 1, 3)

        layout.addWidget(QLabel("Status"), 1, 4)
        layout.addWidget(self.status_filter, 1, 5)

        layout.addWidget(QLabel("Discovery Method"), 2, 0)
        layout.addWidget(self.method_filter, 2, 1)

        layout.addWidget(QLabel("Sort By"), 2, 2)
        layout.addWidget(self.sort_input, 2, 3)

        layout.addWidget(
            self.clear_filters_button,
            2,
            4,
            1,
            2,
        )

        for column in (1, 3, 5):

            layout.setColumnStretch(column, 1)

        return group

    # ========================================================
    # DEVICE TABLE
    # ========================================================

    def create_device_table(self) -> QTableWidget:

        self.devices_table = QTableWidget()

        self.devices_table.setObjectName(
            "DevicesTable"
        )

        self.devices_table.setColumnCount(12)

        self.devices_table.setHorizontalHeaderLabels([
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
        ])

        self.devices_table.setColumnHidden(0, True)

        self.devices_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.devices_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.devices_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.devices_table.setAlternatingRowColors(True)

        self.devices_table.verticalHeader().setVisible(
            False
        )

        self.devices_table.setShowGrid(False)

        self.devices_table.setSortingEnabled(False)

        header = self.devices_table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )

        header.setStretchLastSection(True)

        return self.devices_table

    # ========================================================
    # FOOTER
    # ========================================================

    def create_footer(self) -> QHBoxLayout:

        layout = QHBoxLayout()

        self.record_count_label = QLabel("0 devices")

        self.record_count_label.setObjectName(
            "RecordCount"
        )

        self.information_label = QLabel(
            "Status reflects recorded observations, "
            "not continuous connectivity monitoring."
        )

        self.information_label.setObjectName(
            "InformationLabel"
        )

        self.information_label.setWordWrap(True)

        layout.addWidget(self.record_count_label)
        layout.addStretch()
        layout.addWidget(self.information_label)

        return layout

    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================

    def connect_signals(self) -> None:

        self.connectivity_button.clicked.connect(self.verify_selected_connectivity)

        self.add_button.clicked.connect(
            self.add_device
        )

        self.edit_button.clicked.connect(
            self.edit_selected_device
        )

        self.remove_button.clicked.connect(
            self.remove_selected_device
        )

        self.details_button.clicked.connect(
            self.show_selected_device_details
        )

        self.discover_button.clicked.connect(
            self.open_discovery_dialog
        )

        self.history_button.clicked.connect(
            self.open_discovery_history
        )

        self.refresh_button.clicked.connect(
            self.refresh_page
        )

        self.search_input.textChanged.connect(
            self.schedule_search
        )

        filters = (
            self.device_type_filter,
            self.connection_filter,
            self.status_filter,
            self.method_filter,
            self.sort_input,
        )

        for widget in filters:

            widget.currentIndexChanged.connect(
                self.apply_filters
            )

        self.clear_filters_button.clicked.connect(
            self.clear_filters
        )

        self.devices_table.itemSelectionChanged.connect(
            self.update_controls
        )

        self.devices_table.cellDoubleClicked.connect(
            self.edit_selected_device
        )

    # ========================================================
    # DEVICE LOADING
    # ========================================================

    @Slot()
    def refresh_page(self) -> None:

        self.search_timer.stop()

        try:

            devices = (
                self.device_repository.get_all_devices()
            )

            self._devices = [
                device
                if isinstance(device, Device)
                else Device.from_dict(device)
                for device in devices
            ]

            self.refresh_filter_options()
            self.refresh_statistics()
            self.apply_filters()

        except Exception as error:

            LOGGER.exception(
                "Unable to refresh devices page."
            )

            QMessageBox.critical(
                self,
                "Devices Error",
                str(error),
            )

        finally:

            self.update_controls()

    def refresh(self) -> None:

        self.refresh_page()

    def refresh_devices(self) -> None:

        self.refresh_page()

    # ========================================================
    # STATISTICS
    # ========================================================

    def refresh_statistics(self) -> None:

        statistics = self.database.get_device_statistics()

        cards = {
            "total_devices": self.total_devices_card,
            "online_devices": self.online_devices_card,
            "offline_devices": self.offline_devices_card,
            "unknown_devices": self.unknown_devices_card,
            "network_devices": self.network_devices_card,
            "usb_devices": self.usb_devices_card,
            "manual_devices": self.manual_devices_card,
            "discovered_devices": self.discovered_devices_card,
        }

        for key, card in cards.items():

            card.set_value(
                statistics.get(key, 0)
            )

    # ========================================================
    # SEARCH AND FILTERING
    # ========================================================

    def schedule_search(self, *_args) -> None:

        self.search_timer.start()

    def refresh_filter_options(self) -> None:

        selected_type = (
            self.device_type_filter.currentData()
        )

        device_types = {
            device_type.value
            for device_type in DeviceType
        }

        device_types.update(
            device.device_type
            for device in self._devices
            if device.device_type
        )

        self.device_type_filter.blockSignals(True)

        try:

            self.device_type_filter.clear()

            self.device_type_filter.addItem(
                "All Device Types",
                None,
            )

            for device_type in sorted(
                device_types,
                key=str.casefold,
            ):

                self.device_type_filter.addItem(
                    device_type,
                    device_type,
                )

            index = self.device_type_filter.findData(
                selected_type
            )

            self.device_type_filter.setCurrentIndex(
                index if index >= 0 else 0
            )

        finally:

            self.device_type_filter.blockSignals(False)

    def apply_filters(self, *_args) -> None:

        self.search_timer.stop()

        search_text = (
            self.search_input.text().strip().casefold()
        )

        device_type = (
            self.device_type_filter.currentData()
        )

        connection_type = (
            self.connection_filter.currentData()
        )

        status = self.status_filter.currentData()

        discovery_method = (
            self.method_filter.currentData()
        )

        filtered = []

        for device in self._devices:

            if search_text:

                searchable_fields = (
                    device.name,
                    device.device_type,
                    device.manufacturer,
                    device.model,
                    device.hostname,
                    device.ip_address,
                    device.mac_address,
                    device.serial_port,
                    device.serial_number,
                    device.service_name,
                    device.service_type,
                    device.usb_identifier,
                    device.notes,
                )

                if not any(
                    search_text in str(value or "").casefold()
                    for value in searchable_fields
                ):

                    continue

            if (
                device_type is not None
                and device.device_type.casefold()
                != device_type.casefold()
            ):

                continue

            if (
                connection_type is not None
                and device.connection_type.value
                != connection_type
            ):

                continue

            if (
                status is not None
                and device.discovery_status.value
                != status
            ):

                continue

            if (
                discovery_method is not None
                and device.discovery_method.value
                != discovery_method
            ):

                continue

            filtered.append(device)

        sort_field, descending = self.SORT_OPTIONS.get(
            self.sort_input.currentText(),
            ("name", False),
        )

        def sort_key(device):

            value = getattr(
                device,
                sort_field,
                "",
            )

            if hasattr(value, "value"):

                value = value.value

            return str(value or "").casefold()

        filtered.sort(
            key=lambda device: device.id or 0
        )

        filtered.sort(
            key=sort_key,
            reverse=descending,
        )

        self._filtered_devices = filtered

        self.populate_table(filtered)

        self.update_record_count()
        self.update_controls()

    @Slot()
    def clear_filters(self) -> None:

        widgets = (
            self.search_input,
            self.device_type_filter,
            self.connection_filter,
            self.status_filter,
            self.method_filter,
            self.sort_input,
        )

        for widget in widgets:

            widget.blockSignals(True)

        try:

            self.search_input.clear()

            self.device_type_filter.setCurrentIndex(0)
            self.connection_filter.setCurrentIndex(0)
            self.status_filter.setCurrentIndex(0)
            self.method_filter.setCurrentIndex(0)
            self.sort_input.setCurrentIndex(0)

        finally:

            for widget in widgets:

                widget.blockSignals(False)

        self.apply_filters()

    # ========================================================
    # TABLE POPULATION
    # ========================================================

    def populate_table(
        self,
        devices: list[Device],
    ) -> None:

        selected_id = self.get_selected_device_id()

        self.devices_table.blockSignals(True)

        self.devices_table.setUpdatesEnabled(False)

        try:

            self.devices_table.clearContents()

            self.devices_table.setRowCount(
                len(devices)
            )

            selected_row = None

            for row, device in enumerate(devices):

                values = (
                    device.id,
                    device.name,
                    device.device_type,
                    device.manufacturer or "—",
                    device.model or "—",
                    device.connection_type.value,
                    device.display_address,
                    device.hostname or "—",
                    device.discovery_method.value,
                    device.discovery_status.value,
                    device.last_seen or "Not recorded",
                    device.last_discovered or "Not discovered",
                )

                for column, value in enumerate(values):

                    item = QTableWidgetItem(
                        str(value)
                    )

                    if column == 0:

                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            device.id,
                        )

                    if column in (5, 8, 9):

                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignCenter
                        )

                    self.devices_table.setItem(
                        row,
                        column,
                        item,
                    )

                self.devices_table.setCellWidget(
                    row,
                    9,
                    self.create_status_label(
                        device.discovery_status
                    ),
                )

                if device.id == selected_id:

                    selected_row = row

            self.devices_table.clearSelection()

            if selected_row is not None:

                self.devices_table.selectRow(
                    selected_row
                )

            else:

                self.devices_table.setCurrentCell(
                    -1,
                    -1,
                )

        finally:

            self.devices_table.setUpdatesEnabled(True)

            self.devices_table.blockSignals(False)

    @staticmethod
    def create_status_label(
        status: DeviceStatus,
    ) -> QLabel:

        label = QLabel(status.value)

        label.setObjectName("DeviceStatus")

        label.setProperty(
            "deviceStatus",
            status.value.lower(),
        )

        label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        label.setMargin(4)

        return label

    def update_record_count(self) -> None:

        self.record_count_label.setText(
            f"Showing {len(self._filtered_devices)} "
            f"of {len(self._devices)} devices"
        )

    # ========================================================
    # DEVICE SELECTION
    # ========================================================

    def get_selected_device_id(self) -> Optional[int]:

        selected_rows = (
            self.devices_table.selectionModel()
            .selectedRows()
        )

        if not selected_rows:
            return None

        row = selected_rows[0].row()

        item = self.devices_table.item(row, 0)

        if item is None:
            return None

        device_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        if device_id is None:
            return None

        return int(device_id)

    def get_selected_device(self) -> Optional[Device]:

        device_id = self.get_selected_device_id()

        if device_id is None:
            return None

        device = self.device_repository.get_device(
            device_id
        )

        if device is None:
            return None

        if isinstance(device, Device):
            return device

        return Device.from_dict(device)

    def select_device(self, device_id: int) -> bool:

        for row in range(
            self.devices_table.rowCount()
        ):

            item = self.devices_table.item(row, 0)

            if item is None:
                continue

            if item.data(
                Qt.ItemDataRole.UserRole
            ) == device_id:

                self.devices_table.selectRow(row)

                self.devices_table.scrollToItem(item)

                return True

        return False

    # ========================================================
    # CONTROL STATE
    # ========================================================

    def update_controls(self, *_args) -> None:

        selected = (
            self.get_selected_device_id()
            is not None
        )

        discovery_running = (
            self.discovery_service is not None
            and self.discovery_service.is_running
        )

        self.add_button.setEnabled(
            not discovery_running
        )

        self.edit_button.setEnabled(
            selected and not discovery_running
        )

        self.remove_button.setEnabled(
            selected and not discovery_running
        )

        self.details_button.setEnabled(selected)
        self.connectivity_button.setEnabled(selected and not discovery_running)

        self.discover_button.setEnabled(
            self.discovery_service is not None
            and not discovery_running
        )

        self.discover_button.setToolTip(
            ""
            if self.discovery_service is not None
            else "Discovery service is not configured."
        )

    # ========================================================
    # ADD DEVICE
    # ========================================================

    @Slot()
    def add_device(self) -> None:

        dialog = DeviceDialog(parent=self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:

            device = dialog.get_device()

            try:

                device_id = (
                    self.device_repository.add_device(
                        device
                    )
                )

            except DuplicateDeviceError:

                answer = QMessageBox.question(
                    self,
                    "Potential Duplicate Device",
                    "A potentially matching device "
                    "already exists.\n\n"
                    "Register this as a separate device?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )

                if answer != QMessageBox.StandardButton.Yes:
                    return

                device_id = (
                    self.device_repository.add_device(
                        device,
                        allow_duplicate=True,
                    )
                )

            self.notify_devices_changed()

            if isinstance(device_id, Device):

                device_id = device_id.id

            if device_id is not None:

                self.select_device(device_id)

        except Exception as error:

            LOGGER.exception(
                "Unable to register device."
            )

            QMessageBox.critical(
                self,
                "Device Registration Error",
                str(error),
            )

    # ========================================================
    # EDIT DEVICE
    # ========================================================

    def edit_selected_device(self, *_args) -> None:

        try:

            device = self.get_selected_device()

            if device is None:

                self.refresh_page()

                return

            dialog = DeviceDialog(
                device=device,
                parent=self,
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            updated_device = dialog.get_device()

            try:

                result = (
                    self.device_repository.update_device(
                        device.id,
                        updated_device,
                    )
                )

            except DuplicateDeviceError:

                answer = QMessageBox.question(
                    self,
                    "Potential Duplicate Device",
                    "The updated information matches "
                    "another registered device.\n\n"
                    "Save these changes anyway?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )

                if answer != QMessageBox.StandardButton.Yes:
                    return

                result = (
                    self.device_repository.update_device(
                        device.id,
                        updated_device,
                        allow_duplicate=True,
                    )
                )

            if result is False:

                raise RuntimeError(
                    "The device could not be updated."
                )

            self.notify_devices_changed()

            self.select_device(device.id)

        except Exception as error:

            LOGGER.exception(
                "Unable to update device."
            )

            QMessageBox.critical(
                self,
                "Device Update Error",
                str(error),
            )

    # ========================================================
    # REMOVE DEVICE
    # ========================================================

    @Slot()
    def remove_selected_device(self) -> None:

        try:

            device = self.get_selected_device()

            if device is None:
                return

            answer = QMessageBox.question(
                self,
                "Remove Device",
                f"Remove the registered device "
                f"'{device.name}'?\n\n"
                "Associated sensor readings will also "
                "be deleted. Discovery observations "
                "will remain, but their registration "
                "association will be removed.\n\n"
                "This action cannot be undone.",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

            deleted = (
                self.device_repository.delete_device(
                    device.id
                )
            )

            if deleted is False:

                raise RuntimeError(
                    "The device could not be removed."
                )

            self.notify_devices_changed()

        except Exception as error:

            LOGGER.exception(
                "Unable to remove device."
            )

            QMessageBox.critical(
                self,
                "Device Removal Error",
                str(error),
            )

    # ========================================================
    # DEVICE DETAILS
    # ========================================================

    @Slot()
    def show_selected_device_details(self) -> None:

        try:

            device = self.get_selected_device()

            if device is None:
                return

            dialog = QDialog(self)

            dialog.setWindowTitle("Device Details")

            dialog.setMinimumSize(600, 550)
            dialog.resize(720, 700)

            layout = QVBoxLayout(dialog)

            title = QLabel(device.name)

            title.setTextFormat(
                Qt.TextFormat.PlainText
            )

            title.setObjectName("PageTitle")

            layout.addWidget(title)

            details = QPlainTextEdit()

            details.setReadOnly(True)

            lines = [
                "GENERAL INFORMATION",
                "=" * 45,
                f"Device ID: {device.id}",
                f"Name: {device.name}",
                f"Type: {device.device_type}",
                f"Manufacturer: {device.manufacturer or 'Unknown'}",
                f"Model: {device.model or 'Unknown'}",
                f"Connection: {device.connection_type.value}",
                f"Recorded status: {device.discovery_status.value}",
                "",
                "NETWORK INFORMATION",
                "=" * 45,
                f"Hostname: {device.hostname or 'Not available'}",
                f"IP address: {device.ip_address or 'Not available'}",
                f"MAC address: {device.mac_address or 'Not available'}",
                f"Port: {device.port or 'Not available'}",
                f"Service name: {device.service_name or 'Not available'}",
                f"Service type: {device.service_type or 'Not available'}",
                "",
                "USB INFORMATION",
                "=" * 45,
                f"Serial port: {device.serial_port or 'Not available'}",
                f"Serial number: {device.serial_number or 'Not available'}",
                f"Vendor ID: {device.vendor_id_hex or 'Not available'}",
                f"Product ID: {device.product_id_hex or 'Not available'}",
                f"USB identifier: {device.usb_identifier or 'Not available'}",
                "",
                "DISCOVERY INFORMATION",
                "=" * 45,
                f"Method: {device.discovery_method.value}",
                f"First discovered: {device.first_discovered or 'Not recorded'}",
                f"Last discovered: {device.last_discovered or 'Not recorded'}",
                f"Last seen: {device.last_seen or 'Not recorded'}",
                f"Created at: {device.created_at or 'Not recorded'}",
                f"Updated at: {device.updated_at or 'Not recorded'}",
                "",
                "NOTES",
                "=" * 45,
                device.notes or "No notes available.",
                "",
                "Recorded status is not a live connectivity check.",
            ]

            details.setPlainText(
                "\n".join(lines)
            )

            layout.addWidget(details, 1)

            buttons = QHBoxLayout()

            copy_button = QPushButton("Copy Details")

            copy_button.clicked.connect(
                lambda: self.copy_details(
                    details.toPlainText()
                )
            )

            close_button = QPushButton("Close")

            close_button.clicked.connect(
                dialog.accept
            )

            buttons.addWidget(copy_button)
            buttons.addStretch()
            buttons.addWidget(close_button)

            layout.addLayout(buttons)

            dialog.exec()

        except Exception as error:

            LOGGER.exception(
                "Unable to display device details."
            )

            QMessageBox.warning(
                self,
                "Device Details Error",
                str(error),
            )

    @staticmethod
    def copy_details(text: str) -> None:

        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(text)

    # ========================================================
    # DEVICE DISCOVERY
    # ========================================================

    @Slot()
    def open_discovery_dialog(self) -> None:

        if self.discovery_service is None:

            QMessageBox.warning(
                self,
                "Discovery Unavailable",
                "The discovery service has not "
                "been configured.",
            )

            return

        if self.discovery_service.is_running:

            QMessageBox.information(
                self,
                "Discovery In Progress",
                "A discovery operation is already running.",
            )

            return

        if self._discovery_dialog is not None:
            return

        try:

            dialog = DiscoveryDialog(
                discovery_service=self.discovery_service,
                parent=self,
            )

            self._discovery_dialog = dialog

            dialog.devices_changed.connect(
                self.notify_devices_changed
            )

            dialog.discovery_completed.connect(
                self.on_discovery_completed
            )

            dialog.discovery_finished.connect(
                self.refresh_page
            )

            dialog.exec()

        except Exception as error:

            LOGGER.exception(
                "Unable to open discovery dialog."
            )

            QMessageBox.critical(
                self,
                "Discovery Error",
                str(error),
            )

        finally:

            dialog = self._discovery_dialog

            self._discovery_dialog = None

            if dialog is not None:

                dialog.deleteLater()

            self.refresh_page()

    @Slot(object)
    def on_discovery_completed(self, result) -> None:

        self.notify_devices_changed()

        self.discovery_completed.emit(result)

    # ========================================================
    # DISCOVERY HISTORY
    # ========================================================

    @Slot()
    def open_discovery_history(self) -> None:

        dialog = DiscoveryHistoryDialog(
            database=self.database,
            parent=self,
        )

        dialog.exec()

    # ========================================================
    # CHANGE NOTIFICATION
    # ========================================================

    @Slot()
    @Slot()
    def verify_selected_connectivity(self) -> None:
        device = self.get_selected_device()
        if device is None:
            return
        if not device.ip_address or device.port is None:
            QMessageBox.information(self, "Connectivity", "Edit the device and configure its IPv4 address and TCP port first.")
            return
        dialog = ConnectivityDialog(device, self)
        try:
            dialog.exec()
            if dialog.result is not None:
                self.device_repository.update_device_status(device.id, dialog.result.status)
                self.notify_devices_changed()
        except Exception as exc:
            LOGGER.exception("Connectivity verification failed")
            QMessageBox.warning(self, "Connectivity", str(exc))
        finally:
            dialog.deleteLater()

    def notify_devices_changed(self) -> None:

        self.refresh_page()

        self.devices_changed.emit()

    # ========================================================
    # SERVICE CONFIGURATION
    # ========================================================

    def set_discovery_service(
        self,
        discovery_service: DiscoveryService,
    ) -> None:

        if self._discovery_dialog is not None:

            raise RuntimeError(
                "Cannot replace the discovery service "
                "while the discovery dialog is open."
            )

        self.discovery_service = discovery_service

        self.update_controls()

    # ========================================================
    # PAGE INFORMATION
    # ========================================================

    def get_device_count(self) -> int:

        return len(self._devices)

    def get_filtered_device_count(self) -> int:

        return len(self._filtered_devices)

    def get_devices(self) -> list[Device]:

        return list(self._devices)

    def get_filtered_devices(self) -> list[Device]:

        return list(self._filtered_devices)

    # ========================================================
    # SAFE APPLICATION SHUTDOWN
    # ========================================================

    def shutdown(self) -> bool:

        self.search_timer.stop()

        if self._discovery_dialog is not None:

            controller = (
                self._discovery_dialog.controller
            )

            if controller.is_running:

                self._discovery_dialog.reject()

                return False

        if (
            self.discovery_service is not None
            and self.discovery_service.is_running
        ):

            self.discovery_service.cancel_discovery()

            return False

        return True