"""Network-free regression tests for the v0.3.1 discovery patch."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from zeroconf import DNSQuestionType, IPVersion

from network import mdns_discovery as mdns
from network.interface_manager import InterfaceManager, NetworkInterface


class FakeInfo:
    server = "pi-test.local."
    port = 22
    properties = {b"model": b"Raspberry Pi 4B"}
    priority = 0
    weight = 0

    def parsed_scoped_addresses(self, version):
        assert version == IPVersion.All
        return ["fe80::1234%9", "192.0.2.10", "127.0.0.1", "::1", "ff02::fb"]


@pytest.fixture
def manager():
    manager = Mock(spec=InterfaceManager)
    manager.get_discovery_addresses.return_value = ["192.0.2.5"]
    manager.get_mdns_bindings.return_value = {
        "ipv4": ["192.0.2.5"], "ipv6": ["fe80::5678%9"], "ipv6_index": 9,
    }
    return manager


@pytest.fixture
def simulated_network(monkeypatch):
    """Fake browser and resolver; no sockets are opened."""
    connection = Mock()
    connection.get_service_info.return_value = FakeInfo()
    factory = Mock(return_value=connection)
    calls, browsers = [], []

    def browser(zc, service_type, *, listener, question_type):
        calls.append((service_type, question_type))
        item = Mock()
        browsers.append(item)
        if service_type == "_services._dns-sd._udp.local.":
            listener.add_service(zc, service_type, "_example._tcp.local.")
        if service_type == "_ssh._tcp.local." and question_type == DNSQuestionType.QU:
            listener.add_service(zc, service_type, "Raspberry Pi 4B._ssh._tcp.local.")
        return item

    monkeypatch.setattr(mdns, "Zeroconf", factory)
    monkeypatch.setattr(mdns, "ServiceBrowser", browser)
    return SimpleNamespace(connection=connection, factory=factory, calls=calls, browsers=browsers)


def test_adapter_scope_is_preserved(monkeypatch):
    interface = NetworkInterface(name="Wi-Fi", is_up=True,
                                 ipv4_addresses=["192.0.2.5"],
                                 ipv6_addresses=["fe80::5678%9"],
                                 interface_type="Wireless")
    manager = InterfaceManager()
    monkeypatch.setattr(manager, "get_interface", lambda *args, **kw: interface)
    bindings = manager.get_mdns_bindings("Wi-Fi")
    assert bindings["ipv4"] == ["192.0.2.5"]
    assert bindings["ipv6_index"] == 9


def test_address_selection_prefers_ipv4():
    addresses = mdns.MDNSDiscovery.extract_addresses(FakeInfo())
    assert addresses == ["192.0.2.10", "fe80::1234%9"]
    assert mdns.MDNSDiscovery.select_primary_address(addresses) == "192.0.2.10"
    assert mdns.MDNSDiscovery.select_primary_address(["fe80::1234"]) == ""


def test_dual_stack_both_modes_dynamic_types_and_cleanup(manager, simulated_network):
    discovery = mdns.MDNSDiscovery(manager, timeout=1, service_types=["_ssh._tcp.local."])
    # Stub only the conversion to the project's model; test engine behavior.
    observation = SimpleNamespace(service_type="_ssh._tcp.local.",
                                  service_name="Raspberry Pi 4B._ssh._tcp.local.",
                                  hostname="pi-test.local", ip_address="192.0.2.10", port=22)
    discovery.create_discovered_device = Mock(return_value=observation)
    callback = Mock()
    assert discovery.discover("Wi-Fi", device_callback=callback) == [observation]
    simulated_network.factory.assert_called_once_with(interfaces=["192.0.2.5", 9], ip_version=IPVersion.All)
    assert ("_ssh._tcp.local.", DNSQuestionType.QU) in simulated_network.calls
    assert ("_ssh._tcp.local.", DNSQuestionType.QM) in simulated_network.calls
    assert ("_example._tcp.local.", DNSQuestionType.QU) in simulated_network.calls
    assert ("_example._tcp.local.", DNSQuestionType.QM) in simulated_network.calls
    callback.assert_called_once_with(observation)
    simulated_network.connection.close.assert_called_once()
    assert all(b.cancel.call_count == 1 for b in simulated_network.browsers)
    assert not discovery.is_running


def test_ipv4_fallback(manager, simulated_network):
    simulated_network.factory.side_effect = [OSError("IPv6 unavailable"), simulated_network.connection]
    discovery = mdns.MDNSDiscovery(manager, timeout=1, service_types=["_ssh._tcp.local."])
    discovery.create_discovered_device = Mock(return_value=None)
    discovery.discover("Wi-Fi")
    assert simulated_network.factory.call_count == 2
    assert simulated_network.factory.call_args.kwargs == {"interfaces": ["192.0.2.5"], "ip_version": IPVersion.V4Only}
    assert discovery.get_statistics()["transport"] == "IPv4"
    assert any("Dual-stack initialization failed" in e for e in discovery.get_errors())


def test_ipv4_only_when_no_verified_ipv6_index(manager, simulated_network):
    manager.get_mdns_bindings.return_value["ipv6_index"] = None
    discovery = mdns.MDNSDiscovery(manager, timeout=1, service_types=["_ssh._tcp.local."])
    discovery.create_discovered_device = Mock(return_value=None)
    discovery.discover("Wi-Fi")
    simulated_network.factory.assert_called_once_with(interfaces=["192.0.2.5"], ip_version=IPVersion.V4Only)


def test_resolution_retries_qm(manager, simulated_network):
    discovery = mdns.MDNSDiscovery(manager)
    discovery.create_discovered_device = Mock(return_value="resolved")
    simulated_network.connection.get_service_info.side_effect = [None, FakeInfo()]
    assert discovery.resolve_service(simulated_network.connection, "_ssh._tcp.local.", "Pi._ssh._tcp.local.") == "resolved"
    calls = simulated_network.connection.get_service_info.call_args_list
    assert [c.kwargs["question_type"] for c in calls] == [DNSQuestionType.QU, DNSQuestionType.QM]


def test_cancellation_releases_resources(manager, simulated_network):
    discovery = mdns.MDNSDiscovery(manager, timeout=1, service_types=["_ssh._tcp.local."])
    def progress(percent, message):
        if percent > 0:
            discovery.cancel()
    assert discovery.discover("Wi-Fi", progress_callback=progress) == []
    assert discovery.is_cancelled and not discovery.is_running
    simulated_network.connection.close.assert_called_once()
    assert all(b.cancel.call_count == 1 for b in simulated_network.browsers)


def test_device_model_conversion(manager):
    """Integration with the real project model; run in the full repository."""
    discovery = mdns.MDNSDiscovery(manager)
    device = discovery.create_discovered_device(FakeInfo(), "_ssh._tcp.local.", "Raspberry Pi 4B._ssh._tcp.local.")
    assert device.name == "Raspberry Pi 4B"
    assert device.ip_address == "192.0.2.10"
    assert device.port == 22
    assert device.hostname == "pi-test.local"
    assert device.is_network_device
