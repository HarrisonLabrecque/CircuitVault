"""
CircuitVault - Stock Adjustment Dialog
Version: 0.2.0

Responsibilities:
    - Add inventory stock
    - Remove inventory stock
    - Perform manual stock adjustments
    - Validate stock quantities
    - Record transaction reasons and notes
    - Preview resulting inventory quantities
    - Preview inventory valuation
    - Prevent negative inventory quantities
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Union

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QFormLayout,
    QGroupBox,
    QLabel,
    QComboBox,
    QSpinBox,
    QTextEdit,
    QMessageBox,
)

from models.component import Component

from models.stock_transaction import (
    StockTransaction,
    TransactionType,
)


# ============================================================
# STOCK ADJUSTMENT DIALOG
# ============================================================

class StockAdjustmentDialog(QDialog):
    """Manage stock adjustment information."""

    MAX_QUANTITY = 2_147_483_647

    TRANSACTION_REASONS = {
        TransactionType.IN: [
            "New shipment received",
            "Component purchase",
            "Returned from project",
            "Inventory transfer",
            "Other",
        ],

        TransactionType.OUT: [
            "Project usage",
            "Component damaged",
            "Component lost",
            "Inventory transfer",
            "Other",
        ],

        TransactionType.ADJUSTMENT: [
            "Physical inventory correction",
            "Inventory audit",
            "Incorrect quantity",
            "Database correction",
            "Other",
        ],
    }

    def __init__(
        self,
        component: Union[Component, dict],
        parent=None,
        transaction_type: TransactionType = TransactionType.IN
    ):

        super().__init__(parent)

        if isinstance(component, dict):
            component = Component.from_dict(component)

        if not isinstance(component, Component):
            raise TypeError(
                "Expected a Component object or dictionary."
            )

        if component.id is None:
            raise ValueError(
                "The component must exist in the database."
            )

        component.validate()

        if component.quantity > self.MAX_QUANTITY:
            raise ValueError(
                "Component quantity exceeds the supported range."
            )

        self.component = component

        self.initial_transaction_type = TransactionType(
            transaction_type
        )

        self.result_transaction: Optional[
            StockTransaction
        ] = None

        self.setObjectName(
            "StockAdjustmentDialog"
        )

        self.setWindowTitle(
            "Stock Adjustment"
        )

        self.setMinimumSize(540, 580)

        self.resize(600, 680)

        self.setup_ui()

        self.connect_signals()

        self.load_component_information()

        self.set_initial_transaction_type()

        self.update_transaction_type()

    # --------------------------------------------------------
    # User Interface
    # --------------------------------------------------------

    def setup_ui(self) -> None:
        """Construct the stock adjustment interface."""

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(
            20, 20, 20, 20
        )

        main_layout.setSpacing(15)

        self.title_label = QLabel(
            "Inventory Stock Adjustment"
        )

        self.title_label.setObjectName(
            "DialogTitle"
        )

        main_layout.addWidget(
            self.title_label
        )

        self.description_label = QLabel(
            "Add, remove, or correct inventory quantities. "
            "Every saved change will be recorded in "
            "the stock transaction history."
        )

        self.description_label.setWordWrap(True)

        self.description_label.setObjectName(
            "DialogDescription"
        )

        main_layout.addWidget(
            self.description_label
        )

        main_layout.addWidget(
            self.create_component_group()
        )

        main_layout.addWidget(
            self.create_transaction_group()
        )

        main_layout.addWidget(
            self.create_preview_group()
        )

        main_layout.addStretch()

        # Dialog buttons.

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        self.save_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Save
        )

        self.save_button.setText(
            "Confirm Adjustment"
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

    def create_component_group(self) -> QGroupBox:
        """Display the selected component information."""

        group = QGroupBox(
            "Component Information"
        )

        layout = QFormLayout(group)

        layout.setSpacing(10)

        self.component_name_label = QLabel()

        self.component_name_label.setWordWrap(True)

        self.category_label = QLabel()

        self.part_number_label = QLabel()

        self.current_quantity_label = QLabel()

        self.minimum_quantity_label = QLabel()

        self.unit_cost_label = QLabel()

        layout.addRow(
            "Component:",
            self.component_name_label
        )

        layout.addRow(
            "Category:",
            self.category_label
        )

        layout.addRow(
            "Part Number:",
            self.part_number_label
        )

        layout.addRow(
            "Current Quantity:",
            self.current_quantity_label
        )

        layout.addRow(
            "Minimum Quantity:",
            self.minimum_quantity_label
        )

        layout.addRow(
            "Unit Cost:",
            self.unit_cost_label
        )

        return group

    # --------------------------------------------------------
    # Transaction Information
    # --------------------------------------------------------

    def create_transaction_group(self) -> QGroupBox:
        """Create the stock transaction input section."""

        group = QGroupBox(
            "Transaction Information"
        )

        layout = QFormLayout(group)

        layout.setSpacing(12)

        # Transaction type.

        self.transaction_type_input = QComboBox()

        self.transaction_type_input.addItem(
            "Add Stock",
            TransactionType.IN.value
        )

        self.transaction_type_input.addItem(
            "Remove Stock",
            TransactionType.OUT.value
        )

        self.transaction_type_input.addItem(
            "Manual Adjustment",
            TransactionType.ADJUSTMENT.value
        )

        layout.addRow(
            "Transaction Type:",
            self.transaction_type_input
        )

        # Quantity.

        self.quantity_label = QLabel(
            "Quantity:"
        )

        self.quantity_input = QSpinBox()

        self.quantity_input.setRange(
            0,
            self.MAX_QUANTITY
        )

        self.quantity_input.setValue(1)

        layout.addRow(
            self.quantity_label,
            self.quantity_input
        )

        # Transaction reason.

        self.reason_input = QComboBox()

        self.reason_input.setEditable(True)

        self.reason_input.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )

        self.reason_input.lineEdit().setMaxLength(
            200
        )

        layout.addRow(
            "Reason *:",
            self.reason_input
        )

        # Additional notes.

        self.notes_input = QTextEdit()

        self.notes_input.setAcceptRichText(False)

        self.notes_input.setPlaceholderText(
            "Enter additional transaction information..."
        )

        self.notes_input.setMinimumHeight(80)

        layout.addRow(
            "Notes:",
            self.notes_input
        )

        return group

    # --------------------------------------------------------
    # Transaction Preview
    # --------------------------------------------------------

    def create_preview_group(self) -> QGroupBox:
        """Create the resulting inventory preview."""

        group = QGroupBox(
            "Transaction Preview"
        )

        group.setObjectName(
            "InventoryPreview"
        )

        layout = QFormLayout(group)

        layout.setSpacing(10)

        self.previous_quantity_label = QLabel(
            "0 units"
        )

        self.quantity_change_label = QLabel(
            "0 units"
        )

        self.new_quantity_label = QLabel(
            "0 units"
        )

        self.new_quantity_label.setObjectName(
            "InventoryQuantity"
        )

        self.inventory_value_label = QLabel(
            "$0.00"
        )

        self.inventory_value_label.setObjectName(
            "InventoryValue"
        )

        self.value_change_label = QLabel(
            "$0.00"
        )

        self.stock_status_label = QLabel()

        self.stock_status_label.setObjectName(
            "StockStatus"
        )

        self.stock_shortage_label = QLabel(
            "0 units"
        )

        self.warning_label = QLabel()

        self.warning_label.setWordWrap(True)

        self.warning_label.setObjectName(
            "WarningLabel"
        )

        self.warning_label.hide()

        layout.addRow(
            "Previous Quantity:",
            self.previous_quantity_label
        )

        layout.addRow(
            "Quantity Change:",
            self.quantity_change_label
        )

        layout.addRow(
            "New Quantity:",
            self.new_quantity_label
        )

        layout.addRow(
            "New Inventory Value:",
            self.inventory_value_label
        )

        layout.addRow(
            "Inventory Value Change:",
            self.value_change_label
        )

        layout.addRow(
            "Stock Status:",
            self.stock_status_label
        )

        layout.addRow(
            "Stock Shortage:",
            self.stock_shortage_label
        )

        layout.addRow(
            self.warning_label
        )

        return group

    # --------------------------------------------------------
    # Signal Connections
    # --------------------------------------------------------

    def connect_signals(self) -> None:
        """Connect interface signals."""

        self.transaction_type_input.currentIndexChanged.connect(
            self.update_transaction_type
        )

        self.quantity_input.valueChanged.connect(
            self.update_preview
        )

        self.reason_input.currentTextChanged.connect(
            self.update_preview
        )

        self.button_box.accepted.connect(
            self.accept
        )

        self.button_box.rejected.connect(
            self.reject
        )

    # --------------------------------------------------------
    # Load Component Information
    # --------------------------------------------------------

    def load_component_information(self) -> None:
        """Populate component information labels."""

        component = self.component

        self.component_name_label.setText(
            component.name
        )

        self.category_label.setText(
            component.category
        )

        self.part_number_label.setText(
            component.part_number or "Not specified"
        )

        self.current_quantity_label.setText(
            f"{component.quantity:,} units"
        )

        minimum = component.minimum_quantity

        self.minimum_quantity_label.setText(
            f"{minimum:,} units"
            if minimum > 0
            else "Disabled"
        )

        self.unit_cost_label.setText(
            f"${component.unit_cost:,.4f}"
        )

    # --------------------------------------------------------
    # Transaction Type
    # --------------------------------------------------------

    def get_transaction_type(self) -> TransactionType:
        """Return the selected transaction type."""

        return TransactionType(
            self.transaction_type_input.currentData()
        )

    def set_initial_transaction_type(self) -> None:
        """Select the requested initial transaction type."""

        index = self.transaction_type_input.findData(
            self.initial_transaction_type.value
        )

        if index >= 0:

            self.transaction_type_input.setCurrentIndex(
                index
            )

    # --------------------------------------------------------
    # Update Transaction Type
    # --------------------------------------------------------

    def update_transaction_type(self, *_args) -> None:
        """Configure inputs for the selected transaction type."""

        transaction_type = self.get_transaction_type()

        current_quantity = self.component.quantity

        self.quantity_input.blockSignals(True)

        try:

            if transaction_type == TransactionType.IN:

                self.quantity_label.setText(
                    "Quantity to Add:"
                )

                available_capacity = (
                    self.MAX_QUANTITY - current_quantity
                )

                self.quantity_input.setRange(
                    1 if available_capacity > 0 else 0,
                    available_capacity
                )

                self.quantity_input.setValue(
                    1 if available_capacity > 0 else 0
                )

                self.save_button.setText(
                    "Add Stock"
                )

            elif transaction_type == TransactionType.OUT:

                self.quantity_label.setText(
                    "Quantity to Remove:"
                )

                self.quantity_input.setRange(
                    1 if current_quantity > 0 else 0,
                    current_quantity
                )

                self.quantity_input.setValue(
                    1 if current_quantity > 0 else 0
                )

                self.save_button.setText(
                    "Remove Stock"
                )

            else:

                self.quantity_label.setText(
                    "New Total Quantity:"
                )

                self.quantity_input.setRange(
                    0,
                    self.MAX_QUANTITY
                )

                self.quantity_input.setValue(
                    current_quantity
                )

                self.save_button.setText(
                    "Save Adjustment"
                )

        finally:

            self.quantity_input.blockSignals(False)

        # Refresh suggested transaction reasons.

        self.reason_input.blockSignals(True)

        try:

            self.reason_input.clear()

            self.reason_input.addItems(
                self.TRANSACTION_REASONS[
                    transaction_type
                ]
            )

            self.reason_input.setCurrentIndex(-1)

            self.reason_input.lineEdit().setPlaceholderText(
                "Select or enter a transaction reason"
            )

        finally:

            self.reason_input.blockSignals(False)

        self.update_preview()

    # --------------------------------------------------------
    # Quantity Calculation
    # --------------------------------------------------------

    def calculate_new_quantity(self) -> int:
        """Calculate the resulting inventory quantity."""

        transaction_type = self.get_transaction_type()

        current_quantity = self.component.quantity

        quantity = self.quantity_input.value()

        if transaction_type == TransactionType.IN:

            return current_quantity + quantity

        if transaction_type == TransactionType.OUT:

            return current_quantity - quantity

        return quantity

    def calculate_quantity_change(self) -> int:
        """Calculate the signed inventory quantity change."""

        return (
            self.calculate_new_quantity()
            - self.component.quantity
        )

    # --------------------------------------------------------
    # Monetary Calculation
    # --------------------------------------------------------

    @staticmethod
    def calculate_value(
        quantity: int,
        unit_cost: float
    ) -> Decimal:
        """Calculate an estimated inventory value."""

        return (
            Decimal(quantity)
            * Decimal(str(unit_cost))
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    # --------------------------------------------------------
    # Dynamic Stylesheet Properties
    # --------------------------------------------------------

    @staticmethod
    def update_widget_property(
        widget,
        property_name: str,
        value: str
    ) -> None:
        """Refresh a widget's dynamic stylesheet property."""

        widget.setProperty(
            property_name,
            value
        )

        style = widget.style()

        style.unpolish(widget)

        style.polish(widget)

        widget.update()

    # --------------------------------------------------------
    # Update Transaction Preview
    # --------------------------------------------------------

    def update_preview(self, *_args) -> None:
        """Refresh the inventory transaction preview."""

        previous_quantity = self.component.quantity

        new_quantity = self.calculate_new_quantity()

        quantity_change = self.calculate_quantity_change()

        minimum_quantity = (
            self.component.minimum_quantity
        )

        unit_cost = self.component.unit_cost

        # Quantity preview.

        self.previous_quantity_label.setText(
            f"{previous_quantity:,} units"
        )

        self.quantity_change_label.setText(
            f"{quantity_change:+,} units"
        )

        self.new_quantity_label.setText(
            f"{new_quantity:,} units"
        )

        if quantity_change > 0:

            change_status = "positive"

        elif quantity_change < 0:

            change_status = "negative"

        else:

            change_status = "neutral"

        self.update_widget_property(
            self.quantity_change_label,
            "quantityChange",
            change_status
        )

        # Inventory valuation.

        new_value = self.calculate_value(
            new_quantity,
            unit_cost
        )

        previous_value = self.calculate_value(
            previous_quantity,
            unit_cost
        )

        value_change = new_value - previous_value

        self.inventory_value_label.setText(
            f"${new_value:,.2f}"
        )

        if value_change < 0:

            formatted_change = (
                f"-${abs(value_change):,.2f}"
            )

        elif value_change > 0:

            formatted_change = (
                f"+${value_change:,.2f}"
            )

        else:

            formatted_change = "$0.00"

        self.value_change_label.setText(
            formatted_change
        )

        # Stock status.

        if new_quantity == 0:

            status = "Out of Stock"

            status_property = "out_of_stock"

        elif (
            minimum_quantity > 0
            and new_quantity <= minimum_quantity
        ):

            status = "Low Stock"

            status_property = "low_stock"

        else:

            status = "In Stock"

            status_property = "in_stock"

        self.stock_status_label.setText(
            status
        )

        self.update_widget_property(
            self.stock_status_label,
            "stockStatus",
            status_property
        )

        # Stock shortage.

        shortage = max(
            0,
            minimum_quantity - new_quantity
        )

        self.stock_shortage_label.setText(
            f"{shortage:,} units"
        )

        self.update_warning()

        self.update_save_button()

    # --------------------------------------------------------
    # Warning Messages
    # --------------------------------------------------------

    def update_warning(self) -> None:
        """Display relevant inventory warnings."""

        new_quantity = self.calculate_new_quantity()

        quantity_change = self.calculate_quantity_change()

        minimum_quantity = (
            self.component.minimum_quantity
        )

        transaction_type = self.get_transaction_type()

        warning = ""

        if (
            transaction_type == TransactionType.OUT
            and self.component.quantity == 0
        ):

            warning = (
                "No stock is available to remove."
            )

        elif (
            transaction_type == TransactionType.IN
            and self.component.quantity >= self.MAX_QUANTITY
        ):

            warning = (
                "The maximum supported inventory "
                "quantity has been reached."
            )

        elif new_quantity < 0:

            warning = (
                "Inventory quantity cannot be negative."
            )

        elif new_quantity > self.MAX_QUANTITY:

            warning = (
                "Inventory quantity exceeds the "
                "maximum supported value."
            )

        elif quantity_change == 0:

            warning = (
                "The inventory quantity has not changed."
            )

        elif new_quantity == 0:

            warning = (
                "This transaction will leave the "
                "component out of stock."
            )

        elif (
            minimum_quantity > 0
            and new_quantity <= minimum_quantity
        ):

            warning = (
                "The resulting inventory quantity "
                "is at or below the minimum stock threshold."
            )

        self.warning_label.setText(
            warning
        )

        self.warning_label.setVisible(
            bool(warning)
        )

    # --------------------------------------------------------
    # Save Button State
    # --------------------------------------------------------

    def update_save_button(self) -> None:
        """Enable confirmation only for valid transactions."""

        new_quantity = self.calculate_new_quantity()

        quantity_change = self.calculate_quantity_change()

        reason = self.reason_input.currentText().strip()

        valid = (
            0 <= new_quantity <= self.MAX_QUANTITY
            and quantity_change != 0
            and bool(reason)
        )

        self.save_button.setEnabled(valid)

    # --------------------------------------------------------
    # Build Transaction Model
    # --------------------------------------------------------

    def build_transaction(self) -> StockTransaction:
        """Construct a validated stock transaction."""

        transaction_type = self.get_transaction_type()

        quantity = self.quantity_input.value()

        reason = self.reason_input.currentText().strip()

        notes = self.notes_input.toPlainText().strip()

        if not reason:

            raise ValueError(
                "A transaction reason is required."
            )

        if transaction_type == TransactionType.IN:

            return StockTransaction.create_incoming(
                component_id=self.component.id,
                previous_quantity=self.component.quantity,
                quantity=quantity,
                reason=reason,
                notes=notes
            )

        if transaction_type == TransactionType.OUT:

            return StockTransaction.create_outgoing(
                component_id=self.component.id,
                previous_quantity=self.component.quantity,
                quantity=quantity,
                reason=reason,
                notes=notes
            )

        return StockTransaction.create_adjustment(
            component_id=self.component.id,
            previous_quantity=self.component.quantity,
            new_quantity=quantity,
            reason=reason,
            notes=notes
        )

    # --------------------------------------------------------
    # Input Validation
    # --------------------------------------------------------

    def validate_inputs(self) -> bool:
        """Validate stock adjustment information."""

        new_quantity = self.calculate_new_quantity()

        if not 0 <= new_quantity <= self.MAX_QUANTITY:

            QMessageBox.warning(
                self,
                "Validation Error",
                "The resulting inventory quantity "
                "is outside the supported range."
            )

            return False

        try:

            self.result_transaction = (
                self.build_transaction()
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
        """Validate and confirm the stock adjustment."""

        if not self.validate_inputs():

            return

        transaction = self.result_transaction

        if transaction.new_quantity == 0:

            response = QMessageBox.question(
                self,
                "Confirm Stock Adjustment",
                "This transaction will leave the "
                "component out of stock.\n\n"
                "Do you want to continue?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if response != QMessageBox.StandardButton.Yes:

                self.result_transaction = None

                return

        super().accept()

    # --------------------------------------------------------
    # Reject Dialog
    # --------------------------------------------------------

    def reject(self) -> None:
        """Discard the pending stock adjustment."""

        self.result_transaction = None

        super().reject()

    # --------------------------------------------------------
    # Retrieve Transaction
    # --------------------------------------------------------

    def get_transaction(self) -> StockTransaction:
        """Return the accepted transaction model."""

        if self.result_transaction is None:

            raise RuntimeError(
                "No accepted stock transaction is available."
            )

        return self.result_transaction

    # --------------------------------------------------------
    # Retrieve Transaction Data
    # --------------------------------------------------------

    def get_data(self) -> dict:
        """Return accepted transaction information."""

        return self.get_transaction().to_dict()