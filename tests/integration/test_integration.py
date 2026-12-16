from models.discovered_device import DiscoveredDevice
from models.discovery_record import DiscoverySession, DiscoveryType
from services.discovery_service import DiscoveryService

def test_registration_workflow(database, devices, history):
    service = DiscoveryService(database=database, device_repository=devices, discovery_repository=history)
    observation = DiscoveredDevice(name='Test board', connection_type='USB', discovery_method='Serial', serial_port='TEST_PORT', serial_number='TEST123', vendor_id=0x1234, product_id=0x5678)
    session = DiscoverySession(discovery_type=DiscoveryType.USB)
    session.update_devices_found(1)
    session.complete()
    saved = history.save_discovery_results(session, [observation])
    record = history.get_session_records(saved.id)[0]
    device = service.register_record(record.id)
    assert devices.get_device(device.id).name == 'Test board'
    assert history.get_record(record.id).registered_device_id == device.id
    assert database.get_device_statistics()['total_devices'] == 1
    assert devices.delete_device(device.id)
    assert history.get_record(record.id).registered_device_id is None
