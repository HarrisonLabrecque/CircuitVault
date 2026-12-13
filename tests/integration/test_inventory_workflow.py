def test_inventory_lifecycle(inventory, component_id, csv_service, tmp_path):
    inventory.add_stock(component_id,5,reason="Delivery")
    inventory.remove_stock(component_id,12,reason="Project")
    assert inventory.get_component(component_id).quantity == 3
    assert inventory.get_inventory_summary()["low_stock_available"] == 1
    assert len(inventory.get_stock_transactions(component_id)) == 3
    assert csv_service.export_components(tmp_path / "inventory.csv") == 1
