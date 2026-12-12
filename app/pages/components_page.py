"""
CircuitVault - Components Page
Version: 0.2.0

Responsibilities:
    - Display component inventory
    - Add, edit, and delete components
    - Advanced searching, filtering, and sorting
    - Display inventory statistics
    - Display low-stock and out-of-stock indicators
    - Manage stock adjustments
    - Display stock transaction history
    - Import and export CSV files
    - Generate CSV templates
    - Handle duplicate components
    - Notify other pages of inventory changes
"""

import logging
from decimal import Decimal

from PySide6.QtCore import (
    Qt,
    Signal,
    QTimer,
)

from PySide6.QtGui import QColor

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QFrame,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QFileDialog,
    QMenu,
)

from models.component import Component
from models.stock_transaction import TransactionType

from services.inventory_service import InventoryService

from services.csv_service import (
    CSVService,
    DuplicatePolicy,
)

from database.component_repository import (
    DuplicateComponentError,
)

from app.dialogs.component_dialog import ComponentDialog

from app.dialogs.stock_adjustment_dialog import (
    StockAdjustmentDialog,
)


LOGGER = logging.getLogger(__name__)


# ============================================================
# INVENTORY STATISTIC CARD
# ============================================================

class InventoryCard(QFrame):
    """Display an individual inventory statistic."""

    def __init__(self, title: str, value: str = "0", parent=None):

        super().__init__(parent)

        self.setObjectName("InventoryCard")

        layout = QVBoxLayout(self)

        layout.setContentsMargins(16, 12, 16, 12)

        layout.setSpacing(6)

        self.title_label = QLabel(title)

        self.title_label.setObjectName("CardTitle")

        self.value_label = QLabel(value)

        self.value_label.setObjectName("CardValue")

        layout.addWidget(self.title_label)

        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        """Update the displayed statistic."""

        self.value_label.setText(str(value))


# ============================================================
# STOCK HISTORY DIALOG
# ============================================================

class StockHistoryDialog(QDialog):
    """Display stock transaction history for a component."""

    HEADERS = [
        "ID",
        "Timestamp",
        "Type",
        "Previous",
        "Change",
        "New Quantity",
        "Reason",
        "Notes",
    ]

    def __init__(
        self,
        component: Component,
        inventory_service: InventoryService,
        csv_service: CSVService,
        parent=None
    ):

        super().__init__(parent)

        self.component = component

        self.inventory_service = inventory_service

        self.csv_service = csv_service

        self.setWindowTitle(
            f"Stock History - {component.name}"
        )

        self.resize(1000, 500)

        self.setup_ui()

        self.refresh_history()

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)

        title = QLabel(
            f"Stock Transaction History - "
            f"{self.component.name}"
        )

        title.setTextFormat(Qt.TextFormat.PlainText)

        title.setObjectName("DialogTitle")

        layout.addWidget(title)

        toolbar = QHBoxLayout()

        self.type_filter = QComboBox()

        self.type_filter.addItem("All Transactions", None)

        self.type_filter.addItem("Stock Added", "IN")

        self.type_filter.addItem("Stock Removed", "OUT")

        self.type_filter.addItem(
            "Manual Adjustments",
            "ADJUSTMENT"
        )

        self.type_filter.currentIndexChanged.connect(
            self.refresh_history
        )

        toolbar.addWidget(QLabel("Transaction Type:"))

        toolbar.addWidget(self.type_filter)

        toolbar.addStretch()

        export_button = QPushButton("Export History")

        export_button.clicked.connect(self.export_history)

        toolbar.addWidget(export_button)

        layout.addLayout(toolbar)

        self.table = QTableWidget()

        self.table.setColumnCount(len(self.HEADERS))

        self.table.setHorizontalHeaderLabels(self.HEADERS)

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setAlternatingRowColors(True)

        self.table.verticalHeader().setVisible(False)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.horizontalHeader().setStretchLastSection(
            True
        )

        layout.addWidget(self.table)

        self.record_count_label = QLabel()

        layout.addWidget(self.record_count_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close
        )

        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    def refresh_history(self, *_args) -> None:

        try:

            transactions = (
                self.inventory_service.get_stock_transactions(
                    component_id=self.component.id,
                    transaction_type=(
                        self.type_filter.currentData()
                    )
                )
            )

            self.table.setRowCount(len(transactions))

            for row, transaction in enumerate(transactions):

                values = [
                    transaction.id,
                    transaction.timestamp,
                    transaction.transaction_label,
                    transaction.previous_quantity,
                    transaction.formatted_quantity_change,
                    transaction.new_quantity,
                    transaction.reason,
                    transaction.notes,
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(
                        "" if value is None else str(value)
                    )

                    if column == 4:

                        color = (
                            "#16a34a"
                            if transaction.quantity_change > 0
                            else "#dc2626"
                        )

                        item.setForeground(QColor(color))

                    self.table.setItem(row, column, item)

            self.record_count_label.setText(
                f"{len(transactions):,} transactions"
            )

        except Exception as error:

            LOGGER.exception("Unable to load stock history.")

            QMessageBox.warning(
                self,
                "Stock History Error",
                str(error)
            )

    def export_history(self) -> None:

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Stock History",
            "stock_history.csv",
            "CSV Files (*.csv)"
        )

        if not file_path:
            return

        try:

            count = self.csv_service.export_stock_transactions(
                file_path=file_path,
                component_id=self.component.id,
                transaction_type=self.type_filter.currentData(),
                overwrite=True
            )

            QMessageBox.information(
                self,
                "Export Complete",
                f"{count:,} transactions exported."
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                "Export Error",
                str(error)
            )


