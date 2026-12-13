from decimal import Decimal

def test_summary(inventory, component_id):
    summary = inventory.get_inventory_summary()
    assert summary["total_components"] == 1
    assert summary["total_quantity"] == 10
    assert summary["inventory_value"] == Decimal("25.00")

def test_reorder(inventory, component_id):
    inventory.adjust_stock(component_id,2)
    row = inventory.get_reorder_recommendations()[0]
    assert row["recommended_quantity"] == 3
    assert row["estimated_cost"] == Decimal("7.50")

def test_availability(inventory, component_id):
    assert inventory.has_available_stock(component_id,10)
    assert not inventory.has_available_stock(component_id,11)

def test_filter(inventory, component_id):
    inventory.adjust_stock(component_id,0)
    assert len(inventory.filter_components(stock_status="Out of Stock")) == 1
    assert not inventory.filter_components(stock_status="In Stock")
