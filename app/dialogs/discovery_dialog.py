"""
CircuitVault - Discovery Dialog
Version: 0.3.1
File: app/dialogs/discovery_dialog.py

Responsibilities:
    - Select discovery modes and network interfaces
    - Execute asynchronous device discovery
    - Display discovery progress and observations
    - Support cooperative cancellation
    - Register discovered devices
    - Associate observations with existing devices
    - Display discovery session statistics

Integration note:
    Layout-only update based on the supplied v0.3.0 dialog.
    DiscoveryService and DiscoveryController behavior is unchanged.
    Window geometry, splitters and column widths are saved locally.
    Syntax and unchanged business logic checked; PySide6 runtime
    and Windows display testing remain pending.
"""

import logging

from typing import Optional

from PySide6.QtCore import QByteArray, QSettings, Qt, Signal, Slot

from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QLabel,
    QPushButton,
    QComboBox,
    QCheckBox,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QGroupBox,
    QFormLayout,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
    QInputDialog,
    QPlainTextEdit,
    QSplitter,
    QScrollArea,
    QFrame,
    QSizePolicy,
    QGridLayout,
)

from models.discovery_record import DiscoveryType
from models.discovered_device import DiscoveredDevice

from database.device_repository import DuplicateDeviceError

from services.discovery_service import (
    DiscoveryService,
    DiscoveryResult,
)

from network.discovery_worker import DiscoveryController


LOGGER = logging.getLogger(__name__)