# ============================================================
# CSV IMPORT PREVIEW DIALOG
# ============================================================

class CSVImportPreviewDialog(QDialog):
    """Display CSV validation results before importing."""

    PREVIEW_LIMIT = 500

    def __init__(self, preview, parent=None):

        super().__init__(parent)

        self.preview = preview

        self.setWindowTitle("CSV Import Preview")

        self.resize(900, 600)

        self.setup_ui()

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)

        title = QLabel("Import Component Inventory")

        title.setObjectName("DialogTitle")

        layout.addWidget(title)

        summary = QGridLayout()

        statistics = [
            ("Total Records", self.preview.total_rows),
            ("Valid Records", self.preview.valid_rows),
            ("Invalid Records", self.preview.invalid_rows),
            ("Duplicates", self.preview.duplicate_rows),
        ]

        for index, (label, value) in enumerate(statistics):

            card = InventoryCard(label, str(value))

            summary.addWidget(card, 0, index)

        layout.addLayout(summary)

        form = QFormLayout()

        self.policy_input = QComboBox()

        self.policy_input.addItem(
            "Skip duplicate components",
            DuplicatePolicy.SKIP.value
        )

        self.policy_input.addItem(
            "Replace existing component information",
            DuplicatePolicy.UPDATE.value
        )

        self.policy_input.addItem(
            "Merge imported stock quantities",
            DuplicatePolicy.MERGE.value
        )

        self.policy_input.addItem(
            "Allow separate duplicate records",
            DuplicatePolicy.ALLOW.value
        )

        form.addRow(
            "Duplicate Handling:",
            self.policy_input
        )

        layout.addLayout(form)

        warning = QLabel(
            "Invalid records will be skipped. "
            "The update policy replaces existing fields, "
            "including quantities and optional information. "
            "The merge policy adds imported quantities."
        )

        warning.setWordWrap(True)

        warning.setObjectName("InformationLabel")

        layout.addWidget(warning)

        headers = [
            "CSV Row",
            "Component",
            "Category",
            "Quantity",
            "Status",
            "Details",
        ]

        rows = self.preview.rows[:self.PREVIEW_LIMIT]

        self.table = QTableWidget()

        self.table.setColumnCount(len(headers))

        self.table.setHorizontalHeaderLabels(headers)

        self.table.setRowCount(len(rows))

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setAlternatingRowColors(True)

        self.table.verticalHeader().setVisible(False)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.horizontalHeader().setStretchLastSection(
            True
        )

        for index, row in enumerate(rows):

            component = row.component

            if not row.is_valid:

                status = "Invalid"

                color = "#dc2626"

            elif row.is_duplicate:

                status = "Duplicate"

                color = "#d97706"

            else:

                status = "Valid"

                color = "#16a34a"

            details = "; ".join(row.errors)

            if row.duplicate_id is not None:

                details = (
                    f"Existing component ID: "
                    f"{row.duplicate_id}"
                )

            if row.duplicate_in_file:

                details = (
                    f"{details}; Duplicate in CSV"
                    if details
                    else "Duplicate in CSV"
                )

            values = [
                row.row_number,
                component.name if component else "",
                component.category if component else "",
                component.quantity if component else "",
                status,
                details,
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))

                if column == 4:

                    item.setForeground(QColor(color))

                self.table.setItem(index, column, item)

        layout.addWidget(self.table)

        if self.preview.total_rows > self.PREVIEW_LIMIT:

            layout.addWidget(
                QLabel(
                    f"Showing the first "
                    f"{self.PREVIEW_LIMIT} records. "
                    "All records will be processed."
                )
            )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )

        import_button = buttons.button(
            QDialogButtonBox.StandardButton.Ok
        )

        import_button.setText("Import Components")

        import_button.setObjectName("PrimaryButton")

        import_button.setEnabled(
            self.preview.valid_rows > 0
        )

        buttons.accepted.connect(self.accept)

        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    def get_duplicate_policy(self) -> DuplicatePolicy:

        return DuplicatePolicy(
            self.policy_input.currentData()
        )


# ============================================================
# COMPONENTS PAGE
# ============================================================

