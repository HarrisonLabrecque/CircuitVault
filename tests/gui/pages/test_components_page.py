from app.pages.components_page import ComponentsPage

def test_inventory_page(qtbot, inventory, csv_service, component_id):
    page = ComponentsPage(inventory_service=inventory,csv_service=csv_service)
    qtbot.addWidget(page)
    assert len(page.components) == 1
    page.search_input.setText("missing")
    page.refresh_components()
    assert not page.components
    page.clear_filters()
    assert len(page.components) == 1
