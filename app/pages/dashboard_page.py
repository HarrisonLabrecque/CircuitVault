"""
CircuitVault - Dashboard Page
Version: 0.2.0

Responsibilities:
    - Display application overview
    - Display inventory statistics
    - Display inventory valuation
    - Display stock availability
    - Display device and sensor statistics
    - Display low-stock alerts
    - Display out-of-stock components
    - Display category statistics
    - Display reorder recommendations
    - Display recent stock transactions
    - Refresh dashboard information
"""

import logging

from datetime import datetime
from decimal import Decimal

from PySide6.QtCore import Qt, Signal

from PySide6.QtGui import QColor

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QProgressBar,
    QMessageBox,
    QSizePolicy,
)

from database.database import DatabaseManager
from services.inventory_service import InventoryService


LOGGER = logging.getLogger(__name__)


# ============================================================
# DASHBOARD METRIC CARD
# ============================================================

class DashboardCard(QFrame):
    """Reusable dashboard metric card."""

    def __init__(
        self,
        title: str,
        value: str = "0",
        description: str = "",
        status: str = "normal",
        parent=None
    ):

        super().__init__(parent)

        self.setObjectName("DashboardCard")

        self.setProperty("cardStatus", status)

        self.setMinimumHeight(110)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred
        )

        layout = QVBoxLayout(self)

        layout.setContentsMargins(16, 14, 16, 14)

        layout.setSpacing(8)

        self.title_label = QLabel(title)

        self.title_label.setObjectName("CardTitle")

        self.value_label = QLabel(value)

        self.value_label.setObjectName("CardValue")

        self.description_label = QLabel(description)

        self.description_label.setObjectName(
            "CardDescription"
        )

        self.description_label.setWordWrap(True)

        layout.addWidget(self.title_label)

        layout.addWidget(self.value_label)

        layout.addWidget(self.description_label)

        layout.addStretch()

    def set_value(self, value) -> None:
        """Update the displayed metric."""

        self.value_label.setText(str(value))

    def set_description(self, description: str) -> None:
        """Update the metric description."""

        self.description_label.setText(description)

    def set_status(self, status: str) -> None:
        """Update the card's stylesheet status."""

        self.setProperty("cardStatus", status)

        style = self.style()

        style.unpolish(self)

        style.polish(self)

        self.update()


# ============================================================
# DASHBOARD SECTION
# ============================================================

class DashboardSection(QFrame):
    """Reusable container for dashboard sections."""

    def __init__(
        self,
        title: str,
        description: str = "",
        parent=None
    ):

        super().__init__(parent)

        self.setObjectName("DashboardSection")

        self.content_layout = QVBoxLayout(self)

        self.content_layout.setContentsMargins(
            16, 16, 16, 16
        )

        self.content_layout.setSpacing(12)

        self.title_label = QLabel(title)

        self.title_label.setObjectName("SectionTitle")

        self.content_layout.addWidget(
            self.title_label
        )

        if description:

            self.description_label = QLabel(description)

            self.description_label.setWordWrap(True)

            self.description_label.setObjectName(
                "SectionDescription"
            )

            self.content_layout.addWidget(
                self.description_label
            )

    def add_widget(self, widget: QWidget) -> None:
        """Add a widget to the dashboard section."""

        self.content_layout.addWidget(widget)

    def add_layout(self, layout) -> None:
        """Add a layout to the dashboard section."""

        self.content_layout.addLayout(layout)


# ============================================================
# DASHBOARD PAGE
# ============================================================

