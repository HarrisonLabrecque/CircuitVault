"""
CircuitVault - mDNS Device Discovery
Version: 0.3.1

Responsibilities:
    - Discover advertised local mDNS services
    - Bind discovery to a selected network interface
    - Resolve service information
    - Retrieve hostnames and IP addresses
    - Retrieve advertised service properties
    - Create DiscoveredDevice objects
    - Handle duplicate observations
    - Support discovery cancellation
    - Report discovery progress
    - Release network resources

Revision: selected-adapter IPv4/IPv6 browsing, QU and QM queries,
bounded resolution and diagnostics. Physical validation is pending.
"""

import ipaddress
import logging
import math
import time

from threading import Event, Lock
from typing import Callable, Optional

from zeroconf import (
    Zeroconf,
    ServiceBrowser,
    ServiceListener,
    ServiceInfo,
    IPVersion,
    DNSQuestionType,
)

from models.discovered_device import DiscoveredDevice
from network.interface_manager import InterfaceManager


LOGGER = logging.getLogger(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_DISCOVERY_TIMEOUT = 20.0

DEFAULT_RESOLUTION_TIMEOUT = 4000
MAX_SERVICE_TYPES = 64
MAX_RESOLUTION_SECONDS = 30.0

DEFAULT_SERVICE_TYPES = (
    "_http._tcp.local.",
    "_https._tcp.local.",
    "_ssh._tcp.local.",
    "_sftp-ssh._tcp.local.",
    "_arduino._tcp.local.",
    "_esp32._tcp.local.",
    "_esp8266._tcp.local.",
    "_mqtt._tcp.local.",
    "_workstation._tcp.local.",
    "_device-info._tcp.local.",
    "_raspberrypi._tcp.local.",
)


# ============================================================
# EXCEPTIONS
# ============================================================

class MDNSDiscoveryError(RuntimeError):
    """Raised when mDNS discovery fails."""


# ============================================================
# SERVICE LISTENER
# ============================================================

class MDNSServiceListener(ServiceListener):
    """Collect service announcements from Zeroconf."""

    def __init__(self):

        self._services: set[tuple[str, str]] = set()

        self._lock = Lock()

    def add_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str
    ) -> None:

        with self._lock:

            self._services.add(
                (service_type, name)
            )

        LOGGER.debug(
            "mDNS service discovered: %s",
            name
        )

    def update_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str
    ) -> None:

        with self._lock:

            self._services.add(
                (service_type, name)
            )

    def remove_service(
        self,
        zeroconf: Zeroconf,
        service_type: str,
        name: str
    ) -> None:

        with self._lock:

            self._services.discard(
                (service_type, name)
            )

    def get_services(self) -> list[tuple[str, str]]:
        """Return a thread-safe service snapshot."""

        with self._lock:

            return sorted(self._services)

    def get_service_count(self) -> int:

        with self._lock:

            return len(self._services)

    def clear(self) -> None:

        with self._lock:

            self._services.clear()


# ============================================================
# MDNS DISCOVERY ENGINE
# ============================================================

