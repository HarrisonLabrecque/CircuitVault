"""
CircuitVault - Component Dialog
Version: 0.2.0

Responsibilities:
    - Add and edit electronic components
    - Validate component information
    - Configure minimum stock thresholds
    - Configure unit costs and suppliers
    - Display real-time inventory valuation
    - Display stock availability
    - Select local datasheet files
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Union

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QTextEdit,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QScrollArea,
    QWidget,
)

from models.component import Component


# ============================================================
# COMPONENT DIALOG
# ============================================================

class ComponentDialog(QDialog):
    """Dialog for adding and editing inventory components."""

    DEFAULT_CATEGORIES = (
        "Microcontrollers",
        "Microprocessors",
        "Development Boards",
        "Sensors",
        "Integrated Circuits",
        "Resistors",
        "Capacitors",
        "Inductors",
        "Diodes",
        "Transistors",
        "Motors",
        "Relays",
        "Displays",
        "Power Supplies",
        "Connectors",
        "Switches",
        "Communication Modules",
        "Passive Components",
        "Tools",
        "Other",
    )

    MAX_QUANTITY = 2_147_483_647

    def __init__(
        self,
        component: Optional[Union[Component, dict]] = None,
        parent=None,
        categories: Optional[list[str]] = None,
        suppliers: Optional[list[str]] = None
    ):

        super().__init__(parent)

        if isinstance(component, dict):
            component = Component.from_dict(component)

        self.component = component

        self.edit_mode = component is not None

        self.categories = categories or []

        self.suppliers = suppliers or []

        self.result_component = None

        self.setObjectName("ComponentDialog")

        self.setWindowTitle(
            "Edit Component"
            if self.edit_mode
            else "Add Component"
        )

        self.setMinimumSize(600, 650)

        self.resize(680, 800)

        self.setup_ui()

        self.connect_signals()

        if self.edit_mode:
            self.load_component()

        self.update_inventory_preview()

        self.name_input.setFocus()

    # --------------------------------------------------------
    # User Interface
    # --------------------------------------------------------

    def setup_ui(self) -> None:
        """Construct the component dialog interface."""

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(
            20, 20, 20, 20
        )

        main_layout.setSpacing(15)

        # Dialog heading.

        self.title_label = QLabel(
            "Edit Component"
            if self.edit_mode
            else "Add New Component"
        )

        self.title_label.setObjectName(
            "DialogTitle"
        )

        main_layout.addWidget(
            self.title_label
        )

        self.description_label = QLabel(
            "Manage component information, inventory "
            "quantities, suppliers, and stock thresholds."
        )

        self.description_label.setWordWrap(True)

        self.description_label.setObjectName(
            "DialogDescription"
        )

        main_layout.addWidget(
            self.description_label
        )

        # Scrollable content.

        scroll_area = QScrollArea()

        scroll_area.setWidgetResizable(True)

        scroll_area.setFrameShape(
            QScrollArea.Shape.NoFrame
        )

        content_widget = QWidget()

        content_layout = QVBoxLayout(
            content_widget
        )

        content_layout.setContentsMargins(
            0, 0, 0, 0
        )

        content_layout.setSpacing(15)

        content_layout.addWidget(
            self.create_information_group()
        )

        content_layout.addWidget(
            self.create_inventory_group()
        )

        content_layout.addWidget(
            self.create_supplier_group()
        )

        content_layout.addWidget(
            self.create_documentation_group()
        )

        content_layout.addWidget(
            self.create_preview_group()
        )

        content_layout.addStretch()

        scroll_area.setWidget(
            content_widget
        )

        main_layout.addWidget(
            scroll_area,
            1
        )

        # Dialog buttons.

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        self.save_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Save
        )

        self.save_button.setText(
            "Save Changes"
            if self.edit_mode
            else "Add Component"
        )

        self.save_button.setObjectName(
            "PrimaryButton"
        )

        main_layout.addWidget(
            self.button_box
        )

    # --------------------------------------------------------
    # Component Information
    # --------------------------------------------------------

    def create_information_group(self) -> QGroupBox:
        """Create the general component information section."""

        group = QGroupBox(
            "Component Information"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        self.name_input = QLineEdit()

        self.name_input.setPlaceholderText(
            "Enter component name"
        )

        self.name_input.setMaxLength(200)

        layout.addRow(
            "Component Name *:",
            self.name_input
        )

        # Category selection.

        self.category_input = QComboBox()

        self.category_input.setEditable(True)

        self.category_input.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )

        categories = self.unique_values(
            list(self.DEFAULT_CATEGORIES)
            + self.categories
        )

        self.category_input.addItems(categories)

        self.category_input.setCurrentIndex(-1)

        self.category_input.lineEdit().setPlaceholderText(
            "Select or enter a category"
        )

        self.category_input.lineEdit().setMaxLength(
            100
        )

        layout.addRow(
            "Category *:",
            self.category_input
        )

        # Manufacturer.

        self.manufacturer_input = QLineEdit()

        self.manufacturer_input.setPlaceholderText(
            "Enter manufacturer"
        )

        self.manufacturer_input.setMaxLength(200)

        layout.addRow(
            "Manufacturer:",
            self.manufacturer_input
        )

        # Part number.

        self.part_number_input = QLineEdit()

        self.part_number_input.setPlaceholderText(
            "Enter manufacturer part number"
        )

        self.part_number_input.setMaxLength(150)

        layout.addRow(
            "Part Number:",
            self.part_number_input
        )

        return group

    # --------------------------------------------------------
    # Inventory Information
    # --------------------------------------------------------

    def create_inventory_group(self) -> QGroupBox:
        """Create the inventory management section."""

        group = QGroupBox(
            "Inventory Management"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        # Current quantity.

        self.quantity_input = QSpinBox()

        self.quantity_input.setRange(
            0,
            self.MAX_QUANTITY
        )

        self.quantity_input.setValue(0)

        layout.addRow(
            "Current Quantity:",
            self.quantity_input
        )

        # Minimum stock threshold.

        self.minimum_quantity_input = QSpinBox()

        self.minimum_quantity_input.setRange(
            0,
            self.MAX_QUANTITY
        )

        self.minimum_quantity_input.setValue(0)

        self.minimum_quantity_input.setSpecialValueText(
            "Disabled"
        )

        self.minimum_quantity_input.setToolTip(
            "Generate a low-stock alert when inventory "
            "reaches or falls below this quantity. "
            "Zero disables the alert."
        )

        layout.addRow(
            "Minimum Quantity:",
            self.minimum_quantity_input
        )

        # Unit cost.

        self.unit_cost_input = QDoubleSpinBox()

        self.unit_cost_input.setRange(
            0.0,
            999_999_999.99
        )

        self.unit_cost_input.setDecimals(4)

        self.unit_cost_input.setSingleStep(0.01)

        self.unit_cost_input.setPrefix("$ ")

        self.unit_cost_input.setValue(0.0)

        layout.addRow(
            "Unit Cost:",
            self.unit_cost_input
        )

        # Storage location.

        self.storage_location_input = QLineEdit()

        self.storage_location_input.setPlaceholderText(
            "Example: Drawer A1, Shelf B2"
        )

        self.storage_location_input.setMaxLength(200)

        layout.addRow(
            "Storage Location:",
            self.storage_location_input
        )

        if self.edit_mode:

            notice = QLabel(
                "Changing the current quantity will "
                "generate a stock adjustment record "
                "when the component is saved."
            )

            notice.setWordWrap(True)

            notice.setObjectName(
                "InformationLabel"
            )

            layout.addRow(notice)

        return group

    # --------------------------------------------------------
    # Supplier Information
    # --------------------------------------------------------

    def create_supplier_group(self) -> QGroupBox:
        """Create the supplier information section."""

        group = QGroupBox(
            "Supplier Information"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        self.supplier_input = QComboBox()

        self.supplier_input.setEditable(True)

        self.supplier_input.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )

        self.supplier_input.addItems(
            self.unique_values(self.suppliers)
        )

        self.supplier_input.setCurrentIndex(-1)

        self.supplier_input.lineEdit().setPlaceholderText(
            "Select or enter a supplier"
        )

        self.supplier_input.lineEdit().setMaxLength(
            200
        )

        layout.addRow(
            "Supplier:",
            self.supplier_input
        )

        return group

    # --------------------------------------------------------
    # Documentation
    # --------------------------------------------------------

    def create_documentation_group(self) -> QGroupBox:
        """Create the datasheet and notes section."""

        group = QGroupBox(
            "Documentation"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        # Datasheet.

        datasheet_layout = QHBoxLayout()

        self.datasheet_input = QLineEdit()

        self.datasheet_input.setPlaceholderText(
            "Datasheet URL or local file path"
        )

        self.browse_button = QPushButton(
            "Browse..."
        )

        self.browse_button.setObjectName(
            "SecondaryButton"
        )

        datasheet_layout.addWidget(
            self.datasheet_input,
            1
        )

        datasheet_layout.addWidget(
            self.browse_button
        )

        layout.addRow(
            "Datasheet:",
            datasheet_layout
        )

        # Notes.

        self.notes_input = QTextEdit()

        self.notes_input.setPlaceholderText(
            "Enter technical specifications, project "
            "information, or additional notes..."
        )

        self.notes_input.setAcceptRichText(False)

        self.notes_input.setMinimumHeight(100)

        layout.addRow(
            "Notes:",
            self.notes_input
        )

        return group

    # --------------------------------------------------------
    # Inventory Preview
    # --------------------------------------------------------

    def create_preview_group(self) -> QGroupBox:
        """Create the live inventory valuation section."""

        group = QGroupBox(
            "Inventory Preview"
        )

        group.setObjectName(
            "InventoryPreview"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        self.total_value_label = QLabel(
            "$0.00"
        )

        self.total_value_label.setObjectName(
            "InventoryValue"
        )

        layout.addRow(
            "Total Inventory Value:",
            self.total_value_label
        )

        self.stock_status_label = QLabel(
            "Out of Stock"
        )

        self.stock_status_label.setObjectName(
            "StockStatus"
        )

        layout.addRow(
            "Stock Status:",
            self.stock_status_label
        )

        self.stock_shortage_label = QLabel(
            "0 units"
        )

        layout.addRow(
            "Stock Shortage:",
            self.stock_shortage_label
        )

        self.reorder_cost_label = QLabel(
            "$0.00"
        )

        layout.addRow(
            "Estimated Reorder Cost:",
            self.reorder_cost_label
        )

        return group

    # --------------------------------------------------------
    # Signal Connections
    # --------------------------------------------------------

    def connect_signals(self) -> None:
        """Connect interface signals to their handlers."""

        self.quantity_input.valueChanged.connect(
            self.update_inventory_preview
        )

        self.minimum_quantity_input.valueChanged.connect(
            self.update_inventory_preview
        )

        self.unit_cost_input.valueChanged.connect(
            self.update_inventory_preview
        )

        self.browse_button.clicked.connect(
            self.browse_datasheet
        )

        self.button_box.accepted.connect(
            self.accept
        )

        self.button_box.rejected.connect(
            self.reject
        )

    # --------------------------------------------------------
    # Unique Values
    # --------------------------------------------------------

    @staticmethod
    def unique_values(values: list[str]) -> list[str]:
        """Remove empty and duplicate text values."""

        unique = {}

        for value in values:

            if not isinstance(value, str):
                continue

            value = value.strip()

            if value:

                unique.setdefault(
                    value.casefold(),
                    value
                )

        return sorted(
            unique.values(),
            key=str.casefold
        )

    # --------------------------------------------------------
    # Load Existing Component
    # --------------------------------------------------------

    def load_component(self) -> None:
        """Populate the dialog with existing component data."""

        if self.component is None:
            return

        component = self.component

        self.name_input.setText(
            component.name
        )

        self.category_input.setCurrentText(
            component.category
        )

        self.manufacturer_input.setText(
            component.manufacturer
        )

        self.part_number_input.setText(
            component.part_number
        )

        self.quantity_input.setValue(
            component.quantity
        )

        self.minimum_quantity_input.setValue(
            component.minimum_quantity
        )

        self.unit_cost_input.setValue(
            component.unit_cost
        )

        self.storage_location_input.setText(
            component.storage_location
        )

        self.supplier_input.setCurrentText(
            component.supplier
        )

        self.datasheet_input.setText(
            component.datasheet
        )

        self.notes_input.setPlainText(
            component.notes
        )

    # --------------------------------------------------------
    # Datasheet Browser
    # --------------------------------------------------------

    def browse_datasheet(self) -> None:
        """Select a local component datasheet."""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Component Datasheet",
            "",
            "PDF Documents (*.pdf);;"
            "All Files (*.*)"
        )

        if file_path:

            self.datasheet_input.setText(
                file_path
            )

    # --------------------------------------------------------
    # Inventory Preview Calculations
    # --------------------------------------------------------

    def update_inventory_preview(self, *_args) -> None:
        """Refresh inventory valuation and stock status."""

        quantity = self.quantity_input.value()

        minimum_quantity = (
            self.minimum_quantity_input.value()
        )

        unit_cost = Decimal(
            str(self.unit_cost_input.value())
        )

        total_value = (
            Decimal(quantity) * unit_cost
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        shortage = max(
            0,
            minimum_quantity - quantity
        )

        reorder_cost = (
            Decimal(shortage) * unit_cost
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        self.total_value_label.setText(
            f"${total_value:,.2f}"
        )

        self.stock_shortage_label.setText(
            f"{shortage:,} units"
        )

        self.reorder_cost_label.setText(
            f"${reorder_cost:,.2f}"
        )

        # Determine inventory status.

        if quantity == 0:

            status = "Out of Stock"

            status_property = "out_of_stock"

        elif (
            minimum_quantity > 0
            and quantity <= minimum_quantity
        ):

            status = "Low Stock"

            status_property = "low_stock"

        else:

            status = "In Stock"

            status_property = "in_stock"

        self.stock_status_label.setText(
            status
        )

        self.stock_status_label.setProperty(
            "stockStatus",
            status_property
        )

        # Refresh dynamic stylesheet properties.

        style = self.stock_status_label.style()

        style.unpolish(
            self.stock_status_label
        )

        style.polish(
            self.stock_status_label
        )

        self.stock_status_label.update()

    # --------------------------------------------------------
    # Build Component Model
    # --------------------------------------------------------

    def build_component(self) -> Component:
        """Construct a validated component from dialog inputs."""

        return Component(

            id=(
                self.component.id
                if self.component is not None
                else None
            ),

            name=self.name_input.text().strip(),

            category=(
                self.category_input.currentText().strip()
            ),

            manufacturer=(
                self.manufacturer_input.text().strip()
            ),

            part_number=(
                self.part_number_input.text().strip()
            ),

            quantity=self.quantity_input.value(),

            minimum_quantity=(
                self.minimum_quantity_input.value()
            ),

            unit_cost=self.unit_cost_input.value(),

            storage_location=(
                self.storage_location_input.text().strip()
            ),

            supplier=(
                self.supplier_input.currentText().strip()
            ),

            datasheet=(
                self.datasheet_input.text().strip()
            ),

            notes=(
                self.notes_input.toPlainText().strip()
            ),

            created_at=(
                self.component.created_at
                if self.component is not None
                else None
            ),

            updated_at=(
                self.component.updated_at
                if self.component is not None
                else None
            ),
        )

    # --------------------------------------------------------
    # Input Validation
    # --------------------------------------------------------

    def validate_inputs(self) -> bool:
        """Validate required component fields."""

        if not self.name_input.text().strip():

            QMessageBox.warning(
                self,
                "Validation Error",
                "Component name is required."
            )

            self.name_input.setFocus()

            return False

        if not self.category_input.currentText().strip():

            QMessageBox.warning(
                self,
                "Validation Error",
                "Component category is required."
            )

            self.category_input.setFocus()

            return False

        try:

            self.result_component = (
                self.build_component()
            )

        except (ValueError, TypeError) as error:

            QMessageBox.warning(
                self,
                "Validation Error",
                str(error)
            )

            return False

        return True

    # --------------------------------------------------------
    # Accept Dialog
    # --------------------------------------------------------

    def accept(self) -> None:
        """Validate component data before accepting."""

        if not self.validate_inputs():

            return

        super().accept()

    # --------------------------------------------------------
    # Reject Dialog
    # --------------------------------------------------------

    def reject(self) -> None:
        """Discard unsaved dialog information."""

        self.result_component = None

        super().reject()

    # --------------------------------------------------------
    # Retrieve Component
    # --------------------------------------------------------

    def get_component(self) -> Component:
        """Return the accepted component model."""

        if self.result_component is None:

            raise RuntimeError(
                "No accepted component data is available."
            )

        return self.result_component

    # --------------------------------------------------------
    # Retrieve Component Dictionary
    # --------------------------------------------------------

    def get_data(self) -> dict:
        """Return accepted component data as a dictionary."""

        return self.get_component().to_dict()