class ComponentsPage(QWidget):
    """Primary component inventory management interface."""

    inventory_changed = Signal()

    HEADERS = [
        "ID",
        "Name",
        "Category",
        "Manufacturer",
        "Part Number",
        "Quantity",
        "Minimum",
        "Unit Cost",
        "Total Value",
        "Supplier",
        "Location",
        "Status",
    ]

    SORT_OPTIONS = {
        "Name": "name",
        "Category": "category",
        "Manufacturer": "manufacturer",
        "Part Number": "part_number",
        "Quantity": "quantity",
        "Minimum Quantity": "minimum_quantity",
        "Unit Cost": "unit_cost",
        "Total Value": "total_value",
        "Supplier": "supplier",
        "Storage Location": "storage_location",
        "Date Added": "created_at",
        "Last Updated": "updated_at",
    }

    def __init__(
        self,
        inventory_service: InventoryService,
        csv_service: CSVService,
        parent=None
    ):

        super().__init__(parent)

        self.inventory_service = inventory_service

        self.csv_service = csv_service

        self.components: list[Component] = []

        self.setObjectName("ComponentsPage")

        self.setup_ui()

        self.connect_signals()

        self.refresh_page()

    # --------------------------------------------------------
    # User Interface
    # --------------------------------------------------------

    def setup_ui(self) -> None:

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(20, 20, 20, 20)

        main_layout.setSpacing(15)

        main_layout.addLayout(self.create_header())

        main_layout.addLayout(self.create_statistics())

        main_layout.addWidget(self.create_toolbar())

        main_layout.addWidget(self.create_filters())

        main_layout.addWidget(self.create_table(), 1)

        main_layout.addLayout(self.create_footer())

        self.search_timer = QTimer(self)

        self.search_timer.setSingleShot(True)

        self.search_timer.setInterval(250)

    # --------------------------------------------------------
    # Page Header
    # --------------------------------------------------------

    def create_header(self) -> QVBoxLayout:

        layout = QVBoxLayout()

        title = QLabel("Component Inventory")

        title.setObjectName("PageTitle")

        description = QLabel(
            "Manage electronic components, inventory levels, "
            "suppliers, stock transactions, and CSV records."
        )

        description.setObjectName("PageDescription")

        description.setWordWrap(True)

        layout.addWidget(title)

        layout.addWidget(description)

        return layout

    # --------------------------------------------------------
    # Inventory Statistics
    # --------------------------------------------------------

    def create_statistics(self) -> QGridLayout:

        layout = QGridLayout()

        layout.setSpacing(12)

        self.total_components_card = InventoryCard(
            "Component Records"
        )

        self.total_quantity_card = InventoryCard(
            "Total Inventory Units"
        )

        self.inventory_value_card = InventoryCard(
            "Inventory Value",
            "$0.00"
        )

        self.low_stock_card = InventoryCard(
            "Low Stock"
        )

        self.out_of_stock_card = InventoryCard(
            "Out of Stock"
        )

        self.low_stock_card.setProperty(
            "cardStatus",
            "warning"
        )

        self.out_of_stock_card.setProperty(
            "cardStatus",
            "danger"
        )

        cards = [
            self.total_components_card,
            self.total_quantity_card,
            self.inventory_value_card,
            self.low_stock_card,
            self.out_of_stock_card,
        ]

        for index, card in enumerate(cards):

            layout.addWidget(card, 0, index)

            layout.setColumnStretch(index, 1)

        return layout

    # --------------------------------------------------------
    # Action Toolbar
    # --------------------------------------------------------

    def create_toolbar(self) -> QFrame:

        frame = QFrame()

        frame.setObjectName("InventoryToolbar")

        layout = QHBoxLayout(frame)

        layout.setContentsMargins(10, 10, 10, 10)

        self.add_button = QPushButton("Add Component")

        self.add_button.setObjectName("PrimaryButton")

        self.edit_button = QPushButton("Edit")

        self.delete_button = QPushButton("Delete")

        self.delete_button.setObjectName("DangerButton")

        self.stock_button = QPushButton("Adjust Stock")

        self.history_button = QPushButton("Stock History")

        self.import_button = QPushButton("Import CSV")

        self.export_button = QPushButton("Export")

        self.refresh_button = QPushButton("Refresh")

        layout.addWidget(self.add_button)

        layout.addWidget(self.edit_button)

        layout.addWidget(self.delete_button)

        layout.addWidget(self.stock_button)

        layout.addWidget(self.history_button)

        layout.addStretch()

        layout.addWidget(self.import_button)

        layout.addWidget(self.export_button)

        layout.addWidget(self.refresh_button)

        # Export menu.

        export_menu = QMenu(self.export_button)

        export_menu.addAction(
            "Export All Components",
            self.export_all_components
        )

        export_menu.addAction(
            "Export Filtered Components",
            self.export_filtered_components
        )

        export_menu.addAction(
            "Export Selected Component",
            self.export_selected_component
        )

        export_menu.addSeparator()

        export_menu.addAction(
            "Export Low-Stock Components",
            self.export_low_stock
        )

        export_menu.addAction(
            "Export Out-of-Stock Components",
            self.export_out_of_stock
        )

        export_menu.addAction(
            "Export Reorder Recommendations",
            self.export_reorder_recommendations
        )

        export_menu.addAction(
            "Export Category Statistics",
            self.export_category_statistics
        )

        export_menu.addAction(
            "Export All Stock Transactions",
            self.export_stock_transactions
        )

        export_menu.addSeparator()

        export_menu.addAction(
            "Generate CSV Template",
            self.generate_csv_template
        )

        self.export_button.setMenu(export_menu)

        return frame

    # --------------------------------------------------------
    # Search and Filters
    # --------------------------------------------------------

    def create_filters(self) -> QFrame:

        frame = QFrame()

        frame.setObjectName("InventoryFilters")

        layout = QGridLayout(frame)

        layout.setContentsMargins(12, 12, 12, 12)

        layout.setHorizontalSpacing(12)

        layout.setVerticalSpacing(8)

        self.search_input = QLineEdit()

        self.search_input.setPlaceholderText(
            "Search names, categories, part numbers, "
            "manufacturers, suppliers, or notes..."
        )

        self.search_input.setClearButtonEnabled(True)

        self.category_filter = QComboBox()

        self.manufacturer_filter = QComboBox()

        self.supplier_filter = QComboBox()

        self.location_filter = QComboBox()

        self.stock_filter = QComboBox()

        self.stock_filter.addItems([
            "All",
            "In Stock",
            "Low Stock",
            "Out of Stock",
        ])

        self.sort_input = QComboBox()

        for label, value in self.SORT_OPTIONS.items():

            self.sort_input.addItem(label, value)

        self.sort_direction = QComboBox()

        self.sort_direction.addItem("Ascending", False)

        self.sort_direction.addItem("Descending", True)

        self.clear_filters_button = QPushButton(
            "Clear Filters"
        )

        layout.addWidget(QLabel("Search"), 0, 0)

        layout.addWidget(self.search_input, 1, 0, 1, 3)

        layout.addWidget(QLabel("Stock Status"), 0, 3)

        layout.addWidget(self.stock_filter, 1, 3)

        layout.addWidget(QLabel("Category"), 2, 0)

        layout.addWidget(self.category_filter, 3, 0)

        layout.addWidget(QLabel("Manufacturer"), 2, 1)

        layout.addWidget(self.manufacturer_filter, 3, 1)

        layout.addWidget(QLabel("Supplier"), 2, 2)

        layout.addWidget(self.supplier_filter, 3, 2)

        layout.addWidget(QLabel("Storage Location"), 2, 3)

        layout.addWidget(self.location_filter, 3, 3)

        layout.addWidget(QLabel("Sort By"), 4, 0)

        layout.addWidget(self.sort_input, 5, 0)

        layout.addWidget(QLabel("Sort Direction"), 4, 1)

        layout.addWidget(self.sort_direction, 5, 1)

        layout.addWidget(
            self.clear_filters_button,
            5, 3
        )

        for column in range(4):

            layout.setColumnStretch(column, 1)

        return frame

    # --------------------------------------------------------
    # Component Table
    # --------------------------------------------------------

    def create_table(self) -> QTableWidget:

        self.table = QTableWidget()

        self.table.setObjectName("ComponentsTable")

        self.table.setColumnCount(len(self.HEADERS))

        self.table.setHorizontalHeaderLabels(
            self.HEADERS
        )

        self.table.setAlternatingRowColors(True)

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSortingEnabled(False)

        self.table.verticalHeader().setVisible(False)

        self.table.verticalHeader().setDefaultSectionSize(
            36
        )

        self.table.setColumnHidden(0, True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )

        header.setStretchLastSection(True)

        header.resizeSection(1, 180)

        header.resizeSection(2, 140)

        header.resizeSection(3, 130)

        header.resizeSection(4, 140)

        header.resizeSection(5, 80)

        header.resizeSection(6, 80)

        header.resizeSection(7, 100)

        header.resizeSection(8, 110)

        header.resizeSection(9, 130)

        header.resizeSection(10, 130)

        self.table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )

        return self.table

    # --------------------------------------------------------
    # Page Footer
    # --------------------------------------------------------

    def create_footer(self) -> QHBoxLayout:

        layout = QHBoxLayout()

        self.record_count_label = QLabel(
            "Showing 0 components"
        )

        self.record_count_label.setObjectName(
            "RecordCount"
        )

        self.filtered_value_label = QLabel(
            "Displayed inventory value: $0.00"
        )

        layout.addWidget(self.record_count_label)

        layout.addStretch()

        layout.addWidget(self.filtered_value_label)

        return layout

    # --------------------------------------------------------
    # Signal Connections
    # --------------------------------------------------------

    def connect_signals(self) -> None:

        self.add_button.clicked.connect(
            self.add_component
        )

        self.edit_button.clicked.connect(
            self.edit_component
        )

        self.delete_button.clicked.connect(
            self.delete_component
        )

        self.stock_button.clicked.connect(
            self.adjust_stock
        )

        self.history_button.clicked.connect(
            self.show_stock_history
        )

        self.import_button.clicked.connect(
            self.import_csv
        )

        self.refresh_button.clicked.connect(
            self.refresh_page
        )

        self.search_input.textChanged.connect(
            lambda _text: self.search_timer.start()
        )

        self.search_timer.timeout.connect(
            self.refresh_components
        )

        filters = [
            self.category_filter,
            self.manufacturer_filter,
            self.supplier_filter,
            self.location_filter,
            self.stock_filter,
            self.sort_input,
            self.sort_direction,
        ]

        for widget in filters:

            widget.currentIndexChanged.connect(
                self.refresh_components
            )

        self.clear_filters_button.clicked.connect(
            self.clear_filters
        )

        self.table.itemSelectionChanged.connect(
            self.update_action_buttons
        )

        self.table.cellDoubleClicked.connect(
            lambda _row, _column: self.edit_component()
        )

        self.table.customContextMenuRequested.connect(
            self.show_context_menu
        )

        self.update_action_buttons()

    # --------------------------------------------------------
    # Filter Options
    # --------------------------------------------------------

    @staticmethod
    def populate_filter(
        combo_box: QComboBox,
        values: list[str],
        default_label: str
    ) -> None:

        previous_value = combo_box.currentData()

        previous_state = combo_box.blockSignals(True)

        try:

            combo_box.clear()

            combo_box.addItem(default_label, None)

            for value in values:

                combo_box.addItem(value, value)

            index = combo_box.findData(previous_value)

            combo_box.setCurrentIndex(
                index if index >= 0 else 0
            )

        finally:

            combo_box.blockSignals(previous_state)

    def refresh_filter_options(self) -> None:

        options = self.inventory_service.get_filter_options()

        self.populate_filter(
            self.category_filter,
            options["categories"],
            "All Categories"
        )

        self.populate_filter(
            self.manufacturer_filter,
            options["manufacturers"],
            "All Manufacturers"
        )

        self.populate_filter(
            self.supplier_filter,
            options["suppliers"],
            "All Suppliers"
        )

        self.populate_filter(
            self.location_filter,
            options["storage_locations"],
            "All Locations"
        )

    def get_current_filters(self) -> dict:

        return {
            "search_text": self.search_input.text().strip(),

            "category": self.category_filter.currentData(),

            "manufacturer": (
                self.manufacturer_filter.currentData()
            ),

            "supplier": self.supplier_filter.currentData(),

            "storage_location": (
                self.location_filter.currentData()
            ),

            "stock_status": self.stock_filter.currentText(),

            "sort_by": (
                self.sort_input.currentData() or "name"
            ),

            "descending": bool(
                self.sort_direction.currentData()
            ),
        }

    # --------------------------------------------------------
    # Clear Filters
    # --------------------------------------------------------

    def clear_filters(self) -> None:

        self.search_timer.stop()

        widgets = [
            self.search_input,
            self.category_filter,
            self.manufacturer_filter,
            self.supplier_filter,
            self.location_filter,
            self.stock_filter,
            self.sort_input,
            self.sort_direction,
        ]

        states = [
            widget.blockSignals(True)
            for widget in widgets
        ]

        try:

            self.search_input.clear()

            for widget in widgets[1:]:

                widget.setCurrentIndex(0)

        finally:

            for widget, state in zip(widgets, states):

                widget.blockSignals(state)

        self.refresh_components()

    # --------------------------------------------------------
    # Refresh Page
    # --------------------------------------------------------

    def refresh_page(self, *_args) -> None:

        self.search_timer.stop()

        try:

            self.refresh_filter_options()

            self.refresh_statistics()

            self.refresh_components()

        except Exception as error:

            self.show_error(
                "Inventory Refresh Error",
                error
            )

    # --------------------------------------------------------
    # Refresh Statistics
    # --------------------------------------------------------

    def refresh_statistics(self) -> None:

        summary = (
            self.inventory_service.get_inventory_summary()
        )

        self.total_components_card.set_value(
            f"{summary['total_components']:,}"
        )

        self.total_quantity_card.set_value(
            f"{summary['total_quantity']:,}"
        )

        self.inventory_value_card.set_value(
            f"${summary['inventory_value']:,.2f}"
        )

        self.low_stock_card.set_value(
            f"{summary['low_stock_available']:,}"
        )

        self.out_of_stock_card.set_value(
            f"{summary['out_of_stock']:,}"
        )

    # --------------------------------------------------------
    # Refresh Component Records
    # --------------------------------------------------------

    def refresh_components(self, *_args) -> None:

        selected_id = self.get_selected_component_id()

        try:

            self.components = (
                self.inventory_service.filter_components(
                    **self.get_current_filters()
                )
            )

            self.populate_table(selected_id)

            self.update_footer()

        except Exception as error:

            self.show_error(
                "Inventory Loading Error",
                error
            )

    # --------------------------------------------------------
    # Populate Table
    # --------------------------------------------------------

    def populate_table(
        self,
        selected_id=None
    ) -> None:

        self.table.setUpdatesEnabled(False)

        previous_state = self.table.blockSignals(True)

        selected_row = None

        try:

            self.table.clearContents()

            self.table.clearSelection()

            self.table.setRowCount(
                len(self.components)
            )

            for row, component in enumerate(self.components):

                values = [
                    component.id,
                    component.name,
                    component.category,
                    component.manufacturer,
                    component.part_number,
                    f"{component.quantity:,}",
                    f"{component.minimum_quantity:,}",
                    f"${component.unit_cost:,.4f}",
                    f"${component.total_value:,.2f}",
                    component.supplier,
                    component.storage_location,
                    component.stock_status,
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(
                        "" if value is None else str(value)
                    )

                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        component.id
                    )

                    if column in (5, 6, 7, 8):

                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight
                            | Qt.AlignmentFlag.AlignVCenter
                        )

                    if column == 11:

                        self.apply_stock_color(
                            item,
                            component.stock_status
                        )

                    if column == 5:

                        self.apply_stock_color(
                            item,
                            component.stock_status
                        )

                    self.table.setItem(
                        row,
                        column,
                        item
                    )

                if component.id == selected_id:

                    selected_row = row

            if selected_row is not None:

                self.table.selectRow(selected_row)

        finally:

            self.table.blockSignals(previous_state)

            self.table.setUpdatesEnabled(True)

        self.update_action_buttons()

    # --------------------------------------------------------
    # Stock Status Colors
    # --------------------------------------------------------

    @staticmethod
    def apply_stock_color(
        item: QTableWidgetItem,
        status: str
    ) -> None:

        colors = {
            "In Stock": "#16a34a",
            "Low Stock": "#d97706",
            "Out of Stock": "#dc2626",
        }

        color = colors.get(status)

        if color:

            item.setForeground(QColor(color))

            font = item.font()

            font.setBold(True)

            item.setFont(font)

    # --------------------------------------------------------
    # Footer Statistics
    # --------------------------------------------------------

    def update_footer(self) -> None:

        total_records = (
            self.inventory_service.get_component_count()
        )

        displayed_records = len(self.components)

        displayed_value = sum(
            (
                Decimal(str(component.unit_cost))
                * component.quantity
                for component in self.components
            ),
            Decimal("0.00")
        )

        self.record_count_label.setText(
            f"Showing {displayed_records:,} of "
            f"{total_records:,} components"
        )

        self.filtered_value_label.setText(
            f"Displayed inventory value: "
            f"${displayed_value:,.2f}"
        )

    # --------------------------------------------------------
    # Selected Component
    # --------------------------------------------------------

    def get_selected_component_id(self):

        selection_model = self.table.selectionModel()

        if selection_model is None:
            return None

        selected_rows = selection_model.selectedRows()

        if not selected_rows:
            return None

        row = selected_rows[0].row()

        item = self.table.item(row, 0)

        if item is None:
            return None

        component_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        if component_id is None:
            return None

        return int(component_id)

    def get_selected_component(self):

        component_id = self.get_selected_component_id()

        if component_id is None:
            return None

        return self.inventory_service.get_component(
            component_id
        )

    # --------------------------------------------------------
    # Action Button States
    # --------------------------------------------------------

    def update_action_buttons(self) -> None:

        has_selection = (
            self.get_selected_component_id() is not None
        )

        self.edit_button.setEnabled(has_selection)

        self.delete_button.setEnabled(has_selection)

        self.stock_button.setEnabled(has_selection)

        self.history_button.setEnabled(has_selection)

    # --------------------------------------------------------
    # Inventory Change Notification
    # --------------------------------------------------------

    def notify_inventory_changed(self) -> None:

        self.refresh_page()

        self.inventory_changed.emit()

    # --------------------------------------------------------
    # Add Component
    # --------------------------------------------------------

    def add_component(self) -> None:

        try:

            options = (
                self.inventory_service.get_filter_options()
            )

            dialog = ComponentDialog(
                parent=self,
                categories=options["categories"],
                suppliers=options["suppliers"]
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            component = dialog.get_component()

            try:

                self.inventory_service.add_component(
                    component
                )

            except DuplicateComponentError:

                if not self.confirm_duplicate(component):
                    return

                self.inventory_service.add_component(
                    component,
                    allow_duplicate=True
                )

            self.notify_inventory_changed()

        except Exception as error:

            self.show_error(
                "Add Component Error",
                error
            )

    # --------------------------------------------------------
    # Edit Component
    # --------------------------------------------------------

    def edit_component(self) -> None:

        try:

            component = self.get_selected_component()

            if component is None:
                return

            options = (
                self.inventory_service.get_filter_options()
            )

            dialog = ComponentDialog(
                component=component,
                parent=self,
                categories=options["categories"],
                suppliers=options["suppliers"]
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            updated_component = dialog.get_component()

            current = self.inventory_service.get_component(
                component.id
            )

            if current.to_dict() != component.to_dict():

                QMessageBox.warning(
                    self,
                    "Component Changed",
                    "This component has changed since the "
                    "dialog was opened. Please reopen it."
                )

                self.refresh_page()

                return

            try:

                self.inventory_service.update_component(
                    component.id,
                    updated_component
                )

            except DuplicateComponentError:

                if not self.confirm_duplicate(
                    updated_component
                ):
                    return

                self.inventory_service.update_component(
                    component.id,
                    updated_component,
                    allow_duplicate=True
                )

            self.notify_inventory_changed()

        except Exception as error:

            self.show_error(
                "Edit Component Error",
                error
            )

    # --------------------------------------------------------
    # Duplicate Confirmation
    # --------------------------------------------------------

    def confirm_duplicate(
        self,
        component: Component
    ) -> bool:

        response = QMessageBox.question(
            self,
            "Duplicate Component",
            f"A matching component already exists:\n\n"
            f"{component.name}\n\n"
            "Do you want to save a separate record anyway?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        return response == QMessageBox.StandardButton.Yes

    # --------------------------------------------------------
    # Delete Component
    # --------------------------------------------------------

    def delete_component(self) -> None:

        try:

            component = self.get_selected_component()

            if component is None:
                return

            response = QMessageBox.question(
                self,
                "Delete Component",
                f"Delete '{component.name}'?\n\n"
                "This will also remove its stock transaction "
                "history and associated project assignments.\n\n"
                "This operation cannot be undone.",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if response != QMessageBox.StandardButton.Yes:
                return

            deleted = self.inventory_service.delete_component(
                component.id
            )

            if not deleted:

                QMessageBox.warning(
                    self,
                    "Component Not Found",
                    "The component no longer exists."
                )

            self.notify_inventory_changed()

        except Exception as error:

            self.show_error(
                "Delete Component Error",
                error
            )

    # --------------------------------------------------------
    # Adjust Stock
    # --------------------------------------------------------

    def adjust_stock(
        self,
        transaction_type=TransactionType.IN
    ) -> None:

        # QPushButton.clicked may supply a boolean.

        if isinstance(transaction_type, bool):

            transaction_type = TransactionType.IN

        try:

            component = self.get_selected_component()

            if component is None:
                return

            dialog = StockAdjustmentDialog(
                component=component,
                parent=self,
                transaction_type=transaction_type
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            transaction = dialog.get_transaction()

            current = self.inventory_service.get_component(
                component.id
            )

            if current.quantity != transaction.previous_quantity:

                QMessageBox.warning(
                    self,
                    "Inventory Changed",
                    "The inventory quantity has changed. "
                    "Please reopen the adjustment dialog."
                )

                self.refresh_page()

                return

            if transaction.transaction_type == TransactionType.IN:

                self.inventory_service.add_stock(
                    component_id=component.id,
                    quantity=transaction.absolute_quantity,
                    reason=transaction.reason,
                    notes=transaction.notes
                )

            elif transaction.transaction_type == TransactionType.OUT:

                self.inventory_service.remove_stock(
                    component_id=component.id,
                    quantity=transaction.absolute_quantity,
                    reason=transaction.reason,
                    notes=transaction.notes
                )

            else:

                self.inventory_service.adjust_stock(
                    component_id=component.id,
                    new_quantity=transaction.new_quantity,
                    reason=transaction.reason,
                    notes=transaction.notes
                )

            self.notify_inventory_changed()

        except Exception as error:

            self.show_error(
                "Stock Adjustment Error",
                error
            )

    # --------------------------------------------------------
    # Stock Transaction History
    # --------------------------------------------------------

    def show_stock_history(self) -> None:

        try:

            component = self.get_selected_component()

            if component is None:
                return

            dialog = StockHistoryDialog(
                component=component,
                inventory_service=self.inventory_service,
                csv_service=self.csv_service,
                parent=self
            )

            dialog.exec()

        except Exception as error:

            self.show_error(
                "Stock History Error",
                error
            )

    # --------------------------------------------------------
    # Context Menu
    # --------------------------------------------------------

    def show_context_menu(self, position) -> None:

        index = self.table.indexAt(position)

        if not index.isValid():
            return

        self.table.selectRow(index.row())

        menu = QMenu(self)

        menu.addAction(
            "Edit Component",
            self.edit_component
        )

        menu.addSeparator()

        menu.addAction(
            "Add Stock",
            lambda: self.adjust_stock(TransactionType.IN)
        )

        menu.addAction(
            "Remove Stock",
            lambda: self.adjust_stock(TransactionType.OUT)
        )

        menu.addAction(
            "Manual Adjustment",
            lambda: self.adjust_stock(
                TransactionType.ADJUSTMENT
            )
        )

        menu.addAction(
            "View Stock History",
            self.show_stock_history
        )

        menu.addSeparator()

        menu.addAction(
            "Export Component",
            self.export_selected_component
        )

        menu.addAction(
            "Delete Component",
            self.delete_component
        )

        menu.exec(
            self.table.viewport().mapToGlobal(position)
        )

    # --------------------------------------------------------
    # Import CSV
    # --------------------------------------------------------

    def import_csv(self) -> None:

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Component Inventory",
            "",
            "CSV Files (*.csv)"
        )

        if not file_path:
            return

        try:

            preview = self.csv_service.preview_import(
                file_path
            )

            if preview.total_rows == 0:

                QMessageBox.information(
                    self,
                    "Empty CSV",
                    "The selected CSV contains no records."
                )

                return

            dialog = CSVImportPreviewDialog(
                preview,
                parent=self
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            policy = dialog.get_duplicate_policy()

            result = self.csv_service.import_components(
                file_path,
                duplicate_policy=policy
            )

            self.notify_inventory_changed()

            self.show_import_result(result)

        except Exception as error:

            self.refresh_page()

            self.show_error(
                "CSV Import Error",
                error
            )

    # --------------------------------------------------------
    # Import Results
    # --------------------------------------------------------

    def show_import_result(self, result) -> None:

        message = (
            f"Total records: {result.total_rows:,}\n\n"
            f"Imported: {result.imported:,}\n"
            f"Updated: {result.updated:,}\n"
            f"Merged: {result.merged:,}\n"
            f"Skipped: {result.skipped:,}\n"
            f"Failed: {result.failed:,}"
        )

        if result.failed == 0:

            QMessageBox.information(
                self,
                "CSV Import Complete",
                message
            )

            return

        message_box = QMessageBox(self)

        message_box.setWindowTitle(
            "CSV Import Completed With Errors"
        )

        message_box.setIcon(
            QMessageBox.Icon.Warning
        )

        message_box.setText(message)

        details = "\n".join(
            f"Row {error['row_number']}: "
            f"{error['message']}"
            for error in result.errors
        )

        message_box.setDetailedText(details)

        export_button = message_box.addButton(
            "Export Error Report",
            QMessageBox.ButtonRole.ActionRole
        )

        message_box.addButton(
            QMessageBox.StandardButton.Close
        )

        message_box.exec()

        if message_box.clickedButton() == export_button:

            self.export_csv(
                "import_errors.csv",
                lambda path: (
                    self.csv_service.export_import_errors(
                        path,
                        result,
                        overwrite=True
                    )
                )
            )

    # --------------------------------------------------------
    # Generic CSV Export
    # --------------------------------------------------------

    def export_csv(
        self,
        default_filename: str,
        export_function
    ) -> None:

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export CSV File",
            default_filename,
            "CSV Files (*.csv)"
        )

        if not file_path:
            return

        from pathlib import Path

        path = Path(file_path)

        if path.suffix.lower() != ".csv":

            normalized_path = path.with_suffix(".csv")

            if normalized_path.exists():

                response = QMessageBox.question(
                    self,
                    "Overwrite CSV",
                    f"{normalized_path.name} already exists. "
                    "Replace it?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )

                if response != QMessageBox.StandardButton.Yes:
                    return

            path = normalized_path

        try:

            count = export_function(str(path))

            QMessageBox.information(
                self,
                "Export Complete",
                f"{count:,} records exported successfully.\n\n"
                f"File: {path}"
            )

        except Exception as error:

            self.show_error(
                "CSV Export Error",
                error
            )

    # --------------------------------------------------------
    # Export All Components
    # --------------------------------------------------------

    def export_all_components(self) -> None:

        self.export_csv(
            "component_inventory.csv",
            lambda path: self.csv_service.export_components(
                path,
                overwrite=True
            )
        )

    # --------------------------------------------------------
    # Export Filtered Components
    # --------------------------------------------------------

    def export_filtered_components(self) -> None:

        self.export_csv(
            "filtered_inventory.csv",
            lambda path: self.csv_service.export_components(
                path,
                components=self.components,
                overwrite=True
            )
        )

    # --------------------------------------------------------
    # Export Selected Component
    # --------------------------------------------------------

    def export_selected_component(self) -> None:

        try:

            component = self.get_selected_component()

            if component is None:

                QMessageBox.information(
                    self,
                    "No Component Selected",
                    "Select a component to export."
                )

                return

            self.export_csv(
                "selected_component.csv",
                lambda path: (
                    self.csv_service.export_components(
                        path,
                        components=[component],
                        overwrite=True
                    )
                )
            )

        except Exception as error:

            self.show_error(
                "Component Export Error",
                error
            )

    # --------------------------------------------------------
    # Export Low Stock
    # --------------------------------------------------------

    def export_low_stock(self) -> None:

        self.export_csv(
            "low_stock_components.csv",
            lambda path: (
                self.csv_service.export_low_stock_components(
                    path,
                    overwrite=True
                )
            )
        )

    # --------------------------------------------------------
    # Export Out of Stock
    # --------------------------------------------------------

    def export_out_of_stock(self) -> None:

        self.export_csv(
            "out_of_stock_components.csv",
            lambda path: (
                self.csv_service.export_out_of_stock_components(
                    path,
                    overwrite=True
                )
            )
        )

    # --------------------------------------------------------
    # Export Reorder Recommendations
    # --------------------------------------------------------

    def export_reorder_recommendations(self) -> None:

        self.export_csv(
            "reorder_recommendations.csv",
            lambda path: (
                self.csv_service.export_reorder_recommendations(
                    path,
                    overwrite=True
                )
            )
        )

    # --------------------------------------------------------
    # Export Category Statistics
    # --------------------------------------------------------

    def export_category_statistics(self) -> None:

        self.export_csv(
            "category_statistics.csv",
            lambda path: (
                self.csv_service.export_category_statistics(
                    path,
                    overwrite=True
                )
            )
        )

    # --------------------------------------------------------
    # Export Stock Transactions
    # --------------------------------------------------------

    def export_stock_transactions(self) -> None:

        self.export_csv(
            "stock_transactions.csv",
            lambda path: (
                self.csv_service.export_stock_transactions(
                    path,
                    overwrite=True
                )
            )
        )

    # --------------------------------------------------------
    # Generate CSV Template
    # --------------------------------------------------------

    def generate_csv_template(self) -> None:

        response = QMessageBox.question(
            self,
            "CSV Template",
            "Include example component records?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.No
        )

        if response == QMessageBox.StandardButton.Cancel:
            return

        include_examples = (
            response == QMessageBox.StandardButton.Yes
        )

        self.export_csv(
            "inventory_template.csv",
            lambda path: self.csv_service.generate_template(
                path,
                include_examples=include_examples,
                overwrite=True
            )
        )

    # --------------------------------------------------------
    # Error Handling
    # --------------------------------------------------------

    def show_error(
        self,
        title: str,
        error: Exception
    ) -> None:

        LOGGER.error(
            "%s: %s",
            title,
            error,
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        QMessageBox.warning(
            self,
            title,
            str(error)
        )