class DashboardPage(QWidget):
    """CircuitVault application overview and inventory analytics."""

    navigation_requested = Signal(str)

    MAX_ALERT_ROWS = 10

    MAX_TRANSACTION_ROWS = 10

    MAX_REORDER_ROWS = 10

    STOCK_COLORS = {
        "In Stock": "#16a34a",
        "Low Stock": "#d97706",
        "Out of Stock": "#dc2626",
    }

    def __init__(
        self,
        database: DatabaseManager,
        inventory_service: InventoryService,
        parent=None
    ):

        super().__init__(parent)

        self.database = database

        self.inventory_service = inventory_service

        self.setObjectName("DashboardPage")

        self.setup_ui()

        self.connect_signals()

        self.refresh_dashboard()

    # --------------------------------------------------------
    # User Interface
    # --------------------------------------------------------

    def setup_ui(self) -> None:
        """Construct the dashboard interface."""

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(0, 0, 0, 0)

        main_layout.setSpacing(0)

        self.scroll_area = QScrollArea()

        self.scroll_area.setWidgetResizable(True)

        self.scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        content_widget = QWidget()

        content_widget.setObjectName(
            "DashboardContent"
        )

        content_layout = QVBoxLayout(content_widget)

        content_layout.setContentsMargins(
            20, 20, 20, 20
        )

        content_layout.setSpacing(18)

        content_layout.addLayout(
            self.create_header()
        )

        content_layout.addWidget(
            self.create_inventory_overview()
        )

        content_layout.addWidget(
            self.create_device_overview()
        )

        content_layout.addWidget(
            self.create_stock_distribution()
        )

        content_layout.addWidget(
            self.create_stock_alerts()
        )

        content_layout.addWidget(
            self.create_category_statistics()
        )

        content_layout.addWidget(
            self.create_reorder_recommendations()
        )

        content_layout.addWidget(
            self.create_recent_transactions()
        )

        content_layout.addWidget(
            self.create_quick_actions()
        )

        content_layout.addStretch()

        self.scroll_area.setWidget(content_widget)

        main_layout.addWidget(self.scroll_area)

    # --------------------------------------------------------
    # Dashboard Header
    # --------------------------------------------------------

    def create_header(self) -> QVBoxLayout:

        layout = QVBoxLayout()

        header_row = QHBoxLayout()

        title = QLabel("Dashboard")

        title.setObjectName("PageTitle")

        self.refresh_button = QPushButton(
            "Refresh Dashboard"
        )

        self.refresh_button.setObjectName(
            "SecondaryButton"
        )

        header_row.addWidget(title)

        header_row.addStretch()

        header_row.addWidget(self.refresh_button)

        description = QLabel(
            "Monitor your electronic component inventory, "
            "registered devices, sensor records, "
            "and recent inventory activity."
        )

        description.setWordWrap(True)

        description.setObjectName(
            "PageDescription"
        )

        self.last_updated_label = QLabel(
            "Last updated: Not yet refreshed"
        )

        self.last_updated_label.setObjectName(
            "LastUpdatedLabel"
        )

        layout.addLayout(header_row)

        layout.addWidget(description)

        layout.addWidget(self.last_updated_label)

        return layout

    # --------------------------------------------------------
    # Inventory Overview
    # --------------------------------------------------------

    def create_inventory_overview(self) -> DashboardSection:

        section = DashboardSection(
            "Inventory Overview",
            "Current inventory quantities, valuation, "
            "and stock availability."
        )

        grid = QGridLayout()

        grid.setSpacing(12)

        self.total_components_card = DashboardCard(
            "Component Records",
            description="Unique inventory records"
        )

        self.total_quantity_card = DashboardCard(
            "Inventory Units",
            description="Total recorded component quantities"
        )

        self.inventory_value_card = DashboardCard(
            "Inventory Value",
            "$0.00",
            "Estimated value of current stock"
        )

        self.total_categories_card = DashboardCard(
            "Categories",
            description="Registered component categories"
        )

        self.low_stock_card = DashboardCard(
            "Low Stock",
            description="Available components below or at threshold"
        )

        self.out_of_stock_card = DashboardCard(
            "Out of Stock",
            description="Components with zero inventory"
        )

        self.reorder_cost_card = DashboardCard(
            "Replenishment Cost",
            "$0.00",
            "Estimated cost to reach minimum stock"
        )

        self.availability_card = DashboardCard(
            "Stock Availability",
            "0.0%",
            "Percentage of records with available stock"
        )

        cards = [
            self.total_components_card,
            self.total_quantity_card,
            self.inventory_value_card,
            self.total_categories_card,
            self.low_stock_card,
            self.out_of_stock_card,
            self.reorder_cost_card,
            self.availability_card,
        ]

        for index, card in enumerate(cards):

            row = index // 4

            column = index % 4

            grid.addWidget(card, row, column)

        for column in range(4):

            grid.setColumnStretch(column, 1)

        section.add_layout(grid)

        return section

    # --------------------------------------------------------
    # Device and Sensor Overview
    # --------------------------------------------------------

    def create_device_overview(self) -> DashboardSection:

        section = DashboardSection(
            "Devices and Sensors",
            "Registered devices and stored sensor readings."
        )

        grid = QGridLayout()

        grid.setSpacing(12)

        self.known_devices_card = DashboardCard(
            "Registered Devices",
            description="Devices stored in CircuitVault"
        )

        self.online_devices_card = DashboardCard(
            "Online Devices",
            description="Devices marked online"
        )

        self.offline_devices_card = DashboardCard(
            "Offline Devices",
            description="Devices marked offline"
        )

        self.sensor_readings_card = DashboardCard(
            "Sensor Readings",
            description="Stored sensor measurement records"
        )

        cards = [
            self.known_devices_card,
            self.online_devices_card,
            self.offline_devices_card,
            self.sensor_readings_card,
        ]

        for column, card in enumerate(cards):

            grid.addWidget(card, 0, column)

            grid.setColumnStretch(column, 1)

        section.add_layout(grid)

        return section

    # --------------------------------------------------------
    # Stock Distribution
    # --------------------------------------------------------

    def create_stock_distribution(self) -> DashboardSection:

        section = DashboardSection(
            "Stock Distribution",
            "Distribution of component records by stock status."
        )

        self.healthy_stock_label = QLabel(
            "Healthy Stock: 0"
        )

        self.healthy_stock_bar = self.create_progress_bar(
            "healthy"
        )

        self.low_stock_label = QLabel(
            "Low Stock: 0"
        )

        self.low_stock_bar = self.create_progress_bar(
            "warning"
        )

        self.out_of_stock_label = QLabel(
            "Out of Stock: 0"
        )

        self.out_of_stock_bar = self.create_progress_bar(
            "danger"
        )

        section.add_widget(self.healthy_stock_label)

        section.add_widget(self.healthy_stock_bar)

        section.add_widget(self.low_stock_label)

        section.add_widget(self.low_stock_bar)

        section.add_widget(self.out_of_stock_label)

        section.add_widget(self.out_of_stock_bar)

        return section

    @staticmethod
    def create_progress_bar(status: str) -> QProgressBar:

        progress_bar = QProgressBar()

        progress_bar.setObjectName("StockProgressBar")

        progress_bar.setProperty("stockStatus", status)

        progress_bar.setRange(0, 100)

        progress_bar.setValue(0)

        progress_bar.setFormat("%p%")

        progress_bar.setTextVisible(True)

        progress_bar.setMinimumHeight(22)

        return progress_bar

    # --------------------------------------------------------
    # Stock Alerts
    # --------------------------------------------------------

    def create_stock_alerts(self) -> DashboardSection:

        section = DashboardSection(
            "Inventory Alerts",
            "Components that require inventory attention."
        )

        self.alert_summary_label = QLabel(
            "No inventory alerts."
        )

        self.alert_summary_label.setObjectName(
            "InformationLabel"
        )

        section.add_widget(self.alert_summary_label)

        self.alerts_table = self.create_table([
            "Component",
            "Part Number",
            "Quantity",
            "Minimum",
            "Shortage",
            "Status",
        ])

        self.alerts_table.setMinimumHeight(260)

        section.add_widget(self.alerts_table)

        self.alert_count_label = QLabel()

        section.add_widget(self.alert_count_label)

        self.view_inventory_button = QPushButton(
            "View Component Inventory"
        )

        section.add_widget(self.view_inventory_button)

        return section

    # --------------------------------------------------------
    # Category Statistics
    # --------------------------------------------------------

    def create_category_statistics(self) -> DashboardSection:

        section = DashboardSection(
            "Inventory by Category",
            "Component quantities and estimated inventory "
            "values grouped by category."
        )

        self.category_table = self.create_table([
            "Category",
            "Records",
            "Total Units",
            "Low-Stock Alerts",
            "Out of Stock",
            "Inventory Value",
        ])

        self.category_table.setMinimumHeight(260)

        section.add_widget(self.category_table)

        self.category_summary_label = QLabel()

        section.add_widget(self.category_summary_label)

        return section

    # --------------------------------------------------------
    # Reorder Recommendations
    # --------------------------------------------------------

    def create_reorder_recommendations(
        self
    ) -> DashboardSection:

        section = DashboardSection(
            "Reorder Recommendations",
            "Suggested replenishment quantities based on "
            "configured minimum stock thresholds."
        )

        self.reorder_table = self.create_table([
            "Component",
            "Supplier",
            "Current",
            "Minimum",
            "Reorder Quantity",
            "Estimated Cost",
        ])

        self.reorder_table.setMinimumHeight(260)

        section.add_widget(self.reorder_table)

        self.reorder_summary_label = QLabel(
            "Estimated replenishment cost: $0.00"
        )

        self.reorder_summary_label.setObjectName(
            "InventoryValue"
        )

        section.add_widget(self.reorder_summary_label)

        return section

    # --------------------------------------------------------
    # Recent Stock Transactions
    # --------------------------------------------------------

    def create_recent_transactions(
        self
    ) -> DashboardSection:

        section = DashboardSection(
            "Recent Stock Transactions",
            "The latest recorded inventory changes."
        )

        self.transactions_table = self.create_table([
            "Timestamp (UTC)",
            "Component",
            "Transaction",
            "Previous",
            "Change",
            "New Quantity",
            "Reason",
        ])

        self.transactions_table.setMinimumHeight(300)

        section.add_widget(self.transactions_table)

        self.transaction_summary_label = QLabel()

        section.add_widget(
            self.transaction_summary_label
        )

        return section

    # --------------------------------------------------------
    # Quick Actions
    # --------------------------------------------------------

    def create_quick_actions(self) -> DashboardSection:

        section = DashboardSection(
            "Quick Actions",
            "Navigate to frequently used application sections."
        )

        layout = QGridLayout()

        layout.setSpacing(10)

        self.components_button = QPushButton(
            "Component Inventory"
        )

        self.devices_button = QPushButton(
            "Registered Devices"
        )

        self.sensors_button = QPushButton(
            "Sensor Readings"
        )

        self.projects_button = QPushButton(
            "Projects"
        )

        self.components_button.setObjectName(
            "PrimaryButton"
        )

        layout.addWidget(
            self.components_button, 0, 0
        )

        layout.addWidget(
            self.devices_button, 0, 1
        )

        layout.addWidget(
            self.sensors_button, 1, 0
        )

        layout.addWidget(
            self.projects_button, 1, 1
        )

        layout.setColumnStretch(0, 1)

        layout.setColumnStretch(1, 1)

        section.add_layout(layout)

        return section

    # --------------------------------------------------------
    # Generic Table
    # --------------------------------------------------------

    @staticmethod
    def create_table(headers: list[str]) -> QTableWidget:

        table = QTableWidget()

        table.setObjectName("DashboardTable")

        table.setColumnCount(len(headers))

        table.setHorizontalHeaderLabels(headers)

        table.setAlternatingRowColors(True)

        table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        table.setSortingEnabled(False)

        table.verticalHeader().setVisible(False)

        table.verticalHeader().setDefaultSectionSize(34)

        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        table.horizontalHeader().setStretchLastSection(
            True
        )

        return table

    # --------------------------------------------------------
    # Signal Connections
    # --------------------------------------------------------

    def connect_signals(self) -> None:

        self.refresh_button.clicked.connect(
            self.refresh_dashboard
        )

        self.components_button.clicked.connect(
            lambda: self.navigation_requested.emit(
                "components"
            )
        )

        self.view_inventory_button.clicked.connect(
            lambda: self.navigation_requested.emit(
                "components"
            )
        )

        self.devices_button.clicked.connect(
            lambda: self.navigation_requested.emit(
                "devices"
            )
        )

        self.sensors_button.clicked.connect(
            lambda: self.navigation_requested.emit(
                "sensors"
            )
        )

        self.projects_button.clicked.connect(
            lambda: self.navigation_requested.emit(
                "projects"
            )
        )

    # --------------------------------------------------------
    # Refresh Dashboard
    # --------------------------------------------------------

    def refresh_dashboard(self, *_args) -> None:
        """Refresh all dashboard sections."""

        self.refresh_button.setEnabled(False)

        try:

            dashboard_data = (
                self.inventory_service.get_dashboard_data()
            )

            device_statistics = (
                self.database.get_dashboard_statistics()
            )

            summary = dashboard_data["summary"]

            recommendations = (
                dashboard_data["reorder_recommendations"]
            )

            total_reorder_cost = sum(
                (
                    Decimal(str(item["estimated_cost"]))
                    for item in recommendations
                ),
                Decimal("0.00")
            )

            self.update_inventory_overview(
                summary,
                total_reorder_cost
            )

            self.update_device_overview(
                device_statistics
            )

            self.update_stock_distribution(
                summary
            )

            self.update_stock_alerts(
                dashboard_data["low_stock_components"],
                dashboard_data["out_of_stock_components"]
            )

            self.update_category_statistics(
                dashboard_data["category_statistics"]
            )

            self.update_reorder_recommendations(
                recommendations,
                total_reorder_cost
            )

            self.update_recent_transactions(
                dashboard_data["recent_transactions"]
            )

            self.last_updated_label.setText(
                "Last updated: "
                + datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

            LOGGER.info(
                "Dashboard refreshed successfully."
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to refresh dashboard."
            )

            self.last_updated_label.setText(
                "Dashboard refresh failed. "
                "Some displayed information may be outdated."
            )

            QMessageBox.warning(
                self,
                "Dashboard Error",
                str(error)
            )

        finally:

            self.refresh_button.setEnabled(True)

    # --------------------------------------------------------
    # Inventory Overview Update
    # --------------------------------------------------------

    def update_inventory_overview(
        self,
        summary: dict,
        total_reorder_cost: Decimal
    ) -> None:

        total_components = summary["total_components"]

        low_stock = summary["low_stock_available"]

        out_of_stock = summary["out_of_stock"]

        self.total_components_card.set_value(
            f"{total_components:,}"
        )

        self.total_quantity_card.set_value(
            f"{summary['total_quantity']:,}"
        )

        self.inventory_value_card.set_value(
            f"${summary['inventory_value']:,.2f}"
        )

        self.total_categories_card.set_value(
            f"{summary['total_categories']:,}"
        )

        self.low_stock_card.set_value(
            f"{low_stock:,}"
        )

        self.low_stock_card.set_status(
            "warning" if low_stock > 0 else "normal"
        )

        self.out_of_stock_card.set_value(
            f"{out_of_stock:,}"
        )

        self.out_of_stock_card.set_status(
            "danger" if out_of_stock > 0 else "normal"
        )

        self.reorder_cost_card.set_value(
            f"${total_reorder_cost:,.2f}"
        )

        availability = summary[
            "availability_percentage"
        ]

        if total_components == 0:

            self.availability_card.set_value("N/A")

            self.availability_card.set_status("normal")

        else:

            self.availability_card.set_value(
                f"{availability:.1f}%"
            )

            self.availability_card.set_status(
                "success"
                if availability == 100
                else "warning"
            )

    # --------------------------------------------------------
    # Device Overview Update
    # --------------------------------------------------------

    def update_device_overview(
        self,
        statistics: dict
    ) -> None:

        known_devices = int(
            statistics.get("known_devices", 0)
        )

        online_devices = int(
            statistics.get("online_devices", 0)
        )

        offline_devices = max(
            0,
            known_devices - online_devices
        )

        sensor_readings = int(
            statistics.get("sensor_readings", 0)
        )

        self.known_devices_card.set_value(
            f"{known_devices:,}"
        )

        self.online_devices_card.set_value(
            f"{online_devices:,}"
        )

        self.online_devices_card.set_status(
            "success"
            if online_devices > 0
            else "normal"
        )

        self.offline_devices_card.set_value(
            f"{offline_devices:,}"
        )

        self.sensor_readings_card.set_value(
            f"{sensor_readings:,}"
        )

    # --------------------------------------------------------
    # Stock Distribution Update
    # --------------------------------------------------------

    def update_stock_distribution(
        self,
        summary: dict
    ) -> None:

        total = summary["total_components"]

        healthy = summary["healthy_stock"]

        low_stock = summary["low_stock_available"]

        out_of_stock = summary["out_of_stock"]

        self.update_stock_progress(
            self.healthy_stock_label,
            self.healthy_stock_bar,
            "Healthy Stock",
            healthy,
            total
        )

        self.update_stock_progress(
            self.low_stock_label,
            self.low_stock_bar,
            "Low Stock",
            low_stock,
            total
        )

        self.update_stock_progress(
            self.out_of_stock_label,
            self.out_of_stock_bar,
            "Out of Stock",
            out_of_stock,
            total
        )

    @staticmethod
    def update_stock_progress(
        label: QLabel,
        progress_bar: QProgressBar,
        title: str,
        count: int,
        total: int
    ) -> None:

        percentage = (
            count / total * 100
            if total > 0
            else 0.0
        )

        label.setText(
            f"{title}: {count:,} of {total:,} records"
        )

        progress_bar.setValue(
            round(percentage)
        )

        progress_bar.setFormat(
            f"{percentage:.1f}%"
        )

    # --------------------------------------------------------
    # Stock Alerts Update
    # --------------------------------------------------------

    def update_stock_alerts(
        self,
        low_stock_components: list[dict],
        out_of_stock_components: list[dict]
    ) -> None:

        # Combine alert lists without duplicating components
        # that are both out of stock and below their threshold.

        alerts = {}

        for component in (
            low_stock_components
            + out_of_stock_components
        ):

            alerts[component["id"]] = component

        components = sorted(
            alerts.values(),
            key=lambda component: (
                component["quantity"] != 0,
                -max(
                    0,
                    component["minimum_quantity"]
                    - component["quantity"]
                ),
                component["name"].casefold()
            )
        )

        displayed = components[:self.MAX_ALERT_ROWS]

        rows = []

        for component in displayed:

            quantity = component["quantity"]

            minimum = component["minimum_quantity"]

            shortage = max(0, minimum - quantity)

            status = (
                "Out of Stock"
                if quantity == 0
                else "Low Stock"
            )

            rows.append([
                component["name"],
                component["part_number"],
                f"{quantity:,}",
                f"{minimum:,}",
                f"{shortage:,}",
                status,
            ])

        self.populate_table(
            self.alerts_table,
            rows,
            status_column=5,
            numeric_columns=(2, 3, 4)
        )

        total_alerts = len(components)

        if total_alerts == 0:

            self.alert_summary_label.setText(
                "No inventory alerts. "
                "All component records are within "
                "their configured stock requirements."
            )

        else:

            self.alert_summary_label.setText(
                f"{total_alerts:,} component records "
                "require inventory attention."
            )

        self.alert_count_label.setText(
            f"Showing {len(displayed):,} "
            f"of {total_alerts:,} alerts"
        )

    # --------------------------------------------------------
    # Category Statistics Update
    # --------------------------------------------------------

    def update_category_statistics(
        self,
        statistics: list[dict]
    ) -> None:

        statistics = sorted(
            statistics,
            key=lambda item: (
                -Decimal(str(item["inventory_value"])),
                item["category"].casefold()
            )
        )

        rows = []

        for item in statistics:

            rows.append([
                item["category"],
                f"{item['component_count']:,}",
                f"{item['total_quantity']:,}",
                f"{item['low_stock_count']:,}",
                f"{item['out_of_stock_count']:,}",
                f"${item['inventory_value']:,.2f}",
            ])

        self.populate_table(
            self.category_table,
            rows,
            numeric_columns=(1, 2, 3, 4, 5)
        )

        self.category_summary_label.setText(
            f"{len(statistics):,} inventory categories. "
            "Low-stock alerts may include out-of-stock "
            "components with enabled thresholds."
        )

    # --------------------------------------------------------
    # Reorder Recommendations Update
    # --------------------------------------------------------

    def update_reorder_recommendations(
        self,
        recommendations: list[dict],
        total_cost: Decimal
    ) -> None:

        displayed = recommendations[
            :self.MAX_REORDER_ROWS
        ]

        rows = []

        for item in displayed:

            rows.append([
                item["name"],
                item["supplier"] or "Not specified",
                f"{item['current_quantity']:,}",
                f"{item['minimum_quantity']:,}",
                f"{item['recommended_quantity']:,}",
                f"${item['estimated_cost']:,.2f}",
            ])

        self.populate_table(
            self.reorder_table,
            rows,
            numeric_columns=(2, 3, 4, 5)
        )

        total_units = sum(
            item["recommended_quantity"]
            for item in recommendations
        )

        self.reorder_summary_label.setText(
            f"Showing {len(displayed):,} of "
            f"{len(recommendations):,} recommendations"
            f" | Total units needed: {total_units:,}"
            f" | Estimated cost: ${total_cost:,.2f}"
        )

        self.reorder_summary_label.setWordWrap(True)

    # --------------------------------------------------------
    # Recent Transactions Update
    # --------------------------------------------------------

    def update_recent_transactions(
        self,
        transactions: list[dict]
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

        displayed = transactions[
            :self.MAX_TRANSACTION_ROWS
        ]

        rows = []

        changes = []

        for transaction in displayed:

            component_id = transaction["component_id"]

            transaction_type = transaction[
                "transaction_type"
            ]

            change = transaction["quantity_change"]

            changes.append(change)

            rows.append([
                transaction["timestamp"],

                component_names.get(
                    component_id,
                    f"Component #{component_id}"
                ),

                transaction_labels.get(
                    transaction_type,
                    transaction_type
                ),

                f"{transaction['previous_quantity']:,}",

                f"{change:+,}",

                f"{transaction['new_quantity']:,}",

                transaction["reason"] or "",
            ])

        self.populate_table(
            self.transactions_table,
            rows,
            numeric_columns=(3, 4, 5)
        )

        for row, change in enumerate(changes):

            item = self.transactions_table.item(
                row, 4
            )

            if item is not None:

                color = (
                    "#16a34a"
                    if change > 0
                    else "#dc2626"
                )

                item.setForeground(
                    QColor(color)
                )

        self.transaction_summary_label.setText(
            f"Showing {len(displayed):,} "
            "most recent stock transactions"
        )

    # --------------------------------------------------------
    # Generic Table Population
    # --------------------------------------------------------

    def populate_table(
        self,
        table: QTableWidget,
        rows: list,
        status_column=None,
        numeric_columns=()
    ) -> None:

        table.setUpdatesEnabled(False)

        previous_state = table.blockSignals(True)

        try:

            table.clearContents()

            table.setRowCount(len(rows))

            for row_index, values in enumerate(rows):

                for column_index, value in enumerate(values):

                    item = QTableWidgetItem(
                        "" if value is None else str(value)
                    )

                    if column_index in numeric_columns:

                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight
                            | Qt.AlignmentFlag.AlignVCenter
                        )

                    if column_index == status_column:

                        color = self.STOCK_COLORS.get(
                            str(value)
                        )

                        if color:

                            item.setForeground(
                                QColor(color)
                            )

                            font = item.font()

                            font.setBold(True)

                            item.setFont(font)

                    table.setItem(
                        row_index,
                        column_index,
                        item
                    )

        finally:

            table.blockSignals(previous_state)

            table.setUpdatesEnabled(True)

    # --------------------------------------------------------
    # Compatibility Refresh Method
    # --------------------------------------------------------

    def refresh(self) -> None:
        """Provide a general page refresh interface."""

        self.refresh_dashboard()