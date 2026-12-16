"""
CircuitVault - Dashboard Page
Version: 0.3.0
File: app/pages/dashboard_page.py

Responsibilities:
    - Display inventory statistics
    - Display registered device statistics
    - Display network and USB discovery statistics
    - Display recent discovery sessions
    - Display recently discovered devices
    - Display stock alerts and reorder recommendations
    - Display recent stock transactions
    - Display sensor and project statistics
    - Provide quick navigation

Integration notes:
    - Uses SQLite schema version 3.
    - DiscoveryService is optional for backward compatibility.
    - Device status represents recorded presence, not live monitoring.
    - Runtime integration testing remains pending.
"""

import logging

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, Signal, Slot

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QProgressBar,
    QMessageBox,
)

from database.database import DatabaseManager
from database.component_repository import ComponentRepository

from services.inventory_service import InventoryService
from services.discovery_service import DiscoveryService


LOGGER = logging.getLogger(__name__)


# ============================================================
# DASHBOARD CARD
# ============================================================

class DashboardCard(QFrame):
    """Reusable dashboard statistics card."""

    def __init__(
        self,
        title: str,
        value: str = "0",
        description: str = "",
        status: str = "normal",
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.setObjectName("DashboardCard")
        self.setProperty("cardStatus", status)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(True)

        self.value_label = QLabel(str(value))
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

    def set_description(self, description: str) -> None:

        self.description_label.setText(description)

    def set_status(self, status: str) -> None:

        self.setProperty("cardStatus", status)

        self.style().unpolish(self)
        self.style().polish(self)
        self.update()


# ============================================================
# DASHBOARD SECTION
# ============================================================

class DashboardSection(QFrame):
    """Reusable dashboard content section."""

    def __init__(
        self,
        title: str,
        description: str = "",
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.setObjectName("DashboardSection")

        self.content_layout = QVBoxLayout(self)

        self.content_layout.setContentsMargins(
            18, 18, 18, 18
        )

        self.content_layout.setSpacing(12)

        title_label = QLabel(title)
        title_label.setObjectName("SectionTitle")

        self.content_layout.addWidget(title_label)

        if description:

            description_label = QLabel(description)

            description_label.setObjectName(
                "SectionDescription"
            )

            description_label.setWordWrap(True)

            self.content_layout.addWidget(
                description_label
            )

    def add_widget(self, widget: QWidget) -> None:

        self.content_layout.addWidget(widget)

    def add_layout(self, layout) -> None:

        self.content_layout.addLayout(layout)


# ============================================================
# DASHBOARD PAGE
# ============================================================

class DashboardPage(QWidget):
    """Central inventory and hardware monitoring dashboard."""

    navigation_requested = Signal(str)

    def __init__(
        self,
        database: Optional[DatabaseManager] = None,
        inventory_service: Optional[InventoryService] = None,
        parent: Optional[QWidget] = None,
        *,
        discovery_service: Optional[DiscoveryService] = None,
    ):

        super().__init__(parent)

        self.database = (
            database
            if database is not None
            else DatabaseManager()
        )

        if database is None:

            self.database.initialize_database()

        self.inventory_service = (
            inventory_service
            if inventory_service is not None
            else InventoryService(
                ComponentRepository(self.database)
            )
        )

        self.discovery_service = discovery_service

        self.inventory_cards = {}
        self.device_cards = {}
        self.discovery_cards = {}
        self.system_cards = {}

        self.setObjectName("DashboardPage")

        self.setup_ui()
        self.refresh_dashboard()

    # ========================================================
    # USER INTERFACE
    # ========================================================

    def setup_ui(self) -> None:

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.scroll_area = QScrollArea()

        self.scroll_area.setWidgetResizable(True)

        self.scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.dashboard_content = QWidget()

        self.dashboard_content.setObjectName(
            "DashboardContent"
        )

        self.dashboard_layout = QVBoxLayout(
            self.dashboard_content
        )

        self.dashboard_layout.setContentsMargins(
            24, 24, 24, 24
        )

        self.dashboard_layout.setSpacing(20)

        self.dashboard_layout.addLayout(
            self.create_header()
        )

        self.dashboard_layout.addWidget(
            self.create_inventory_section()
        )

        self.dashboard_layout.addWidget(
            self.create_device_section()
        )

        self.dashboard_layout.addWidget(
            self.create_discovery_section()
        )

        self.dashboard_layout.addWidget(
            self.create_system_section()
        )

        self.dashboard_layout.addWidget(
            self.create_quick_actions()
        )

        self.dashboard_layout.addWidget(
            self.create_stock_distribution_section()
        )

        self.dashboard_layout.addWidget(
            self.create_stock_alerts_section()
        )

        self.dashboard_layout.addWidget(
            self.create_category_section()
        )

        self.dashboard_layout.addWidget(
            self.create_device_type_section()
        )

        self.dashboard_layout.addWidget(
            self.create_connection_type_section()
        )

        self.dashboard_layout.addWidget(
            self.create_recent_discovery_section()
        )

        self.dashboard_layout.addWidget(
            self.create_recent_devices_section()
        )

        self.dashboard_layout.addWidget(
            self.create_recent_observations_section()
        )

        self.dashboard_layout.addWidget(
            self.create_reorder_section()
        )

        self.dashboard_layout.addWidget(
            self.create_recent_transactions_section()
        )

        self.dashboard_layout.addStretch()

        self.scroll_area.setWidget(
            self.dashboard_content
        )

        main_layout.addWidget(self.scroll_area)

    # ========================================================
    # PAGE HEADER
    # ========================================================

    def create_header(self) -> QHBoxLayout:

        layout = QHBoxLayout()

        information = QVBoxLayout()

        title = QLabel("Dashboard")
        title.setObjectName("PageTitle")

        description = QLabel(
            "Overview of your electronics inventory, "
            "registered hardware, discovery activity "
            "and project resources."
        )

        description.setObjectName("PageDescription")
        description.setWordWrap(True)

        self.last_updated_label = QLabel(
            "Last updated: Not yet refreshed"
        )

        self.last_updated_label.setObjectName(
            "LastUpdatedLabel"
        )

        information.addWidget(title)
        information.addWidget(description)
        information.addWidget(self.last_updated_label)

        layout.addLayout(information, 1)

        self.refresh_button = QPushButton(
            "Refresh Dashboard"
        )

        self.refresh_button.setObjectName(
            "SecondaryButton"
        )

        self.refresh_button.clicked.connect(
            self.refresh_dashboard
        )

        layout.addWidget(
            self.refresh_button,
            alignment=Qt.AlignmentFlag.AlignTop,
        )

        return layout

    # ========================================================
    # CARD GRID UTILITIES
    # ========================================================

    @staticmethod
    def create_card_grid(
        definitions: list,
        card_collection: dict,
        columns: int = 4,
    ) -> QGridLayout:

        layout = QGridLayout()
        layout.setSpacing(12)

        for index, definition in enumerate(definitions):

            key, title, description, status = definition

            card = DashboardCard(
                title=title,
                description=description,
                status=status,
            )

            card_collection[key] = card

            layout.addWidget(
                card,
                index // columns,
                index % columns,
            )

        for column in range(columns):

            layout.setColumnStretch(column, 1)

        return layout

    # ========================================================
    # INVENTORY SECTION
    # ========================================================

    def create_inventory_section(self) -> DashboardSection:

        section = DashboardSection(
            "Inventory Overview",
            "Component quantities, availability and value.",
        )

        definitions = [
            (
                "total_components",
                "Total Components",
                "Unique component records",
                "normal",
            ),
            (
                "total_quantity",
                "Total Quantity",
                "Individual components in stock",
                "normal",
            ),
            (
                "inventory_value",
                "Inventory Value",
                "Estimated total stock value",
                "success",
            ),
            (
                "total_categories",
                "Categories",
                "Component classifications",
                "normal",
            ),
            (
                "healthy_stock",
                "Healthy Stock",
                "Components with sufficient stock",
                "success",
            ),
            (
                "low_stock_available",
                "Low Stock",
                "Available but at or below minimum",
                "warning",
            ),
            (
                "out_of_stock",
                "Out of Stock",
                "Components requiring replenishment",
                "danger",
            ),
            (
                "availability_percentage",
                "Availability",
                "Component records with stock",
                "normal",
            ),
        ]

        section.add_layout(
            self.create_card_grid(
                definitions,
                self.inventory_cards,
            )
        )

        return section

    # ========================================================
    # DEVICE SECTION
    # ========================================================

    def create_device_section(self) -> DashboardSection:

        section = DashboardSection(
            "Registered Devices",
            "Hardware inventory and last recorded presence.",
        )

        definitions = [
            (
                "total_devices",
                "Total Devices",
                "Registered hardware",
                "normal",
            ),
            (
                "online_devices",
                "Online",
                "Last recorded as online",
                "success",
            ),
            (
                "offline_devices",
                "Offline",
                "Last recorded as offline",
                "danger",
            ),
            (
                "unknown_devices",
                "Unknown",
                "Presence not established",
                "warning",
            ),
            (
                "network_devices",
                "Network Devices",
                "Network-connected hardware",
                "normal",
            ),
            (
                "usb_devices",
                "USB Devices",
                "USB serial hardware",
                "normal",
            ),
            (
                "manual_devices",
                "Manual Devices",
                "Manually configured connections",
                "normal",
            ),
            (
                "discovered_devices",
                "Discovered Devices",
                "Previously observed registered hardware",
                "normal",
            ),
        ]

        section.add_layout(
            self.create_card_grid(
                definitions,
                self.device_cards,
            )
        )

        information = QLabel(
            "Device status is based on recorded observations. "
            "An absent discovery result does not establish "
            "that a device is offline."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        section.add_widget(information)

        return section

    # ========================================================
    # DISCOVERY SECTION
    # ========================================================

    def create_discovery_section(self) -> DashboardSection:

        section = DashboardSection(
            "Device Discovery",
            "Network and USB discovery activity.",
        )

        definitions = [
            (
                "total_sessions",
                "Discovery Sessions",
                "All recorded discovery operations",
                "normal",
            ),
            (
                "completed_sessions",
                "Completed Sessions",
                "Successfully completed operations",
                "success",
            ),
            (
                "failed_sessions",
                "Failed Sessions",
                "Operations reporting errors",
                "danger",
            ),
            (
                "cancelled_sessions",
                "Cancelled Sessions",
                "Operations stopped by the user",
                "warning",
            ),
            (
                "total_discovery_records",
                "Observations",
                "Recorded discovery observations",
                "normal",
            ),
            (
                "registered_discovery_records",
                "Registered Observations",
                "Observations linked to inventory devices",
                "success",
            ),
            (
                "unregistered_records",
                "Unregistered Observations",
                "Observations without registration",
                "warning",
            ),
            (
                "running_sessions",
                "Running Sessions",
                "Sessions recorded as running",
                "normal",
            ),
        ]

        section.add_layout(
            self.create_card_grid(
                definitions,
                self.discovery_cards,
            )
        )

        self.last_discovery_label = QLabel(
            "Last successful discovery: Not recorded"
        )

        self.last_discovery_label.setObjectName(
            "InformationLabel"
        )

        self.last_discovery_label.setWordWrap(True)

        section.add_widget(
            self.last_discovery_label
        )

        self.latest_session_label = QLabel(
            "Latest session: Not available"
        )

        self.latest_session_label.setObjectName(
            "InformationLabel"
        )

        self.latest_session_label.setWordWrap(True)

        section.add_widget(
            self.latest_session_label
        )

        information = QLabel(
            "Discovery observations may include multiple "
            "advertised services from the same physical device."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        section.add_widget(information)

        return section

    # ========================================================
    # SYSTEM SECTION
    # ========================================================

    def create_system_section(self) -> DashboardSection:

        section = DashboardSection(
            "Projects and Sensor Data",
            "Stored project and sensor information.",
        )

        definitions = [
            (
                "total_projects",
                "Projects",
                "Registered projects",
                "normal",
            ),
            (
                "sensor_readings",
                "Sensor Readings",
                "Stored sensor measurements",
                "normal",
            ),
            (
                "schema_version",
                "Database Schema",
                "Current database schema version",
                "normal",
            ),
            (
                "stock_transactions",
                "Stock Transactions",
                "Recorded inventory movements",
                "normal",
            ),
        ]

        section.add_layout(
            self.create_card_grid(
                definitions,
                self.system_cards,
            )
        )

        return section

    # ========================================================
    # QUICK ACTIONS
    # ========================================================

    def create_quick_actions(self) -> DashboardSection:

        section = DashboardSection(
            "Quick Actions",
            "Navigate directly to CircuitVault workspaces.",
        )

        layout = QGridLayout()
        layout.setSpacing(12)

        actions = [
            ("Manage Components", "components"),
            ("Manage Devices", "devices"),
            ("View Sensor Readings", "sensors"),
            ("Manage Projects", "projects"),
        ]

        for index, (title, page_name) in enumerate(actions):

            button = QPushButton(title)

            button.setObjectName("SecondaryButton")
            button.setMinimumHeight(42)

            button.clicked.connect(
                lambda checked=False, page=page_name:
                self.navigation_requested.emit(page)
            )

            layout.addWidget(
                button,
                index // 2,
                index % 2,
            )

        section.add_layout(layout)

        return section

    # ========================================================
    # STOCK DISTRIBUTION
    # ========================================================

    def create_stock_distribution_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Stock Distribution",
            "Availability across registered components.",
        )

        self.healthy_stock_bar = self.create_stock_bar(
            section,
            "Healthy Stock",
            "healthy",
        )

        self.low_stock_bar = self.create_stock_bar(
            section,
            "Low Stock",
            "warning",
        )

        self.out_of_stock_bar = self.create_stock_bar(
            section,
            "Out of Stock",
            "danger",
        )

        return section

    @staticmethod
    def create_stock_bar(
        section: DashboardSection,
        title: str,
        status: str,
    ) -> QProgressBar:

        layout = QVBoxLayout()
        layout.setSpacing(6)

        label = QLabel(title)

        progress_bar = QProgressBar()

        progress_bar.setObjectName("StockProgressBar")

        progress_bar.setProperty(
            "stockStatus",
            status,
        )

        progress_bar.setRange(0, 100)
        progress_bar.setValue(0)
        progress_bar.setTextVisible(True)

        layout.addWidget(label)
        layout.addWidget(progress_bar)

        section.add_layout(layout)

        return progress_bar

    # ========================================================
    # TABLE UTILITIES
    # ========================================================

    @staticmethod
    def create_table(
        headers: list[str],
        minimum_height: int = 200,
    ) -> QTableWidget:

        table = QTableWidget()

        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)

        table.setMinimumHeight(minimum_height)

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
        table.setShowGrid(False)
        table.setSortingEnabled(False)

        table.verticalHeader().setVisible(False)

        header = table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        if headers:

            header.setSectionResizeMode(
                0,
                QHeaderView.ResizeMode.Stretch,
            )

        header.setStretchLastSection(True)

        return table

    @staticmethod
    def populate_table(
        table: QTableWidget,
        rows: list,
    ) -> None:

        table.setUpdatesEnabled(False)
        table.blockSignals(True)

        try:

            table.clearContents()
            table.setRowCount(len(rows))

            for row_index, row_values in enumerate(rows):

                for column_index, value in enumerate(
                    row_values
                ):

                    if column_index >= table.columnCount():
                        break

                    item = QTableWidgetItem(
                        str(value)
                        if value is not None
                        else "—"
                    )

                    table.setItem(
                        row_index,
                        column_index,
                        item,
                    )

        finally:

            table.blockSignals(False)
            table.setUpdatesEnabled(True)

    @staticmethod
    def normalize_record(record) -> dict:

        if isinstance(record, dict):

            return record

        if hasattr(record, "to_dict"):

            return record.to_dict()

        return dict(record)

    @staticmethod
    def format_currency(value) -> str:

        try:

            return f"${value:,.2f}"

        except (TypeError, ValueError):

            return "$0.00"

    @staticmethod
    def format_percentage(value) -> str:

        try:

            return f"{float(value):.1f}%"

        except (TypeError, ValueError):

            return "0.0%"

    @staticmethod
    def format_address(record: dict) -> str:

        if record.get("connection_type") == "USB":

            return (
                record.get("serial_port")
                or "USB device"
            )

        address = (
            record.get("ip_address")
            or record.get("hostname")
        )

        if not address:

            return "Not available"

        port = record.get("port")

        if port:

            if ":" in address:

                return f"[{address}]:{port}"

            return f"{address}:{port}"

        return address

    # ========================================================
    # STOCK ALERTS SECTION
    # ========================================================

    def create_stock_alerts_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Stock Alerts",
            "Components requiring inventory attention.",
        )

        self.stock_alerts_table = self.create_table([
            "Component",
            "Category",
            "Quantity",
            "Minimum",
            "Supplier",
            "Status",
        ])

        section.add_widget(self.stock_alerts_table)

        self.stock_alerts_label = QLabel(
            "No stock alerts available."
        )

        self.stock_alerts_label.setObjectName(
            "InformationLabel"
        )

        section.add_widget(self.stock_alerts_label)

        return section

    # ========================================================
    # CATEGORY SECTION
    # ========================================================

    def create_category_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Inventory by Category",
            "Component distribution and inventory value.",
        )

        self.category_table = self.create_table([
            "Category",
            "Components",
            "Quantity",
            "Low Stock",
            "Out of Stock",
            "Inventory Value",
        ])

        section.add_widget(self.category_table)

        return section

    # ========================================================
    # DEVICE TYPE SECTION
    # ========================================================

    def create_device_type_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Hardware by Device Type",
            "Registered hardware classifications.",
        )

        self.device_type_table = self.create_table([
            "Device Type",
            "Total Devices",
            "Online",
            "Offline",
            "Unknown",
        ])

        section.add_widget(self.device_type_table)

        return section

    # ========================================================
    # CONNECTION TYPE SECTION
    # ========================================================

    def create_connection_type_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Connection and Discovery Methods",
            "Registered hardware connection distribution.",
        )

        layout = QHBoxLayout()
        layout.setSpacing(14)

        connection_layout = QVBoxLayout()

        connection_title = QLabel("Connection Types")

        connection_title.setObjectName(
            "SectionTitle"
        )

        self.connection_type_table = self.create_table(
            [
                "Connection Type",
                "Devices",
            ],
            minimum_height=150,
        )

        connection_layout.addWidget(connection_title)

        connection_layout.addWidget(
            self.connection_type_table
        )

        method_layout = QVBoxLayout()

        method_title = QLabel("Discovery Methods")

        method_title.setObjectName(
            "SectionTitle"
        )

        self.discovery_method_table = self.create_table(
            [
                "Discovery Method",
                "Devices",
            ],
            minimum_height=150,
        )

        method_layout.addWidget(method_title)

        method_layout.addWidget(
            self.discovery_method_table
        )

        layout.addLayout(connection_layout, 1)
        layout.addLayout(method_layout, 1)

        section.add_layout(layout)

        return section

    # ========================================================
    # RECENT DISCOVERY SESSIONS
    # ========================================================

    def create_recent_discovery_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Recent Discovery Sessions",
            "Latest network and USB discovery operations.",
        )

        self.discovery_sessions_table = self.create_table([
            "Session ID",
            "Type",
            "Interface",
            "Status",
            "Observations",
            "Started At (UTC)",
            "Completed At (UTC)",
        ])

        section.add_widget(
            self.discovery_sessions_table
        )

        self.discovery_sessions_label = QLabel(
            "No discovery sessions recorded."
        )

        self.discovery_sessions_label.setObjectName(
            "InformationLabel"
        )

        section.add_widget(
            self.discovery_sessions_label
        )

        return section

    # ========================================================
    # RECENTLY DISCOVERED DEVICES
    # ========================================================

    def create_recent_devices_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Recently Discovered Devices",
            "Registered hardware with recent discovery activity.",
        )

        self.recent_devices_table = self.create_table([
            "Device Name",
            "Device Type",
            "Manufacturer",
            "Connection",
            "Address",
            "Status",
            "Last Discovered (UTC)",
        ])

        section.add_widget(
            self.recent_devices_table
        )

        return section

    # ========================================================
    # RECENT DISCOVERY OBSERVATIONS
    # ========================================================

    def create_recent_observations_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Recent Discovery Observations",
            "Latest observations, including unregistered hardware.",
        )

        self.recent_observations_table = self.create_table([
            "Device Name",
            "Device Type",
            "Connection",
            "Address",
            "Method",
            "Confidence",
            "Registered",
            "Discovered At (UTC)",
        ])

        section.add_widget(
            self.recent_observations_table
        )

        information = QLabel(
            "Classification confidence is heuristic and "
            "does not guarantee hardware identity."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        section.add_widget(information)

        return section

    # ========================================================
    # REORDER SECTION
    # ========================================================

    def create_reorder_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Reorder Recommendations",
            "Suggested replenishment based on minimum quantities.",
        )

        self.reorder_table = self.create_table([
            "Component",
            "Part Number",
            "Supplier",
            "Current Stock",
            "Minimum Stock",
            "Reorder Quantity",
            "Estimated Cost",
        ])

        section.add_widget(self.reorder_table)

        self.reorder_total_label = QLabel(
            "Estimated reorder cost: $0.00"
        )

        self.reorder_total_label.setObjectName(
            "InformationLabel"
        )

        section.add_widget(
            self.reorder_total_label
        )

        return section

    # ========================================================
    # RECENT TRANSACTIONS SECTION
    # ========================================================

    def create_recent_transactions_section(
        self,
    ) -> DashboardSection:

        section = DashboardSection(
            "Recent Stock Transactions",
            "Latest inventory adjustments and movements.",
        )

        self.transactions_table = self.create_table([
            "Component",
            "Transaction",
            "Change",
            "Previous Quantity",
            "New Quantity",
            "Reason",
            "Timestamp (UTC)",
        ])

        section.add_widget(
            self.transactions_table
        )

        return section

    # ========================================================
    # INVENTORY CARD UPDATES
    # ========================================================

    def update_inventory_cards(
        self,
        summary: dict,
    ) -> None:

        for key, card in self.inventory_cards.items():

            value = summary.get(key, 0)

            if key == "inventory_value":

                value = self.format_currency(value)

            elif key == "availability_percentage":

                value = self.format_percentage(value)

            card.set_value(value)

    # ========================================================
    # DEVICE CARD UPDATES
    # ========================================================

    def update_device_cards(
        self,
        statistics: dict,
    ) -> None:

        for key, card in self.device_cards.items():

            card.set_value(
                statistics.get(key, 0)
            )

    # ========================================================
    # DISCOVERY CARD UPDATES
    # ========================================================

    def update_discovery_cards(
        self,
        statistics: dict,
        latest_session: Optional[dict] = None,
    ) -> None:

        statistics = dict(statistics)

        total_records = statistics.get(
            "total_discovery_records",
            0,
        )

        registered_records = statistics.get(
            "registered_discovery_records",
            0,
        )

        statistics["unregistered_records"] = max(
            0,
            total_records - registered_records,
        )

        for key, card in self.discovery_cards.items():

            card.set_value(
                statistics.get(key, 0)
            )

        last_discovery = statistics.get(
            "last_discovery_time"
        )

        self.last_discovery_label.setText(
            "Last successful discovery: "
            + (
                f"{last_discovery} UTC"
                if last_discovery
                else "Not recorded"
            )
        )

        if latest_session:

            latest_session = self.normalize_record(
                latest_session
            )

            self.latest_session_label.setText(
                f"Latest session: "
                f"#{latest_session.get('id', '—')} | "
                f"{latest_session.get('discovery_type', 'Unknown')} | "
                f"{latest_session.get('status', 'Unknown')} | "
                f"{latest_session.get('devices_found', 0)} observations"
            )

        else:

            self.latest_session_label.setText(
                "Latest session: Not available"
            )

    # ========================================================
    # SYSTEM CARD UPDATES
    # ========================================================

    def update_system_cards(
        self,
        statistics: dict,
    ) -> None:

        values = {
            "total_projects": statistics.get(
                "total_projects",
                0,
            ),
            "sensor_readings": statistics.get(
                "sensor_readings",
                0,
            ),
            "schema_version":
                self.database.get_schema_version(),
            "stock_transactions":
                self.database.get_stock_transaction_count(),
        }

        for key, card in self.system_cards.items():

            card.set_value(
                values.get(key, 0)
            )

    # ========================================================
    # STOCK DISTRIBUTION UPDATES
    # ========================================================

    def update_stock_distribution(
        self,
        summary: dict,
    ) -> None:

        total = summary.get(
            "total_components",
            0,
        )

        healthy = summary.get(
            "healthy_stock",
            0,
        )

        low_stock = summary.get(
            "low_stock_available",
            0,
        )

        out_of_stock = summary.get(
            "out_of_stock",
            0,
        )

        distributions = [
            (
                self.healthy_stock_bar,
                healthy,
            ),
            (
                self.low_stock_bar,
                low_stock,
            ),
            (
                self.out_of_stock_bar,
                out_of_stock,
            ),
        ]

        for progress_bar, count in distributions:

            percentage = (
                count / total * 100
                if total > 0
                else 0.0
            )

            progress_bar.setValue(
                max(0, min(100, round(percentage)))
            )

            progress_bar.setFormat(
                f"{count} components "
                f"({percentage:.1f}%)"
            )

    # ========================================================
    # STOCK ALERT UPDATES
    # ========================================================

    def update_stock_alerts(
        self,
        inventory_data: dict,
    ) -> None:

        low_stock = inventory_data.get(
            "low_stock_components",
            [],
        )

        out_of_stock = inventory_data.get(
            "out_of_stock_components",
            [],
        )

        alerts = {}

        for component in low_stock:

            component = self.normalize_record(
                component
            )

            alerts[component["id"]] = (
                component,
                "Low Stock",
            )

        # Out-of-stock status takes precedence.

        for component in out_of_stock:

            component = self.normalize_record(
                component
            )

            alerts[component["id"]] = (
                component,
                "Out of Stock",
            )

        sorted_alerts = sorted(
            alerts.values(),
            key=lambda item: (
                item[1] != "Out of Stock",
                item[0].get("quantity", 0),
                item[0].get("name", "").casefold(),
            ),
        )

        rows = []

        for component, status in sorted_alerts[:20]:

            rows.append((
                component.get("name", "Unknown"),
                component.get("category", "Unknown"),
                component.get("quantity", 0),
                component.get("minimum_quantity", 0),
                component.get("supplier") or "—",
                status,
            ))

        self.populate_table(
            self.stock_alerts_table,
            rows,
        )

        if alerts:

            self.stock_alerts_label.setText(
                f"Showing {len(rows)} of "
                f"{len(alerts)} stock alerts."
            )

        else:

            self.stock_alerts_label.setText(
                "No components currently require "
                "stock replenishment."
            )

    # ========================================================
    # CATEGORY STATISTICS UPDATES
    # ========================================================

    def update_category_statistics(
        self,
        categories: list,
    ) -> None:

        rows = []

        for category in categories:

            category = self.normalize_record(category)

            rows.append((
                category.get("category", "Unknown"),
                category.get("component_count", 0),
                category.get("total_quantity", 0),
                category.get("low_stock_count", 0),
                category.get("out_of_stock_count", 0),
                self.format_currency(
                    category.get("inventory_value", 0)
                ),
            ))

        self.populate_table(
            self.category_table,
            rows,
        )

    # ========================================================
    # DEVICE TYPE STATISTICS UPDATES
    # ========================================================

    def update_device_type_statistics(
        self,
        device_types: list,
    ) -> None:

        rows = []

        for device_type in device_types:

            device_type = self.normalize_record(
                device_type
            )

            rows.append((
                device_type.get("device_type", "Unknown"),
                device_type.get("device_count", 0),
                device_type.get("online_count", 0),
                device_type.get("offline_count", 0),
                device_type.get("unknown_count", 0),
            ))

        self.populate_table(
            self.device_type_table,
            rows,
        )

    # ========================================================
    # CONNECTION STATISTICS UPDATES
    # ========================================================

    def update_connection_statistics(
        self,
        connection_types: list,
        discovery_methods: list,
    ) -> None:

        connection_rows = []

        for connection in connection_types:

            connection = self.normalize_record(
                connection
            )

            connection_rows.append((
                connection.get(
                    "connection_type",
                    "Unknown",
                ),
                connection.get(
                    "device_count",
                    0,
                ),
            ))

        method_rows = []

        for method in discovery_methods:

            method = self.normalize_record(method)

            method_rows.append((
                method.get(
                    "discovery_method",
                    "Unknown",
                ),
                method.get(
                    "device_count",
                    0,
                ),
            ))

        self.populate_table(
            self.connection_type_table,
            connection_rows,
        )

        self.populate_table(
            self.discovery_method_table,
            method_rows,
        )

    # ========================================================
    # DISCOVERY SESSION UPDATES
    # ========================================================

    def update_recent_discovery_sessions(
        self,
        sessions: list,
    ) -> None:

        rows = []

        for session in sessions[:10]:

            session = self.normalize_record(session)

            rows.append((
                session.get("id", "—"),
                session.get("discovery_type", "Unknown"),
                session.get("interface_name") or "—",
                session.get("status", "Unknown"),
                session.get("devices_found", 0),
                session.get("started_at") or "—",
                session.get("completed_at") or "—",
            ))

        self.populate_table(
            self.discovery_sessions_table,
            rows,
        )

        if rows:

            self.discovery_sessions_label.setText(
                f"Showing {len(rows)} recent discovery sessions."
            )

        else:

            self.discovery_sessions_label.setText(
                "No discovery sessions recorded."
            )

    # ========================================================
    # RECENT DEVICE UPDATES
    # ========================================================

    def update_recent_devices(
        self,
        devices: list,
    ) -> None:

        rows = []

        for device in devices[:10]:

            device = self.normalize_record(device)

            rows.append((
                device.get("name", "Unknown"),
                device.get("device_type", "Unknown"),
                device.get("manufacturer") or "—",
                device.get("connection_type", "Manual"),
                self.format_address(device),
                device.get("discovery_status", "Unknown"),
                device.get("last_discovered") or "—",
            ))

        self.populate_table(
            self.recent_devices_table,
            rows,
        )

    # ========================================================
    # RECENT OBSERVATION UPDATES
    # ========================================================

    def update_recent_observations(
        self,
        observations: list,
    ) -> None:

        rows = []

        for observation in observations[:10]:

            observation = self.normalize_record(
                observation
            )

            confidence = float(
                observation.get(
                    "classification_confidence",
                    0.0,
                ) or 0.0
            )

            registered = (
                observation.get(
                    "registered_device_id"
                ) is not None
            )

            rows.append((
                observation.get("device_name", "Unknown"),
                observation.get("device_type", "Unknown"),
                observation.get("connection_type", "Unknown"),
                self.format_address(observation),
                observation.get("discovery_method", "Unknown"),
                f"{confidence * 100:.1f}%",
                "Yes" if registered else "No",
                observation.get("discovered_at") or "—",
            ))

        self.populate_table(
            self.recent_observations_table,
            rows,
        )

    # ========================================================
    # REORDER RECOMMENDATION UPDATES
    # ========================================================

    def update_reorder_recommendations(
        self,
        recommendations: list,
    ) -> None:

        rows = []

        total_cost = sum(
            recommendation.get("estimated_cost", 0)
            for recommendation in recommendations
        )

        for recommendation in recommendations[:20]:

            rows.append((
                recommendation.get("name", "Unknown"),
                recommendation.get("part_number") or "—",
                recommendation.get("supplier") or "—",
                recommendation.get("current_quantity", 0),
                recommendation.get("minimum_quantity", 0),
                recommendation.get("recommended_quantity", 0),
                self.format_currency(
                    recommendation.get("estimated_cost", 0)
                ),
            ))

        self.populate_table(
            self.reorder_table,
            rows,
        )

        self.reorder_total_label.setText(
            f"Estimated total reorder cost: "
            f"{self.format_currency(total_cost)} | "
            f"Showing {len(rows)} of "
            f"{len(recommendations)} recommendations"
        )

    # ========================================================
    # STOCK TRANSACTION UPDATES
    # ========================================================

    def update_recent_transactions(
        self,
        transactions: list,
    ) -> None:

        components = (
            self.inventory_service.get_all_components()
        )

        component_names = {
            component.id: component.name
            for component in components
        }

        transaction_labels = {
            "IN": "Stock Added",
            "OUT": "Stock Removed",
            "ADJUSTMENT": "Adjustment",
        }

        rows = []

        for transaction in transactions[:10]:

            transaction = self.normalize_record(
                transaction
            )

            component_id = transaction.get(
                "component_id"
            )

            transaction_type = transaction.get(
                "transaction_type",
                "Unknown",
            )

            quantity_change = int(
                transaction.get(
                    "quantity_change",
                    0,
                )
            )

            rows.append((
                component_names.get(
                    component_id,
                    f"Component #{component_id}",
                ),
                transaction_labels.get(
                    transaction_type,
                    transaction_type,
                ),
                f"{quantity_change:+d}",
                transaction.get("previous_quantity", 0),
                transaction.get("new_quantity", 0),
                transaction.get("reason") or "—",
                transaction.get("timestamp") or "—",
            ))

        self.populate_table(
            self.transactions_table,
            rows,
        )

    # ========================================================
    # DASHBOARD DATA RETRIEVAL
    # ========================================================

    def get_inventory_data(self) -> dict:

        return self.inventory_service.get_dashboard_data()

    def get_network_data(self) -> dict:

        if self.discovery_service is not None:

            return self.discovery_service.get_dashboard_data()

        return self.database.get_network_dashboard_data()

    def get_system_data(self) -> dict:

        return self.database.get_dashboard_statistics()

    # ========================================================
    # DASHBOARD REFRESH
    # ========================================================

    @Slot()
    def refresh_dashboard(self, *_args) -> None:

        self.refresh_button.setEnabled(False)

        try:

            inventory_data = self.get_inventory_data()

            network_data = self.get_network_data()

            system_data = self.get_system_data()

            inventory_summary = inventory_data.get(
                "summary",
                {},
            )

            device_statistics = network_data.get(
                "device_statistics",
                {},
            )

            discovery_statistics = network_data.get(
                "discovery_statistics",
                {},
            )

            self.update_inventory_cards(
                inventory_summary
            )

            self.update_device_cards(
                device_statistics
            )

            self.update_discovery_cards(
                discovery_statistics,
                network_data.get("latest_session"),
            )

            self.update_system_cards(
                system_data
            )

            self.update_stock_distribution(
                inventory_summary
            )

            self.update_stock_alerts(
                inventory_data
            )

            self.update_category_statistics(
                inventory_data.get(
                    "category_statistics",
                    [],
                )
            )

            self.update_device_type_statistics(
                network_data.get(
                    "device_types",
                    [],
                )
            )

            self.update_connection_statistics(
                network_data.get(
                    "connection_types",
                    [],
                ),
                network_data.get(
                    "discovery_methods",
                    [],
                ),
            )

            self.update_recent_discovery_sessions(
                network_data.get(
                    "recent_sessions",
                    [],
                )
            )

            self.update_recent_devices(
                network_data.get(
                    "recent_devices",
                    [],
                )
            )

            self.update_recent_observations(
                network_data.get(
                    "recent_records",
                    [],
                )
            )

            self.update_reorder_recommendations(
                inventory_data.get(
                    "reorder_recommendations",
                    [],
                )
            )

            self.update_recent_transactions(
                inventory_data.get(
                    "recent_transactions",
                    [],
                )
            )

            timestamp = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            self.last_updated_label.setText(
                f"Last updated: {timestamp}"
            )

            LOGGER.debug(
                "Dashboard refreshed successfully."
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to refresh dashboard."
            )

            self.last_updated_label.setText(
                "Last refresh failed. Displayed data "
                "may be incomplete or outdated."
            )

            QMessageBox.warning(
                self,
                "Dashboard Error",
                f"Unable to refresh dashboard:\n{error}",
            )

        finally:

            self.refresh_button.setEnabled(True)

    # ========================================================
    # SERVICE CONFIGURATION
    # ========================================================

    def set_discovery_service(
        self,
        discovery_service: DiscoveryService,
    ) -> None:

        self.discovery_service = discovery_service

        self.refresh_dashboard()

    # ========================================================
    # REFRESH ALIASES
    # ========================================================

    def refresh(self) -> None:

        self.refresh_dashboard()

    def refresh_page(self) -> None:

        self.refresh_dashboard()

    # ========================================================
    # NAVIGATION
    # ========================================================

    def navigate_to_components(self) -> None:

        self.navigation_requested.emit("components")

    def navigate_to_devices(self) -> None:

        self.navigation_requested.emit("devices")

    def navigate_to_sensors(self) -> None:

        self.navigation_requested.emit("sensors")

    def navigate_to_projects(self) -> None:

        self.navigation_requested.emit("projects")