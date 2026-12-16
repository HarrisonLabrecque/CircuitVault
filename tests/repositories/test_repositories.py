import pytest
from models.device import Device
from models.discovered_device import DiscoveredDevice
from models.discovery_record import DiscoverySession, DiscoveryType
from database.device_repository import DuplicateDeviceError

def test_device_crud(devices):
    identifier = devices.add_device(Device(name='Board'))
    device = devices.get_device(identifier)
    assert device.name == 'Board'
    device.name = 'Updated board'
    assert devices.update_device(identifier, device)
    assert devices.get_device(identifier).name == 'Updated board'
    assert devices.delete_device(identifier)
    assert devices.get_device(identifier) is None

def test_duplicate(devices):
    devices.add_device(Device(name='Board'))
    with pytest.raises(DuplicateDeviceError):
        devices.add_device(Device(name='Board'))

def test_status_statistics(devices, database):
    identifier = devices.add_device(Device(name='Board'))
    devices.mark_device_online(identifier)
    assert database.get_device_statistics()['online_devices'] == 1
    devices.mark_device_unknown(identifier)
    assert database.get_device_statistics()['unknown_devices'] == 1

def test_history_persistence(history):
    session = DiscoverySession(discovery_type=DiscoveryType.USB)
    observation = DiscoveredDevice(name='Test USB', connection_type='USB', discovery_method='Serial', serial_port='TEST_PORT')
    session.update_devices_found(1)
    session.complete()
    saved = history.save_discovery_results(session, [observation])
    records = history.get_session_records(saved.id)
    assert len(records) == 1
    assert records[0].device_name == 'Test USB'
