from models.device import Device
from app.dialogs.device_dialog import DeviceDialog
from app.pages.devices_page import DevicesPage
from app.pages.dashboard_page import DashboardPage
from services.discovery_service import DiscoveryService

def test_device_dialog(qtbot):
    dialog = DeviceDialog(device=Device(name='Test board'))
    qtbot.addWidget(dialog)
    assert dialog.name_input.text() == 'Test board'

def test_devices_page(qtbot, database, devices, history):
    devices.add_device(Device(name='Test board'))
    service = DiscoveryService(database=database, device_repository=devices, discovery_repository=history)
    page = DevicesPage(database=database, device_repository=devices, discovery_service=service)
    qtbot.addWidget(page)
    assert page.get_device_count() == 1
    page.search_input.setText('no match')
    page.apply_filters()
    assert page.get_filtered_device_count() == 0
    page.clear_filters()
    assert page.get_filtered_device_count() == 1

def test_dashboard(qtbot, database):
    page = DashboardPage(database=database)
    qtbot.addWidget(page)
    assert page.device_cards['total_devices'].value_label.text() == '0'
    assert not page.last_updated_label.text().startswith('Last refresh failed')
