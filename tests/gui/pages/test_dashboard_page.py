from app.pages.dashboard_page import DashboardPage

def test_dashboard_refresh(qtbot, database, inventory, component_id):
    page = DashboardPage(database=database,inventory_service=inventory)
    qtbot.addWidget(page)
    inventory.adjust_stock(component_id,2)
    page.refresh_dashboard()
    assert inventory.get_inventory_summary()["low_stock_available"] == 1
    assert page.objectName() == "DashboardPage"
