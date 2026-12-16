import pytest
from models.device import Device, DeviceStatus
from models.discovered_device import DiscoveredDevice
from models.discovery_record import DiscoverySession, DiscoveryType

@pytest.fixture
def observation():
    return DiscoveredDevice(name='Test board', connection_type='Network', discovery_method='mDNS', hostname='test.local', ip_address='192.0.2.10', classification_confidence=0.8)

def test_device_roundtrip():
    device = Device(name='Test board')
    assert Device.from_dict(device.to_dict()).name == device.name
    assert device.discovery_status == DeviceStatus.UNKNOWN

def test_status_transitions():
    device = Device(name='Test board')
    device.mark_online()
    assert device.is_online and device.last_seen
    device.mark_offline()
    assert device.is_offline
    device.mark_unknown()
    assert device.is_unknown

def test_observation_roundtrip(observation):
    copy = DiscoveredDevice.from_dict(observation.to_dict())
    assert copy.identity_key == observation.identity_key
    assert copy.confidence_percentage == pytest.approx(80)

def test_observation_conversion(observation):
    device = observation.to_device()
    assert device.name == observation.name
    assert device.is_network_device

def test_session_lifecycle():
    session = DiscoverySession(discovery_type=DiscoveryType.USB)
    assert session.is_running
    session.complete()
    assert session.is_completed and session.completed_at
