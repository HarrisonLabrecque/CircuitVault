from app.dialogs.stock_adjustment_dialog import StockAdjustmentDialog
from models.stock_transaction import TransactionType

def test_add_stock_preview(qtbot, inventory, component_id):
    dialog = StockAdjustmentDialog(inventory.get_component(component_id), transaction_type=TransactionType.IN)
    qtbot.addWidget(dialog)
    dialog.quantity_input.setValue(3)
    dialog.reason_input.setCurrentText("Test delivery")
    assert dialog.calculate_new_quantity() == 13
    dialog.accept()
    assert dialog.get_transaction().new_quantity == 13
    assert inventory.get_component(component_id).quantity == 10