class MDNSDiscovery:
    """Discover advertised services on a local network."""

    def __init__(
        self,
        interface_manager: Optional[InterfaceManager] = None,
        timeout: float = DEFAULT_DISCOVERY_TIMEOUT,
        resolution_timeout: int = DEFAULT_RESOLUTION_TIMEOUT,
        service_types: Optional[list[str]] = None
    ):

        self.interface_manager = (
            interface_manager
            if interface_manager is not None
            else InterfaceManager()
        )

        self.timeout = self.validate_timeout(timeout)

        self.resolution_timeout = (
            self.validate_resolution_timeout(
                resolution_timeout
            )
        )

        self.service_types = self.normalize_service_types(
            service_types
            if service_types is not None
            else DEFAULT_SERVICE_TYPES
        )

        self._cancel_event = Event()

        self._state_lock = Lock()

        self._running = False

        self._results: list[DiscoveredDevice] = []

        self._errors: list[str] = []

        self._interface_name: Optional[str] = None

        self._duration = 0.0

    # ========================================================
    # VALIDATION
    # ========================================================

    @staticmethod
    def validate_timeout(timeout: float) -> float:

        if isinstance(timeout, bool):

            raise ValueError(
                "Discovery timeout must be numeric."
            )

        try:

            timeout = float(timeout)

        except (TypeError, ValueError, OverflowError) as error:

            raise ValueError(
                "Invalid discovery timeout."
            ) from error

        if (
            not math.isfinite(timeout)
            or not 1.0 <= timeout <= 60.0
        ):

            raise ValueError(
                "Discovery timeout must be between "
                "1 and 60 seconds."
            )

        return timeout

    @staticmethod
    def validate_resolution_timeout(timeout: int) -> int:

        if (
            type(timeout) is not int
            or not 100 <= timeout <= 10000
        ):

            raise ValueError(
                "Resolution timeout must be between "
                "100 and 10000 milliseconds."
            )

        return timeout

    @staticmethod
    def normalize_service_types(
        service_types
    ) -> list[str]:
        """Normalize and deduplicate mDNS service types."""

        if isinstance(service_types, str):

            raise ValueError(
                "Service types must be a collection."
            )

        normalized = []

        for service_type in service_types:

            if not isinstance(service_type, str):

                raise ValueError(
                    "Service type must be a string."
                )

            service_type = (
                service_type.strip().lower()
            )

            if not service_type.endswith("."):

                service_type += "."

            if not service_type.startswith("_"):

                raise ValueError(
                    f"Invalid service type: {service_type}"
                )

            if not service_type.endswith(
                ("._tcp.local.", "._udp.local.")
            ):

                raise ValueError(
                    f"Invalid service type: {service_type}"
                )

            if service_type not in normalized:

                normalized.append(service_type)

        if not normalized:

            raise ValueError(
                "At least one service type is required."
            )

        return normalized

    # ========================================================
    # DISCOVERY STATE
    # ========================================================

    @property
    def is_running(self) -> bool:

        with self._state_lock:

            return self._running

    @property
    def is_cancelled(self) -> bool:

        return self._cancel_event.is_set()

    @property
    def duration(self) -> float:

        return self._duration

    def cancel(self) -> None:
        """Request cancellation of the current operation."""

        self._cancel_event.set()

        LOGGER.info(
            "mDNS discovery cancellation requested."
        )

    def get_results(self) -> list[DiscoveredDevice]:

        with self._state_lock:

            return list(self._results)

    def get_errors(self) -> list[str]:

        with self._state_lock:

            return list(self._errors)

    def get_result_count(self) -> int:

        with self._state_lock:

            return len(self._results)

    def _record_error(self, message: str) -> None:

        with self._state_lock:

            self._errors.append(message)

        LOGGER.warning("%s", message)

    # ========================================================
    # INTERFACE SELECTION
    # ========================================================

    def get_available_interfaces(self) -> list[dict]:
        """Return interfaces eligible for discovery."""

        interfaces = (
            self.interface_manager.get_discovery_interfaces()
        )

        return [
            interface.to_dict()
            for interface in interfaces
        ]

    def resolve_interface(
        self,
        interface_name: str
    ) -> list[str]:
        """Retrieve addresses for an explicitly selected adapter."""

        if (
            not isinstance(interface_name, str)
            or not interface_name.strip()
        ):

            raise MDNSDiscoveryError(
                "A network interface must be selected."
            )

        addresses = (
            self.interface_manager.get_discovery_addresses(
                interface_name
            )
        )

        if not addresses:

            raise MDNSDiscoveryError(
                "No eligible IPv4 addresses were found "
                "on the selected interface."
            )

        return addresses

    # ========================================================
    # SERVICE INFORMATION PROCESSING
    # ========================================================

    @staticmethod
    def decode_value(value) -> str:
        """Decode advertised mDNS property values."""

        if value is None:

            return ""

        if isinstance(value, bytes):

            return value.decode(
                "utf-8",
                errors="replace"
            )

        return str(value)

    def decode_properties(
        self,
        properties: dict
    ) -> dict:
        """Convert service TXT properties into JSON data."""

        decoded = {}

        for key, value in properties.items():

            decoded_key = self.decode_value(key)

            decoded_value = self.decode_value(value)

            decoded[decoded_key] = decoded_value

        return decoded

    @staticmethod
    def extract_service_name(
        name: str,
        service_type: str
    ) -> str:
        """Extract the advertised service instance name."""

        name = name.strip()

        if name.casefold().endswith(
            service_type.casefold()
        ):

            name = name[:-len(service_type)]

        name = name.rstrip(".")

        return name or "Unknown Network Device"

    @staticmethod
    def extract_hostname(
        service_info: ServiceInfo
    ) -> str:

        return (
            service_info.server or ""
        ).rstrip(".")

    @staticmethod
    def extract_addresses(
        service_info: ServiceInfo
    ) -> list[str]:
        """Collect advertised IPv4 and IPv6 addresses, preferring IPv4."""
        addresses = []
        for address in service_info.parsed_scoped_addresses(IPVersion.All):
            try:
                ip = ipaddress.ip_address(address)
            except ValueError:
                continue
            if ip.is_unspecified or ip.is_multicast or ip.is_loopback:
                continue
            normalized = str(ip)
            if normalized not in addresses:
                addresses.append(normalized)
        return sorted(addresses, key=lambda a: ipaddress.ip_address(a).version)

    @staticmethod
    def select_primary_address(
        addresses: list[str]
    ) -> str:

        if not addresses:

            return ""

        for address in addresses:
            ip = ipaddress.ip_address(address)
            # An unscoped IPv6 link-local address is ambiguous. Keep it in
            # metadata, but do not store it as a usable endpoint.
            if ip.version == 6 and ip.is_link_local and "%" not in address:
                continue
            return address
        return ""

    # ========================================================
    # DEVICE CONSTRUCTION
    # ========================================================

    def create_discovered_device(
        self,
        service_info: ServiceInfo,
        service_type: str,
        service_name: str
    ) -> Optional[DiscoveredDevice]:
        """Convert a resolved service into a device observation."""

        hostname = self.extract_hostname(
            service_info
        )

        addresses = self.extract_addresses(
            service_info
        )

        ip_address = self.select_primary_address(
            addresses
        )

        if not hostname and not ip_address:

            return None

        properties = self.decode_properties(
            service_info.properties or {}
        )

        name = self.extract_service_name(
            service_name,
            service_type
        )

        port = service_info.port

        if (
            port is None
            or not 1 <= port <= 65535
        ):

            port = None

        metadata = {
            "source": "mDNS",
            "interface_name": self._interface_name,
            "service_name": service_name,
            "service_type": service_type,
            "hostname": hostname,
            "addresses": addresses,
            "properties": properties,
            "priority": service_info.priority,
            "weight": service_info.weight,
        }

        return DiscoveredDevice.from_mdns(
            name=name,
            hostname=hostname,
            ip_address=ip_address,
            service_name=service_name,
            service_type=service_type,
            port=port,
            metadata=metadata,
            device_type="Unknown",
            classification_confidence=0.0
        )

    # ========================================================
    # SERVICE RESOLUTION
    # ========================================================

    def resolve_service(
        self, zeroconf: Zeroconf, service_type: str, service_name: str,
        *, timeout_ms: Optional[int] = None,
    ) -> Optional[DiscoveredDevice]:
        """Resolve an advertised service using both standard query modes."""
        if self.is_cancelled:
            return None
        budget = min(self.resolution_timeout, timeout_ms or self.resolution_timeout)
        deadline = time.monotonic() + budget / 1000
        try:
            info = zeroconf.get_service_info(
                service_type, service_name, timeout=max(1, budget // 2),
                question_type=DNSQuestionType.QU,
            )
            remaining = int((deadline - time.monotonic()) * 1000)
            if info is None and remaining > 0 and not self.is_cancelled:
                info = zeroconf.get_service_info(
                    service_type, service_name, timeout=remaining,
                    question_type=DNSQuestionType.QM,
                )
            if self.is_cancelled:
                return None
            if info is None:
                self._record_error(f"Unable to resolve service: {service_name}")
                return None
            LOGGER.info("Resolved %s: host=%s, addresses=%s, port=%s",
                        service_name, info.server, self.extract_addresses(info), info.port)
            return self.create_discovered_device(info, service_type, service_name)
        except Exception as error:
            self._record_error(f"Service resolution failed for {service_name}: {error}")
            return None

    # ========================================================
    # DUPLICATE HANDLING
    # ========================================================

    @staticmethod
    def get_observation_key(
        device: DiscoveredDevice
    ) -> tuple:
        """Identify repeated service observations."""

        return (
            device.service_type.casefold(),
            device.service_name.casefold(),
            device.hostname.casefold(),
            device.ip_address,
            device.port,
        )

    def add_result(
        self,
        device: DiscoveredDevice
    ) -> bool:
        """Add an observation if it is not already present."""

        key = self.get_observation_key(device)

        with self._state_lock:

            for existing in self._results:

                if self.get_observation_key(existing) == key:

                    return False

            self._results.append(device)

        return True

    # ========================================================
    # CALLBACK MANAGEMENT
    # ========================================================

    @staticmethod
    def notify_progress(
        callback: Optional[Callable[[int, str], None]],
        progress: int,
        message: str
    ) -> None:

        if callback is None:

            return

        try:

            callback(
                max(0, min(100, progress)),
                message
            )

        except Exception:

            LOGGER.exception(
                "Discovery progress callback failed."
            )

    @staticmethod
    def notify_device(
        callback: Optional[
            Callable[[DiscoveredDevice], None]
        ],
        device: DiscoveredDevice
    ) -> None:

        if callback is None:

            return

        try:

            callback(device)

        except Exception:

            LOGGER.exception(
                "Device discovery callback failed."
            )

    # ========================================================
    # MAIN DISCOVERY OPERATION
    # ========================================================

    def discover(
        self,
        interface_name: str,
        progress_callback: Optional[Callable[[int, str], None]] = None,
        device_callback: Optional[Callable[[DiscoveredDevice], None]] = None,
    ) -> list[DiscoveredDevice]:
        """Discover DNS-SD advertisements on an authorized selected adapter.

        Blocking: call from the existing discovery worker. No subnet sweep,
        credential access or firewall modifications. A responding service is
        an observation, not verified hardware identity.
        """
        with self._state_lock:
            if self._running:
                raise MDNSDiscoveryError("An mDNS discovery operation is already running.")
            self._running = True
            self._results = []
            self._errors = []
            self._cancel_event.clear()
            self._interface_name = interface_name
            self._duration = 0.0
        started_at = time.monotonic()
        zeroconf = None
        browsers = []
        listener = MDNSServiceListener()
        type_listener = MDNSServiceListener()
        meta_type = "_services._dns-sd._udp.local."
        active_types = set(self.service_types[:MAX_SERVICE_TYPES])
        self._transport = "Not started"
        self._query_modes = []
        self._announcements = 0

        def stop_browsers():
            while browsers:
                browser = browsers.pop()
                try:
                    browser.cancel()
                except Exception as error:
                    LOGGER.warning("Unable to cancel browser: %s", error)

        def browse(service_type, service_listener, mode):
            if self.is_cancelled:
                return
            try:
                browsers.append(ServiceBrowser(
                    zeroconf, service_type, listener=service_listener,
                    question_type=mode,
                ))
            except Exception as error:
                self._record_error(f"Cannot browse {service_type} ({mode.name}): {error}")

        try:
            self.notify_progress(progress_callback, 0, "Initializing mDNS discovery...")
            ipv4 = self.resolve_interface(interface_name)
            # Compatibility with existing injected interface-manager test doubles.
            bindings = getattr(self.interface_manager, "get_mdns_bindings", None)
            if callable(bindings):
                adapter_bindings = bindings(interface_name)
                ipv4 = adapter_bindings["ipv4"]
                index = adapter_bindings.get("ipv6_index")
            else:
                index = None
            if self.is_cancelled:
                return self.get_results()
            if index:
                try:
                    zeroconf = Zeroconf(interfaces=[*ipv4, index], ip_version=IPVersion.All)
                    self._transport = "IPv4 + IPv6"
                except Exception as error:
                    self._record_error(f"Dual-stack initialization failed; using selected IPv4 adapter: {error}")
            if zeroconf is None:
                zeroconf = Zeroconf(interfaces=ipv4, ip_version=IPVersion.V4Only)
                self._transport = "IPv4"
            LOGGER.info("mDNS adapter=%s transport=%s IPv4=%s IPv6 index=%s",
                        interface_name, self._transport, ipv4, index)

            # QU requests unicast replies; QM requests multicast replies.
            # Neither forces the responder to reply, nor changes firewall policy.
            for phase, mode in enumerate((DNSQuestionType.QU, DNSQuestionType.QM)):
                if self.is_cancelled:
                    break
                self._query_modes.append(mode.name)
                LOGGER.info("Starting DNS-SD %s phase", mode.name)
                browse(meta_type, type_listener, mode)
                for service_type in sorted(active_types):
                    browse(service_type, listener, mode)
                phase_start = time.monotonic()
                phase_seconds = self.timeout / 2
                while not self.is_cancelled:
                    for _, candidate in type_listener.get_services():
                        candidate = candidate.lower()
                        if candidate == meta_type or candidate in active_types:
                            continue
                        if len(active_types) >= MAX_SERVICE_TYPES:
                            break
                        try:
                            self.normalize_service_types([candidate])
                        except ValueError:
                            continue
                        active_types.add(candidate)
                        browse(candidate, listener, mode)
                    elapsed = time.monotonic() - phase_start
                    if elapsed >= phase_seconds:
                        break
                    progress = 5 + int(45 * (phase + elapsed / phase_seconds) / 2)
                    self.notify_progress(progress_callback, progress,
                                         f"DNS-SD {mode.name}: {listener.get_service_count()} services")
                    self._cancel_event.wait(0.1)
                # Preserve the listener's observations across query modes.
                stop_browsers()
            if self.is_cancelled:
                return self.get_results()
            services = listener.get_services()
            self._announcements = len(services)
            LOGGER.info("DNS-SD announced %d services", len(services))
            if not services:
                self._record_error("No DNS-SD announcements received. Verify that devices advertise services and that the selected network permits mDNS.")
            self.notify_progress(progress_callback, 50, f"Resolving {len(services)} services...")
            deadline = time.monotonic() + MAX_RESOLUTION_SECONDS
            for number, (service_type, service_name) in enumerate(services, 1):
                if self.is_cancelled:
                    break
                remaining = int((deadline - time.monotonic()) * 1000)
                if remaining <= 0:
                    self._record_error("Resolution time budget reached; some services were not resolved.")
                    break
                device = self.resolve_service(zeroconf, service_type, service_name,
                                              timeout_ms=remaining)
                if device is not None and not self.is_cancelled and self.add_result(device):
                    self.notify_device(device_callback, device)
                self.notify_progress(progress_callback, 50 + int(49 * number / len(services)),
                                     f"Resolved {number} of {len(services)} services")
            if not self.is_cancelled:
                self.notify_progress(progress_callback, 100,
                                     f"mDNS discovery completed: {self.get_result_count()} observations")
            return self.get_results()
        except Exception as error:
            self._record_error(str(error))
            LOGGER.exception("mDNS discovery failed")
            raise MDNSDiscoveryError(f"mDNS discovery failed: {error}") from error
        finally:
            stop_browsers()
            if zeroconf is not None:
                try:
                    zeroconf.close()
                except Exception:
                    LOGGER.exception("Unable to close Zeroconf")
            self._duration = round(time.monotonic() - started_at, 3)
            with self._state_lock:
                self._running = False
            LOGGER.info("mDNS discovery ended after %.3f seconds", self._duration)

    # ========================================================
    # DISCOVERY STATISTICS
    # ========================================================

    def get_statistics(self) -> dict:
        """Return statistics for the latest discovery operation."""

        results = self.get_results()

        service_counts = {}

        hostnames = set()

        addresses = set()

        for device in results:

            service_type = device.service_type

            service_counts[service_type] = (
                service_counts.get(service_type, 0) + 1
            )

            if device.hostname:

                hostnames.add(
                    device.hostname.casefold()
                )

            if device.ip_address:

                addresses.add(device.ip_address)

        return {
            "interface_name": self._interface_name,
            "is_running": self.is_running,
            "is_cancelled": self.is_cancelled,
            "duration_seconds": self.duration,
            "transport": getattr(self, "_transport", "Not started"),
            "query_modes": list(getattr(self, "_query_modes", [])),
            "announcements": getattr(self, "_announcements", 0),
            "total_observations": len(results),
            "unique_hostnames": len(hostnames),
            "unique_ip_addresses": len(addresses),
            "service_types": service_counts,
            "error_count": len(self.get_errors()),
        }

    def get_discovery_summary(self) -> dict:
        """Return serialized discovery results."""

        return {
            "statistics": self.get_statistics(),

            "devices": [
                device.to_dict()
                for device in self.get_results()
            ],

            "errors": self.get_errors(),
        }


# ============================================================
# DEVELOPMENT ENTRY POINT
# ============================================================

if __name__ == "__main__":

    from pprint import pprint

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s"
    )

    discovery = MDNSDiscovery()

    interfaces = discovery.get_available_interfaces()

    print("\nCIRCUITVAULT mDNS DISCOVERY")
    print("=" * 60)

    if not interfaces:

        print("No eligible network interfaces found.")

        raise SystemExit(0)

    print("\nAvailable network interfaces:")

    for index, interface in enumerate(
        interfaces,
        start=1
    ):

        print(
            f"{index}. "
            f"{interface['name']} "
            f"({interface['primary_ipv4']})"
        )

    print(
        "\nSelect only a network where you have "
        "permission to discover devices."
    )

    try:

        selection = int(
            input("\nSelect interface number: ")
        )

        if not 1 <= selection <= len(interfaces):

            raise ValueError(
                "Invalid interface selection."
            )

        interface_name = interfaces[
            selection - 1
        ]["name"]

        confirmation = input(
            "Start authorized local discovery? [y/N]: "
        )

        if confirmation.strip().lower() != "y":

            raise SystemExit(0)

        results = discovery.discover(
            interface_name=interface_name,

            progress_callback=lambda progress, message:
                print(f"[{progress:3d}%] {message}"),

            device_callback=lambda device:
                print(f"Found: {device.display_name}")
        )

        print("\nDISCOVERED SERVICES")

        for device in results:

            print(f"\n{device}")

        print("\nDISCOVERY STATISTICS")

        pprint(discovery.get_statistics())

    except KeyboardInterrupt:

        discovery.cancel()

        print("\nDiscovery interrupted.")

    except (ValueError, MDNSDiscoveryError) as error:

        print(f"\nError: {error}")