class DiscoveryDialog(QDialog):
    """Interactive network and USB discovery interface."""

    devices_changed = Signal()
    discovery_completed = Signal(object)
    discovery_finished = Signal()

    def __init__(
        self,
        discovery_service: DiscoveryService,
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.discovery_service = discovery_service

        self.controller = DiscoveryController(
            discovery_service=self.discovery_service,
            parent=self,
        )

        self._result: Optional[DiscoveryResult] = None
        self._observations = []
        self._records = []
        self._close_requested = False
        self._registered_count = 0

        self.setObjectName("DiscoveryDialog")
        self.setWindowTitle("Device Discovery")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(520, 380)
        self.setModal(True)
        self._layout_settings = QSettings("CircuitVault", "CircuitVault")
        self._layout_prefix = "ui/discovery_dialog_v031/"

        self.setup_ui()
        self.connect_signals()
        self.refresh_interfaces()
        self.update_discovery_mode()
        self.update_controls()
        self.reset_layout()
        self.restore_layout()

    # ========================================================
    # USER INTERFACE
    # ========================================================

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        heading = QHBoxLayout()
        title = QLabel("Device Discovery")
        title.setObjectName("PageTitle")
        heading.addWidget(title, 1)

        reset_button = QPushButton("Reset layout")
        reset_button.setObjectName("SecondaryButton")
        reset_button.setToolTip("Restore default window size and column widths.")
        reset_button.clicked.connect(self.reset_layout)
        heading.addWidget(reset_button)
        layout.addLayout(heading)

        # A scrollable setup pane avoids imposing the minimum size of
        # every configuration widget on the entire dialog.
        self.setup_scroll = QScrollArea()
        self.setup_scroll.setWidgetResizable(True)
        self.setup_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.setup_scroll.setMinimumHeight(90)
        self.setup_scroll.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        setup_content = QWidget()
        setup_layout = QVBoxLayout(setup_content)
        setup_layout.setContentsMargins(0, 0, 4, 0)
        setup_layout.setSpacing(6)
        description = QLabel(
            "Discover advertised local network services or USB serial devices."
        )
        description.setObjectName("PageDescription")
        description.setWordWrap(True)
        setup_layout.addWidget(description)
        setup_layout.addWidget(self.create_configuration_section())
        setup_layout.addWidget(self.create_progress_section())
        setup_layout.addWidget(self.create_statistics_section())
        setup_layout.addStretch()
        self.setup_scroll.setWidget(setup_content)
        self.setup_scroll.setToolTip("Scroll to see additional discovery controls.")

        self.results_splitter = QSplitter(Qt.Orientation.Vertical)
        self.results_splitter.setObjectName("DiscoveryResultsSplitter")
        self.results_splitter.setHandleWidth(8)
        results = self.create_results_section()
        activity = self.create_log_section()
        self.results_splitter.addWidget(results)
        self.results_splitter.addWidget(activity)
        self.results_splitter.setCollapsible(0, False)
        self.results_splitter.setCollapsible(1, True)
        self.results_splitter.setStretchFactor(0, 4)
        self.results_splitter.setStretchFactor(1, 1)
        self.results_splitter.handle(1).setToolTip(
            "Drag to adjust the results table and activity log."
        )

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setObjectName("DiscoveryMainSplitter")
        self.main_splitter.setHandleWidth(8)
        self.main_splitter.addWidget(self.setup_scroll)
        self.main_splitter.addWidget(self.results_splitter)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 2)
        self.main_splitter.handle(1).setToolTip(
            "Drag to adjust the setup area and discovery results."
        )
        layout.addWidget(self.main_splitter, 1)
        layout.addLayout(self.create_action_buttons())

    @Slot()
    def reset_layout(self) -> None:
        """Restore comfortable defaults without resetting discovery results."""
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(1100, max(520, available.width() - 48))
            height = min(820, max(380, available.height() - 72))
        else:
            width, height = 1000, 700

        if self.isMaximized():
            self.showNormal()
        self.resize(width, height)
        if screen is not None:
            self.move(available.center() - self.rect().center())

        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        for column, column_width in enumerate(
            (60, 200, 145, 140, 110, 180, 95, 100, 125, 180)
        ):
            header.resizeSection(column, column_width)
        self.results_table.setColumnHidden(0, True)

        self.layout().activate()
        # The setup pane can be scrolled when these controls do not fit.
        setup_height = min(340, max(130, int(height * 0.43)))
        self.main_splitter.setSizes([setup_height, max(150, height - setup_height)])
        self.results_splitter.setSizes([300, 100])

    def restore_layout(self) -> None:
        """Restore only visual preferences, never discovery authorization."""
        settings = self._layout_settings
        prefix = self._layout_prefix
        for name, restore in (
            ("geometry", self.restoreGeometry),
            ("setup_splitter", self.main_splitter.restoreState),
            ("results_splitter", self.results_splitter.restoreState),
            ("table_header", self.results_table.horizontalHeader().restoreState),
        ):
            value = settings.value(prefix + name)
            if isinstance(value, QByteArray) and not value.isEmpty():
                restore(value)
        self.results_table.setColumnHidden(0, True)
        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)

    def save_layout(self) -> None:
        """Persist visual preferences for the next time this dialog opens."""
        settings = self._layout_settings
        prefix = self._layout_prefix
        settings.setValue(prefix + "geometry", self.saveGeometry())
        settings.setValue(prefix + "setup_splitter", self.main_splitter.saveState())
        settings.setValue(prefix + "results_splitter", self.results_splitter.saveState())
        settings.setValue(prefix + "table_header", self.results_table.horizontalHeader().saveState())

    def hideEvent(self, event) -> None:
        self.save_layout()
        super().hideEvent(event)

    # ========================================================
    # CONFIGURATION SECTION
    # ========================================================

    def create_configuration_section(self) -> QGroupBox:

        group = QGroupBox("Discovery Configuration")
        group.setObjectName("DiscoveryConfiguration")

        layout = QVBoxLayout(group)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.discovery_type_input = QComboBox()

        for discovery_type in DiscoveryType:

            self.discovery_type_input.addItem(
                discovery_type.value,
                discovery_type,
            )

        self.discovery_type_input.setCurrentIndex(
            self.discovery_type_input.findData(
                DiscoveryType.COMBINED
            )
        )

        interface_layout = QHBoxLayout()

        self.interface_input = QComboBox()
        self.interface_input.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.interface_input.setMinimumContentsLength(16)

        self.refresh_interfaces_button = QPushButton(
            "Refresh"
        )

        self.refresh_interfaces_button.setObjectName(
            "SecondaryButton"
        )

        interface_layout.addWidget(
            self.interface_input,
            1,
        )

        interface_layout.addWidget(
            self.refresh_interfaces_button
        )

        form.addRow(
            "Discovery mode",
            self.discovery_type_input,
        )

        form.addRow(
            "Network interface",
            interface_layout,
        )

        layout.addLayout(form)

        self.authorization_checkbox = QCheckBox(
            "I am authorized to discover devices on this network."
        )

        layout.addWidget(
            self.authorization_checkbox
        )

        self.interface_information_label = QLabel(
            "Select a network interface."
        )

        self.interface_information_label.setObjectName(
            "InformationLabel"
        )

        self.interface_information_label.setWordWrap(True)

        layout.addWidget(
            self.interface_information_label
        )

        return group

    # ========================================================
    # PROGRESS SECTION
    # ========================================================

    def create_progress_section(self) -> QGroupBox:

        group = QGroupBox("Discovery Progress")

        layout = QVBoxLayout(group)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(5)

        self.status_label = QLabel("Ready")

        self.status_label.setObjectName(
            "DiscoveryStatus"
        )

        self.status_label.setWordWrap(True)

        self.progress_bar = QProgressBar()

        self.progress_bar.setObjectName(
            "DiscoveryProgressBar"
        )

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)

        buttons = QHBoxLayout()

        self.start_button = QPushButton(
            "Start Discovery"
        )

        self.start_button.setObjectName(
            "PrimaryButton"
        )

        self.cancel_button = QPushButton(
            "Cancel Discovery"
        )

        self.cancel_button.setObjectName(
            "DangerButton"
        )

        self.cancel_button.setEnabled(False)

        buttons.addWidget(self.start_button)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch()

        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)
        layout.addLayout(buttons)

        return group

    # ========================================================
    # STATISTICS SECTION
    # ========================================================

    def create_statistics_section(self) -> QWidget:

        widget = QWidget()
        layout = QHBoxLayout(widget)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.total_count_label = self.create_statistic_card(
            layout,
            "Observations",
        )

        self.network_count_label = self.create_statistic_card(
            layout,
            "Network",
        )

        self.usb_count_label = self.create_statistic_card(
            layout,
            "USB",
        )

        self.classified_count_label = self.create_statistic_card(
            layout,
            "Classified",
        )

        self.registered_count_label = self.create_statistic_card(
            layout,
            "Registered",
        )

        return widget

    @staticmethod
    def create_statistic_card(
        parent_layout,
        title: str,
    ) -> QLabel:

        card = QWidget()
        card.setObjectName("DashboardCard")

        layout = QVBoxLayout(card)

        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(2)

        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")

        value_label = QLabel("0")
        value_label.setObjectName("CardValue")

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        parent_layout.addWidget(card, 1)

        return value_label

    # ========================================================
    # RESULTS SECTION
    # ========================================================

    def create_results_section(self) -> QGroupBox:

        group = QGroupBox("Discovered Devices")

        layout = QVBoxLayout(group)

        self.results_table = QTableWidget()

        self.results_table.setObjectName(
            "DiscoveryResultsTable"
        )

        self.results_table.setColumnCount(10)

        self.results_table.setHorizontalHeaderLabels([
            "Record ID",
            "Device Name",
            "Device Type",
            "Manufacturer",
            "Connection",
            "Address",
            "Method",
            "Confidence",
            "Registration",
            "Discovered At",
        ])

        self.results_table.setColumnHidden(0, True)

        self.results_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.results_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.results_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.results_table.setAlternatingRowColors(True)

        self.results_table.verticalHeader().setVisible(
            False
        )

        header = self.results_table.horizontalHeader()

        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(55)
        header.sectionDoubleClicked.connect(self.results_table.resizeColumnToContents)
        self.results_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results_table.setMinimumHeight(80)
        self.results_table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

        layout.addWidget(self.results_table)

        self.results_information_label = QLabel(
            "No discovery observations available."
        )

        self.results_information_label.setObjectName(
            "InformationLabel"
        )

        self.results_information_label.setWordWrap(True)

        layout.addWidget(
            self.results_information_label
        )

        return group

    # ========================================================
    # LOG SECTION
    # ========================================================

    def create_log_section(self) -> QGroupBox:

        group = QGroupBox("Discovery Activity")

        layout = QVBoxLayout(group)

        self.activity_log = QPlainTextEdit()

        self.activity_log.setObjectName(
            "DiscoveryActivityLog"
        )

        self.activity_log.setReadOnly(True)
        self.activity_log.setMinimumHeight(36)
        self.activity_log.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

        self.activity_log.setMaximumBlockCount(1000)

        self.activity_log.setPlaceholderText(
            "Discovery activity will appear here."
        )

        layout.addWidget(self.activity_log)

        return group

    # ========================================================
    # ACTION BUTTONS
    # ========================================================

    def create_action_buttons(self) -> QGridLayout:

        layout = QGridLayout()
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(5)

        self.register_button = QPushButton(
            "Register Selected"
        )

        self.register_button.setObjectName(
            "PrimaryButton"
        )

        self.associate_button = QPushButton(
            "Associate Existing"
        )
        self.associate_button.setToolTip("Associate with an existing registered device.")

        self.associate_button.setObjectName(
            "SecondaryButton"
        )

        self.details_button = QPushButton(
            "View Details"
        )

        self.details_button.setObjectName(
            "SecondaryButton"
        )

        self.retry_button = QPushButton(
            "Retry Save"
        )

        self.retry_button.setObjectName(
            "SecondaryButton"
        )

        self.retry_button.setVisible(False)

        self.close_button = QPushButton("Close")

        self.close_button.setObjectName(
            "SecondaryButton"
        )

        layout.addWidget(self.register_button, 0, 0)
        layout.addWidget(self.associate_button, 0, 1)
        layout.addWidget(self.details_button, 0, 2)
        layout.addWidget(self.retry_button, 1, 0, 1, 2)
        layout.addWidget(self.close_button, 1, 2)
        for column in range(3):
            layout.setColumnStretch(column, 1)

        return layout

    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================

    def connect_signals(self) -> None:

        self.discovery_type_input.currentIndexChanged.connect(
            self.update_discovery_mode
        )

        self.interface_input.currentIndexChanged.connect(
            self.on_interface_changed
        )

        self.authorization_checkbox.toggled.connect(
            self.update_controls
        )

        self.refresh_interfaces_button.clicked.connect(
            self.refresh_interfaces
        )

        self.start_button.clicked.connect(
            self.start_discovery
        )

        self.cancel_button.clicked.connect(
            self.cancel_discovery
        )

        self.register_button.clicked.connect(
            self.register_selected_device
        )

        self.associate_button.clicked.connect(
            self.associate_selected_device
        )

        self.details_button.clicked.connect(
            self.show_selected_details
        )

        self.retry_button.clicked.connect(
            self.retry_persistence
        )

        self.close_button.clicked.connect(
            self.reject
        )

        self.results_table.itemSelectionChanged.connect(
            self.update_controls
        )

        self.results_table.cellDoubleClicked.connect(
            self.show_selected_details
        )

        self.controller.started.connect(
            self.on_discovery_started
        )

        self.controller.progress_changed.connect(
            self.on_progress_changed
        )

        self.controller.status_changed.connect(
            self.on_status_changed
        )

        self.controller.device_discovered.connect(
            self.on_device_discovered
        )

        self.controller.result_ready.connect(
            self.on_result_ready
        )

        self.controller.completed.connect(
            self.on_discovery_completed
        )

        self.controller.cancelled.connect(
            self.on_discovery_cancelled
        )

        self.controller.failed.connect(
            self.on_discovery_failed
        )

        self.controller.finished.connect(
            self.on_discovery_finished
        )

        self.controller.running_changed.connect(
            self.update_controls
        )

    # ========================================================
    # NETWORK INTERFACE MANAGEMENT
    # ========================================================

    @Slot()
    def refresh_interfaces(self) -> None:

        if self.controller.is_running:
            return

        previous_interface = (
            self.interface_input.currentData()
        )

        self.interface_input.blockSignals(True)

        try:

            self.interface_input.clear()

            interfaces = (
                self.discovery_service
                .get_available_interfaces()
            )

            for interface in interfaces:

                name = interface.get("name", "")

                if not name:
                    continue

                addresses = interface.get(
                    "ipv4_addresses",
                    [],
                )

                address_text = ", ".join(addresses)

                display_name = (
                    f"{name} — {address_text}"
                    if address_text
                    else name
                )

                self.interface_input.addItem(
                    display_name,
                    name,
                )

            previous_index = (
                self.interface_input.findData(
                    previous_interface
                )
            )

            if previous_index >= 0:

                self.interface_input.setCurrentIndex(
                    previous_index
                )

            elif self.interface_input.count():

                self.interface_input.setCurrentIndex(0)

            if not self.interface_input.count():

                self.interface_information_label.setText(
                    "No eligible network interfaces found. "
                    "USB discovery remains available."
                )

            else:

                self.interface_information_label.setText(
                    f"{self.interface_input.count()} "
                    "eligible network interfaces available."
                )

        except Exception as error:

            LOGGER.exception(
                "Unable to retrieve network interfaces."
            )

            self.interface_information_label.setText(
                f"Interface detection failed: {error}"
            )

        finally:

            self.interface_input.blockSignals(False)

        self.authorization_checkbox.setChecked(False)

        self.update_controls()

    def get_discovery_type(self) -> DiscoveryType:

        value = (
            self.discovery_type_input.currentData()
        )

        if isinstance(value, DiscoveryType):

            return value

        return DiscoveryType(value)

    def get_interface_name(self) -> str:

        return str(
            self.interface_input.currentData() or ""
        )

    def requires_network(self) -> bool:

        return self.get_discovery_type() in (
            DiscoveryType.NETWORK,
            DiscoveryType.COMBINED,
        )

    def on_interface_changed(self, *_args) -> None:

        self.authorization_checkbox.setChecked(False)

        self.update_controls()

    def update_discovery_mode(self, *_args) -> None:

        requires_network = self.requires_network()

        self.authorization_checkbox.setChecked(False)

        self.authorization_checkbox.setVisible(
            requires_network
        )

        if requires_network:

            self.interface_information_label.setText(
                "Discovery is limited to advertised services "
                "on the selected local network interface."
            )

        else:

            self.interface_information_label.setText(
                "USB discovery enumerates serial devices "
                "without opening their ports."
            )

        self.update_controls()

    # ========================================================
    # CONTROL STATE
    # ========================================================

    def update_controls(self, *_args) -> None:

        running = self.controller.is_running

        requires_network = self.requires_network()

        can_start = not running

        if requires_network:

            can_start = (
                can_start
                and bool(self.get_interface_name())
                and self.authorization_checkbox.isChecked()
            )

        self.start_button.setEnabled(can_start)

        self.cancel_button.setEnabled(running)

        self.discovery_type_input.setEnabled(
            not running
        )

        self.interface_input.setEnabled(
            not running and requires_network
        )

        self.refresh_interfaces_button.setEnabled(
            not running and requires_network
        )

        self.authorization_checkbox.setEnabled(
            not running and requires_network
        )

        device = self.get_selected_device()
        record = self.get_selected_record()

        can_register = (
            not running
            and record is not None
            and not record.is_registered
        )

        self.register_button.setEnabled(can_register)
        self.associate_button.setEnabled(can_register)

        self.details_button.setEnabled(
            device is not None
        )

        self.retry_button.setEnabled(not running)

    # ========================================================
    # DISCOVERY EXECUTION
    # ========================================================

    @Slot()
    def start_discovery(self) -> None:

        if self.controller.is_running:
            return

        discovery_type = self.get_discovery_type()

        interface_name = ""

        if self.requires_network():

            interface_name = self.get_interface_name()

            if not interface_name:

                QMessageBox.warning(
                    self,
                    "Network Interface Required",
                    "Select a network interface.",
                )

                return

            if not self.authorization_checkbox.isChecked():

                QMessageBox.warning(
                    self,
                    "Authorization Required",
                    "Confirm that you are authorized "
                    "to discover devices on this network.",
                )

                return

        previous_result = (
            self.discovery_service.get_last_result()
        )

        if (
            previous_result is not None
            and not previous_result.persisted
        ):

            answer = QMessageBox.question(
                self,
                "Unsaved Discovery Results",
                "The previous discovery results have not "
                "been saved. Starting another discovery "
                "will replace them.\n\nContinue?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

        self.clear_results()

        try:

            self.controller.start_discovery(
                discovery_type=discovery_type,
                interface_name=interface_name,
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to start discovery."
            )

            QMessageBox.critical(
                self,
                "Discovery Error",
                str(error),
            )

        self.update_controls()

    @Slot()
    def cancel_discovery(self) -> None:

        if not self.controller.is_running:
            return

        self.controller.cancel_discovery()

        self.cancel_button.setEnabled(False)

        self.status_label.setText(
            "Cancelling discovery..."
        )

        self.append_log(
            "Cancellation requested."
        )

    # ========================================================
    # DISCOVERY CALLBACKS
    # ========================================================

    @Slot()
    def on_discovery_started(self) -> None:

        self.append_log("Discovery started.")

        self.update_controls()

    @Slot(int)
    def on_progress_changed(
        self,
        progress: int,
    ) -> None:

        self.progress_bar.setValue(progress)

    @Slot(str)
    def on_status_changed(
        self,
        message: str,
    ) -> None:

        self.status_label.setText(message)

        self.append_log(message)

    @Slot(object)
    def on_device_discovered(
        self,
        device: DiscoveredDevice,
    ) -> None:

        if not isinstance(device, DiscoveredDevice):
            return

        self._observations.append(device)

        self.add_device_row(device)

        self.update_statistics()

        self.append_log(
            f"Discovered: {device.name} "
            f"({device.device_type})"
        )

        self.update_controls()

    @Slot(object)
    def on_result_ready(
        self,
        result: DiscoveryResult,
    ) -> None:

        self._result = result

        self.load_result(result)

    @Slot(object)
    def on_discovery_completed(
        self,
        result: DiscoveryResult,
    ) -> None:

        self.progress_bar.setValue(100)

        self.status_label.setText(
            "Discovery completed successfully."
        )

        self.append_log(
            f"Session {result.session_id} completed "
            f"with {result.total_devices} observations."
        )

        self.discovery_completed.emit(result)

    @Slot(object)
    def on_discovery_cancelled(self, result) -> None:

        if result is not None:

            self.load_result(result)

        self.status_label.setText(
            "Discovery cancelled."
        )

        self.append_log(
            "Discovery operation cancelled."
        )

    @Slot(str)
    def on_discovery_failed(
        self,
        message: str,
    ) -> None:

        self.status_label.setText(
            "Discovery failed."
        )

        self.append_log(
            f"ERROR: {message}"
        )

        result = (
            self.discovery_service.get_last_result()
        )

        if result is not None:

            self.load_result(result)

            self.retry_button.setVisible(
                not result.persisted
            )

        if not self._close_requested:

            QMessageBox.warning(
                self,
                "Discovery Error",
                message,
            )

    @Slot()
    def on_discovery_finished(self) -> None:

        self.update_controls()

        self.discovery_finished.emit()

        if self._close_requested:

            self._close_requested = False

            super().reject()

    # ========================================================
    # RESULT MANAGEMENT
    # ========================================================

    def clear_results(self) -> None:

        self._result = None
        self._observations.clear()
        self._records.clear()

        self.results_table.setRowCount(0)

        self.activity_log.clear()

        self.progress_bar.setValue(0)

        self.retry_button.setVisible(False)

        self.results_information_label.setText(
            "Waiting for discovery observations..."
        )

        self.update_statistics()

    def load_result(
        self,
        result: DiscoveryResult,
    ) -> None:

        self._result = result

        self._records = list(result.records)

        if (
            result.persisted
            and result.session_id is not None
            and not self._records
            and result.devices
        ):

            try:

                self._records = (
                    self.discovery_service
                    .get_session_records(
                        result.session_id
                    )
                )

            except Exception as error:

                self.append_log(
                    f"Unable to reload records: {error}"
                )

        self.results_table.setRowCount(0)

        if self._records:

            self._observations = [
                record.device
                for record in self._records
            ]

            for record in self._records:

                self.add_device_row(
                    record.device,
                    record_id=record.id,
                )

        else:

            self._observations = list(
                result.devices
            )

            for device in self._observations:

                self.add_device_row(device)

        for error in result.errors:

            self.append_log(
                f"WARNING: {error}"
            )

        self.retry_button.setVisible(
            not result.persisted
        )

        if result.persisted:

            self.results_information_label.setText(
                f"{len(self._observations)} observations "
                f"in discovery session {result.session_id}. "
                "Select an observation to register it."
            )

        else:

            self.results_information_label.setText(
                "Results are not saved. Registration "
                "requires successful persistence."
            )

        self.update_statistics()
        self.update_controls()

    # ========================================================
    # TABLE MANAGEMENT
    # ========================================================

    def add_device_row(
        self,
        device: DiscoveredDevice,
        record_id: Optional[int] = None,
    ) -> None:

        row = self.results_table.rowCount()

        self.results_table.insertRow(row)

        values = (
            str(record_id) if record_id else "",
            device.name,
            device.device_type,
            device.manufacturer or "Unknown",
            device.connection_type.value,
            device.display_address,
            device.discovery_method.value,
            f"{device.confidence_percentage:.1f}%",
            device.registration_status,
            device.discovered_at,
        )

        for column, value in enumerate(values):

            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))

            item.setFlags(
                item.flags()
                & ~Qt.ItemFlag.ItemIsEditable
            )

            if column == 0:

                item.setData(
                    Qt.ItemDataRole.UserRole,
                    record_id,
                )

            elif column == 1:

                item.setData(
                    Qt.ItemDataRole.UserRole,
                    device,
                )

            if column in (4, 6, 7, 8):

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

            self.results_table.setItem(
                row,
                column,
                item,
            )

    def get_selected_device(
        self,
    ) -> Optional[DiscoveredDevice]:

        row = self.results_table.currentRow()

        if row < 0:
            return None

        item = self.results_table.item(row, 1)

        if item is None:
            return None

        return item.data(
            Qt.ItemDataRole.UserRole
        )

    def get_selected_record(self):

        row = self.results_table.currentRow()

        if row < 0:
            return None

        item = self.results_table.item(row, 0)

        if item is None:
            return None

        record_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        if record_id is None:
            return None

        for record in self._records:

            if record.id == record_id:

                return record

        return None

    # ========================================================
    # STATISTICS
    # ========================================================

    def update_statistics(self) -> None:

        devices = self._observations

        total = len(devices)

        network_count = sum(
            device.is_network_device
            for device in devices
        )

        usb_count = sum(
            device.is_usb_device
            for device in devices
        )

        classified_count = sum(
            device.is_classified
            for device in devices
        )

        registered_count = sum(
            device.is_registered
            for device in devices
        )

        self.total_count_label.setText(
            str(total)
        )

        self.network_count_label.setText(
            str(network_count)
        )

        self.usb_count_label.setText(
            str(usb_count)
        )

        self.classified_count_label.setText(
            str(classified_count)
        )

        self.registered_count_label.setText(
            str(registered_count)
        )

    # ========================================================
    # DEVICE REGISTRATION
    # ========================================================

    @Slot()
    def register_selected_device(self) -> None:

        if self.controller.is_running:
            return

        record = self.get_selected_record()

        if record is None or record.is_registered:
            return

        try:

            matches = (
                self.discovery_service
                .find_record_matches(record.id)
            )

            allow_duplicate = False

            if matches:

                answer = QMessageBox.question(
                    self,
                    "Potential Duplicate Device",
                    "A potentially matching device already "
                    "exists in the inventory.\n\n"
                    "Register this observation as a "
                    "separate device?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )

                if answer != QMessageBox.StandardButton.Yes:
                    return

                allow_duplicate = True

            notes, accepted = QInputDialog.getMultiLineText(
                self,
                "Register Device",
                f"Optional notes for {record.device.name}:",
            )

            if not accepted:
                return

            device = (
                self.discovery_service.register_record(
                    record_id=record.id,
                    notes=notes,
                    allow_duplicate=allow_duplicate,
                )
            )

            self._registered_count += 1

            self.devices_changed.emit()

            self.append_log(
                f"Registered device: {device.name} "
                f"(ID: {device.id})"
            )

            self.refresh_saved_results()

            QMessageBox.information(
                self,
                "Device Registered",
                f"{device.name} has been registered.",
            )

        except DuplicateDeviceError as error:

            QMessageBox.warning(
                self,
                "Duplicate Device",
                str(error),
            )

        except Exception as error:

            LOGGER.exception(
                "Device registration failed."
            )

            # Registration and association use separate
            # transactions. Refresh inventory even when
            # association fails after registration commits.

            self.devices_changed.emit()

            self.refresh_saved_results()

            QMessageBox.critical(
                self,
                "Registration Error",
                str(error),
            )

    # ========================================================
    # EXISTING DEVICE ASSOCIATION
    # ========================================================

    @Slot()
    def associate_selected_device(self) -> None:

        if self.controller.is_running:
            return

        record = self.get_selected_record()

        if record is None or record.is_registered:
            return

        try:

            matches = (
                self.discovery_service
                .find_record_matches(record.id)
            )

            if not matches:

                QMessageBox.information(
                    self,
                    "No Matching Devices",
                    "No potential matching devices "
                    "were found in the inventory.",
                )

                return

            options = [
                f"{device.name} — ID {device.id}"
                for device in matches
            ]

            selected, accepted = QInputDialog.getItem(
                self,
                "Associate Existing Device",
                "Select a registered device:",
                options,
                0,
                False,
            )

            if not accepted:
                return

            device = matches[
                options.index(selected)
            ]

            answer = QMessageBox.question(
                self,
                "Confirm Association",
                f"Associate this observation with "
                f"{device.name}?\n\n"
                "Confirm that both records represent "
                "the same physical hardware. Matching "
                "identifiers alone are not definitive proof.",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

            updated_device = (
                self.discovery_service
                .associate_record_with_device(
                    record_id=record.id,
                    device_id=device.id,
                    update_classification=False,
                )
            )

            self.devices_changed.emit()

            self.append_log(
                f"Associated observation {record.id} "
                f"with device {updated_device.id}."
            )

            self.refresh_saved_results()

            QMessageBox.information(
                self,
                "Device Associated",
                f"Observation associated with "
                f"{updated_device.name}.",
            )

        except Exception as error:

            LOGGER.exception(
                "Device association failed."
            )

            self.devices_changed.emit()

            self.refresh_saved_results()

            QMessageBox.critical(
                self,
                "Association Error",
                str(error),
            )

    # ========================================================
    # DEVICE DETAILS
    # ========================================================

    def show_selected_details(self, *_args) -> None:

        device = self.get_selected_device()

        if device is None:
            return

        dialog = QDialog(self)

        dialog.setWindowTitle("Discovery Details")
        dialog.resize(650, 600)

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
            f"Device name: {device.name}",
            f"Device type: {device.device_type}",
            f"Manufacturer: {device.manufacturer or 'Unknown'}",
            f"Model: {device.model or 'Unknown'}",
            f"Connection: {device.connection_type.value}",
            f"Discovery method: {device.discovery_method.value}",
            f"Hostname: {device.hostname or 'Not available'}",
            f"IP address: {device.ip_address or 'Not available'}",
            f"MAC address: {device.mac_address or 'Not available'}",
            f"Service name: {device.service_name or 'Not available'}",
            f"Service type: {device.service_type or 'Not available'}",
            f"Port: {device.port or 'Not available'}",
            f"Serial port: {device.serial_port or 'Not available'}",
            f"Serial number: {device.serial_number or 'Not available'}",
            f"USB identifier: {device.usb_identifier or 'Not available'}",
            f"Confidence: {device.confidence_percentage:.1f}%",
            f"Confidence level: {device.confidence_label}",
            f"Registration: {device.registration_status}",
            f"Discovered at: {device.discovered_at}",
            "",
            "Discovery Metadata",
            "=" * 40,
            device.get_metadata_json(),
            "",
            "Classification confidence is heuristic "
            "and does not guarantee hardware identity.",
        ]

        details.setPlainText(
            "\n".join(lines)
        )

        layout.addWidget(details, 1)

        close_button = QPushButton("Close")

        close_button.clicked.connect(
            dialog.accept
        )

        layout.addWidget(close_button)

        dialog.exec()

    # ========================================================
    # PERSISTENCE RECOVERY
    # ========================================================

    @Slot()
    def retry_persistence(self) -> None:

        if self.controller.is_running:
            return

        self.retry_button.setEnabled(False)

        try:

            result = (
                self.discovery_service.retry_persistence()
            )

            self.load_result(result)

            self.retry_button.setVisible(
                not result.persisted
            )

            self.append_log(
                "Discovery results saved successfully."
            )

            self.status_label.setText(
                "Discovery results saved."
            )

            if result.success:

                self.discovery_completed.emit(result)

        except Exception as error:

            LOGGER.exception(
                "Discovery persistence retry failed."
            )

            QMessageBox.critical(
                self,
                "Persistence Error",
                str(error),
            )

        finally:

            self.update_controls()

    def refresh_saved_results(self) -> None:

        if (
            self._result is None
            or self._result.session_id is None
        ):
            return

        try:

            session_id = self._result.session_id

            records = (
                self.discovery_service
                .get_session_records(session_id)
            )

            self._result.records = records

            self._result.devices = [
                record.device
                for record in records
            ]

            self.load_result(self._result)

        except Exception as error:

            LOGGER.exception(
                "Unable to refresh discovery results."
            )

            self.append_log(
                f"Refresh error: {error}"
            )

    # ========================================================
    # ACTIVITY LOG
    # ========================================================

    def append_log(self, message: str) -> None:

        self.activity_log.appendPlainText(
            str(message)
        )

    # ========================================================
    # RESULT ACCESS
    # ========================================================

    def get_result(
        self,
    ) -> Optional[DiscoveryResult]:

        return self._result

    def get_registered_count(self) -> int:

        return self._registered_count

    def get_discovered_devices(
        self,
    ) -> list[DiscoveredDevice]:

        return list(self._observations)

    def get_discovery_records(self) -> list:

        return list(self._records)

    # ========================================================
    # SAFE DIALOG SHUTDOWN
    # ========================================================

    def request_close(self) -> bool:

        if not self.controller.is_running:
            return True

        if self._close_requested:
            return False

        answer = QMessageBox.question(
            self,
            "Discovery In Progress",
            "A discovery operation is currently running.\n\n"
            "Cancel discovery and close this dialog "
            "when the background thread finishes?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer == QMessageBox.StandardButton.Yes:

            self._close_requested = True

            self.controller.shutdown()

            self.status_label.setText(
                "Waiting for discovery to finish..."
            )

            self.close_button.setEnabled(False)
            self.cancel_button.setEnabled(False)

        return False

    def reject(self) -> None:

        if self.request_close():

            super().reject()

    def closeEvent(self, event) -> None:

        if self.request_close():

            event.accept()

        else:

            event.ignore()