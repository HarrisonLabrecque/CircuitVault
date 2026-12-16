"""
CircuitVault - Network Interface Manager
Version: 0.3.1
Revision: Adapter-scoped dual-stack discovery

Discovery remains explicitly bound to the selected adapter.
Hardware validation on Windows and Raspberry Pi is pending.

Responsibilities:
    - Enumerate local network interfaces
    - Identify active and inactive interfaces
    - Retrieve IPv4 and IPv6 addresses
    - Retrieve MAC addresses
    - Calculate subnet information
    - Retrieve interface speed and MTU
    - Select interfaces for mDNS discovery
    - Provide network interface statistics
"""

import ipaddress
import logging
import socket

from dataclasses import dataclass, field, asdict
from typing import Optional

import psutil


LOGGER = logging.getLogger(__name__)


# ============================================================
# NETWORK INTERFACE MODEL
# ============================================================

@dataclass
class NetworkInterface:
    """Represent a local network interface."""

    name: str

    is_up: bool = False

    ipv4_addresses: list[str] = field(
        default_factory=list
    )

    ipv6_addresses: list[str] = field(
        default_factory=list
    )

    ipv4_networks: list[str] = field(
        default_factory=list
    )

    ipv6_networks: list[str] = field(
        default_factory=list
    )

    mac_address: str = ""

    speed: int = 0

    mtu: int = 0

    interface_type: str = "Unknown"

    # ========================================================
    # ADDRESS PROPERTIES
    # ========================================================

    @property
    def primary_ipv4(self) -> Optional[str]:
        """Return the first available IPv4 address."""

        return (
            self.ipv4_addresses[0]
            if self.ipv4_addresses
            else None
        )

    @property
    def primary_ipv6(self) -> Optional[str]:
        """Return the first available IPv6 address."""

        return (
            self.ipv6_addresses[0]
            if self.ipv6_addresses
            else None
        )

    @property
    def primary_network(self) -> Optional[str]:
        """Return the first available IPv4 network."""

        return (
            self.ipv4_networks[0]
            if self.ipv4_networks
            else None
        )

    @property
    def has_ipv4(self) -> bool:

        return bool(self.ipv4_addresses)

    @property
    def has_ipv6(self) -> bool:

        return bool(self.ipv6_addresses)

    @property
    def has_mac_address(self) -> bool:

        return bool(self.mac_address)

    # ========================================================
    # INTERFACE PROPERTIES
    # ========================================================

    @property
    def is_loopback(self) -> bool:
        """Determine whether this is a loopback interface."""

        if self.interface_type == "Loopback":
            return True

        addresses = (
            self.ipv4_addresses
            + self.ipv6_addresses
        )

        return bool(addresses) and all(
            ipaddress.ip_address(
                address.split("%", 1)[0]
            ).is_loopback
            for address in addresses
        )

    @property
    def is_wireless(self) -> bool:

        return self.interface_type == "Wireless"

    @property
    def is_ethernet(self) -> bool:

        return self.interface_type == "Ethernet"

    @property
    def is_virtual(self) -> bool:

        return self.interface_type == "Virtual"

    @property
    def is_discovery_eligible(self) -> bool:
        """Determine basic IPv4 mDNS eligibility."""

        if not self.is_up or self.is_loopback:
            return False

        for address in self.ipv4_addresses:

            ip = ipaddress.IPv4Address(address)

            if not (
                ip.is_loopback
                or ip.is_unspecified
                or ip.is_multicast
            ):
                return True

        return False

    # ========================================================
    # DISPLAY PROPERTIES
    # ========================================================

    @property
    def status(self) -> str:

        return "Active" if self.is_up else "Inactive"

    @property
    def speed_label(self) -> str:

        if self.speed <= 0:
            return "Unknown"

        if self.speed >= 1000:
            return f"{self.speed / 1000:g} Gbps"

        return f"{self.speed} Mbps"

    @property
    def display_name(self) -> str:

        address = self.primary_ipv4 or self.primary_ipv6

        if address:
            return f"{self.name} ({address})"

        return self.name

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:

        data = asdict(self)

        data.update({
            "primary_ipv4": self.primary_ipv4,
            "primary_ipv6": self.primary_ipv6,
            "primary_network": self.primary_network,
            "status": self.status,
            "speed_label": self.speed_label,
            "is_loopback": self.is_loopback,
            "is_discovery_eligible":
                self.is_discovery_eligible,
        })

        return data

    def __str__(self) -> str:

        return (
            f"{self.display_name} | "
            f"{self.interface_type} | "
            f"{self.status} | "
            f"{self.speed_label}"
        )


# ============================================================
# INTERFACE MANAGER EXCEPTION
# ============================================================

class InterfaceManagerError(RuntimeError):
    """Raised when interface enumeration fails."""


# ============================================================
# NETWORK INTERFACE MANAGER
# ============================================================

class InterfaceManager:
    """Manage local network interface information."""

    def __init__(self):

        self._interfaces: list[NetworkInterface] = []

    # ========================================================
    # INTERFACE ENUMERATION
    # ========================================================

    def refresh(self) -> list[NetworkInterface]:
        """Refresh the local network interface inventory."""

        try:

            addresses = psutil.net_if_addrs()

            statistics = psutil.net_if_stats()

        except (OSError, psutil.Error) as error:

            LOGGER.exception(
                "Unable to enumerate network interfaces."
            )

            raise InterfaceManagerError(
                f"Interface enumeration failed: {error}"
            ) from error

        interfaces = []

        interface_names = sorted(
            set(addresses) | set(statistics),
            key=str.casefold
        )

        for name in interface_names:

            interface = NetworkInterface(
                name=name
            )

            stats = statistics.get(name)

            if stats is not None:

                interface.is_up = bool(stats.isup)

                interface.speed = max(
                    0,
                    int(stats.speed)
                )

                interface.mtu = max(
                    0,
                    int(stats.mtu)
                )

            for address in addresses.get(name, []):

                self._process_address(
                    interface,
                    address
                )

            interface.interface_type = (
                self.classify_interface(interface)
            )

            interfaces.append(interface)

        self._interfaces = interfaces

        LOGGER.info(
            "Detected %s local network interfaces.",
            len(interfaces)
        )

        return list(self._interfaces)

    # ========================================================
    # ADDRESS PROCESSING
    # ========================================================

    def _process_address(
        self,
        interface: NetworkInterface,
        address
    ) -> None:
        """Process an address returned by psutil."""

        try:

            if address.family == socket.AF_INET:

                self._process_ipv4(
                    interface,
                    address
                )

            elif address.family == socket.AF_INET6:

                self._process_ipv6(
                    interface,
                    address
                )

            elif address.family == psutil.AF_LINK:

                interface.mac_address = (
                    self.normalize_mac_address(
                        address.address
                    )
                )

        except (ValueError, TypeError) as error:

            LOGGER.warning(
                "Invalid address on interface %s: %s",
                interface.name,
                error
            )

    def _process_ipv4(
        self,
        interface: NetworkInterface,
        address
    ) -> None:
        """Process an IPv4 interface address."""

        ip = str(
            ipaddress.IPv4Address(address.address)
        )

        if ip not in interface.ipv4_addresses:

            interface.ipv4_addresses.append(ip)

        if address.netmask:

            network = str(
                ipaddress.IPv4Network(
                    f"{ip}/{address.netmask}",
                    strict=False
                )
            )

            if network not in interface.ipv4_networks:

                interface.ipv4_networks.append(
                    network
                )

    def _process_ipv6(
        self,
        interface: NetworkInterface,
        address
    ) -> None:
        """Process an IPv6 interface address."""

        raw_address = address.address

        unscoped_address = raw_address.split(
            "%",
            1
        )[0]

        ip = str(
            ipaddress.IPv6Address(unscoped_address)
        )

        # Preserve the scope identifier when available.

        if "%" in raw_address:

            scope = raw_address.split("%", 1)[1]

            ip = f"{ip}%{scope}"

        if ip not in interface.ipv6_addresses:

            interface.ipv6_addresses.append(ip)

        if address.netmask:

            prefix = self.ipv6_prefix_length(
                address.netmask
            )

            network = str(
                ipaddress.IPv6Network(
                    f"{unscoped_address}/{prefix}",
                    strict=False
                )
            )

            if network not in interface.ipv6_networks:

                interface.ipv6_networks.append(
                    network
                )

    # ========================================================
    # ADDRESS UTILITIES
    # ========================================================

    @staticmethod
    def normalize_mac_address(value: str) -> str:
        """Normalize a six-byte MAC address."""

        if not value:
            return ""

        cleaned = (
            value.strip()
            .replace("-", "")
            .replace(":", "")
            .replace(".", "")
            .upper()
        )

        if len(cleaned) != 12:
            return ""

        if any(
            character not in "0123456789ABCDEF"
            for character in cleaned
        ):
            return ""

        if cleaned == "000000000000":
            return ""

        return ":".join(
            cleaned[index:index + 2]
            for index in range(0, 12, 2)
        )

    @staticmethod
    def ipv6_prefix_length(netmask: str) -> int:
        """Convert an IPv6 netmask into a prefix length."""

        netmask = str(netmask).strip()

        if netmask.startswith("/"):

            netmask = netmask[1:]

        if netmask.isdigit():

            prefix = int(netmask)

            if not 0 <= prefix <= 128:

                raise ValueError(
                    "Invalid IPv6 prefix length."
                )

            return prefix

        mask = int(
            ipaddress.IPv6Address(
                netmask.split("%", 1)[0]
            )
        )

        binary_mask = f"{mask:0128b}"

        if "01" in binary_mask:

            raise ValueError(
                "Non-contiguous IPv6 netmask."
            )

        return binary_mask.count("1")

    # ========================================================
    # INTERFACE CLASSIFICATION
    # ========================================================

    @staticmethod
    def classify_interface(
        interface: NetworkInterface
    ) -> str:
        """Classify an interface using naming heuristics."""

        name = interface.name.casefold()

        if (
            interface.is_loopback
            or name == "lo"
            or "loopback" in name
        ):

            return "Loopback"

        virtual_keywords = (
            "virtual",
            "vmware",
            "virtualbox",
            "vethernet",
            "hyper-v",
            "docker",
            "veth",
            "wsl",
            "tunnel",
            "tailscale",
            "wireguard",
            "openvpn",
            "vpn",
            "bridge",
        )

        if any(
            keyword in name
            for keyword in virtual_keywords
        ):

            return "Virtual"

        wireless_keywords = (
            "wi-fi",
            "wifi",
            "wireless",
            "wlan",
            "wlp",
        )

        if any(
            keyword in name
            for keyword in wireless_keywords
        ):

            return "Wireless"

        if "bluetooth" in name:

            return "Bluetooth"

        if (
            "ethernet" in name
            or name.startswith(
                ("eth", "enp", "eno", "ens")
            )
        ):

            return "Ethernet"

        return "Unknown"

    # ========================================================
    # INTERFACE RETRIEVAL
    # ========================================================

    def get_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:
        """Return all available network interfaces."""

        if refresh:

            return self.refresh()

        return list(self._interfaces)

    def get_interface(
        self,
        name: str,
        refresh: bool = True
    ) -> Optional[NetworkInterface]:
        """Retrieve an interface by its exact name."""

        if not isinstance(name, str) or not name.strip():

            raise ValueError(
                "Interface name is required."
            )

        interfaces = self.get_interfaces(
            refresh=refresh
        )

        for interface in interfaces:

            if interface.name == name:

                return interface

        return None

    def get_active_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:

        return [
            interface
            for interface in self.get_interfaces(refresh)
            if interface.is_up
        ]

    def get_inactive_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:

        return [
            interface
            for interface in self.get_interfaces(refresh)
            if not interface.is_up
        ]

    def get_wireless_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:

        return [
            interface
            for interface in self.get_interfaces(refresh)
            if interface.is_wireless
        ]

    def get_ethernet_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:

        return [
            interface
            for interface in self.get_interfaces(refresh)
            if interface.is_ethernet
        ]

    def get_virtual_interfaces(
        self,
        refresh: bool = True
    ) -> list[NetworkInterface]:

        return [
            interface
            for interface in self.get_interfaces(refresh)
            if interface.is_virtual
        ]

    # ========================================================
    # DISCOVERY INTERFACE SELECTION
    # ========================================================

    def get_discovery_interfaces(
        self,
        include_virtual: bool = False,
        refresh: bool = True
    ) -> list[NetworkInterface]:
        """Return interfaces suitable for IPv4 mDNS discovery."""

        interfaces = self.get_interfaces(
            refresh=refresh
        )

        eligible = []

        for interface in interfaces:

            if not interface.is_discovery_eligible:

                continue

            if (
                interface.is_virtual
                and not include_virtual
            ):

                continue

            if interface.interface_type == "Bluetooth":

                continue

            eligible.append(interface)

        return eligible

    def get_preferred_interface(
        self,
        include_virtual: bool = False,
        refresh: bool = True
    ) -> Optional[NetworkInterface]:
        """Suggest an eligible interface for user selection."""

        interfaces = self.get_discovery_interfaces(
            include_virtual=include_virtual,
            refresh=refresh
        )

        if not interfaces:

            return None

        priorities = {
            "Ethernet": 0,
            "Wireless": 1,
            "Unknown": 2,
            "Virtual": 3,
        }

        interfaces.sort(
            key=lambda interface: (
                priorities.get(
                    interface.interface_type,
                    4
                ),
                -interface.speed,
                interface.name.casefold(),
            )
        )

        return interfaces[0]

    def get_discovery_addresses(
        self,
        interface_name: str,
        refresh: bool = True
    ) -> list[str]:
        """Return IPv4 addresses for a selected interface."""

        interface = self.get_interface(
            interface_name,
            refresh=refresh
        )

        if interface is None:

            raise InterfaceManagerError(
                f"Interface not found: {interface_name}"
            )

        if not interface.is_discovery_eligible:

            raise InterfaceManagerError(
                "Selected interface is not eligible "
                "for IPv4 discovery."
            )

        addresses = []

        for address in interface.ipv4_addresses:

            ip = ipaddress.IPv4Address(address)

            if not (
                ip.is_loopback
                or ip.is_unspecified
                or ip.is_multicast
            ):

                addresses.append(address)

        LOGGER.info(
            "Selected discovery interface: %s | IPv4: %s | Networks: %s",
            interface.name, addresses, interface.ipv4_networks
        )
        return addresses

    def get_mdns_bindings(self, interface_name: str) -> dict:
        """Return the existing IPv4 bindings and a verified IPv6 interface index.

        Never fall back to all interfaces. Windows adapter names and socket
        interface names may differ; prefer the scope of the selected adapter.
        """
        ipv4 = self.get_discovery_addresses(interface_name)
        interface = self.get_interface(interface_name, refresh=False)
        ipv6 = [a for a in interface.ipv6_addresses
                if not (ipaddress.IPv6Address(a).is_loopback
                        or ipaddress.IPv6Address(a).is_unspecified
                        or ipaddress.IPv6Address(a).is_multicast)]
        index = None
        if ipv6:
            # A numeric scope on a link-local address identifies the adapter.
            scopes = {int(a.rsplit("%", 1)[1]) for a in ipv6
                      if ipaddress.IPv6Address(a).is_link_local
                      and "%" in a and a.rsplit("%", 1)[1].isdigit()
                      and int(a.rsplit("%", 1)[1]) > 0}
            if len(scopes) == 1:
                index = scopes.pop()
            elif not scopes:
                try:
                    index = socket.if_nametoindex(interface.name)
                except (OSError, ValueError):
                    # ifaddr is a dependency of Zeroconf. Match IPv4 addresses
                    # to find the adapter index if Windows uses another name.
                    try:
                        import ifaddr
                        matches = {adapter.index for adapter in ifaddr.get_adapters()
                                   if getattr(adapter, "index", None)
                                   and any(isinstance(ip.ip, str) and ip.ip in ipv4
                                           for ip in adapter.ips)}
                        if len(matches) == 1:
                            index = matches.pop()
                    except Exception as error:
                        LOGGER.debug("Adapter index lookup failed: %s", error)
        if not isinstance(index, int) or index <= 0:
            index = None
        if ipv6 and index is None:
            LOGGER.warning("IPv6 adapter index unavailable for %s; using IPv4.",
                           interface_name)
        return {"ipv4": ipv4, "ipv6": ipv6, "ipv6_index": index}

    def get_interface_diagnostics(self, interface_name: str) -> dict:
        """Report adapter configuration without sending network traffic."""
        interface = self.get_interface(interface_name)
        if interface is None:
            raise InterfaceManagerError(f"Interface not found: {interface_name}")
        data = interface.to_dict()
        data["discovery_addresses"] = (
            self.get_discovery_addresses(interface_name, refresh=False)
            if interface.is_discovery_eligible else []
        )
        data["warnings"] = []
        if not interface.is_up:
            data["warnings"].append("Interface is inactive.")
        if not interface.has_ipv4:
            data["warnings"].append("No IPv4 address configured.")
        if interface.is_virtual:
            data["warnings"].append("Virtual adapter; verify network selection.")
        if any(ipaddress.IPv4Address(a).is_link_local for a in interface.ipv4_addresses):
            data["warnings"].append("IPv4 link-local address present; verify connectivity.")
        if not interface.ipv4_networks:
            data["warnings"].append("No IPv4 subnet information available.")
        return data

    def get_matching_interfaces(self, target_address: str) -> list[NetworkInterface]:
        """Compare a known IPv4 address against configured local subnets."""
        target = ipaddress.IPv4Address(target_address)
        return [
            interface for interface in self.get_discovery_interfaces()
            if any(target in ipaddress.IPv4Network(network)
                   for network in interface.ipv4_networks)
        ]

    # ========================================================
    # LOCAL NETWORK INFORMATION
    # ========================================================

    @staticmethod
    def get_hostname() -> str:
        """Return the local computer hostname."""

        return socket.gethostname()

    def get_local_ipv4_addresses(
        self,
        refresh: bool = True
    ) -> list[str]:
        """Return unique local IPv4 interface addresses."""

        addresses = set()

        for interface in self.get_interfaces(refresh):

            addresses.update(
                interface.ipv4_addresses
            )

        return sorted(
            addresses,
            key=ipaddress.IPv4Address
        )

    def get_local_ipv6_addresses(
        self,
        refresh: bool = True
    ) -> list[str]:
        """Return unique local IPv6 interface addresses."""

        addresses = set()

        for interface in self.get_interfaces(refresh):

            addresses.update(
                interface.ipv6_addresses
            )

        return sorted(addresses)

    def get_local_networks(
        self,
        refresh: bool = True
    ) -> list[str]:
        """Return networks configured on local interfaces."""

        networks = set()

        for interface in self.get_interfaces(refresh):

            networks.update(
                interface.ipv4_networks
            )

            networks.update(
                interface.ipv6_networks
            )

        return sorted(networks)

    def is_local_address(
        self,
        address: str,
        refresh: bool = True
    ) -> bool:
        """Determine whether an address belongs to this PC."""

        target = ipaddress.ip_address(
            address.split("%", 1)[0]
        )

        for interface in self.get_interfaces(refresh):

            addresses = (
                interface.ipv4_addresses
                + interface.ipv6_addresses
            )

            for local_address in addresses:

                local_ip = ipaddress.ip_address(
                    local_address.split("%", 1)[0]
                )

                if target == local_ip:

                    return True

        return False

    # ========================================================
    # INTERFACE STATISTICS
    # ========================================================

    def get_interface_statistics(
        self,
        refresh: bool = True
    ) -> dict:
        """Return summary statistics for local interfaces."""

        interfaces = self.get_interfaces(
            refresh=refresh
        )

        return {
            "total_interfaces": len(interfaces),

            "active_interfaces": sum(
                interface.is_up
                for interface in interfaces
            ),

            "inactive_interfaces": sum(
                not interface.is_up
                for interface in interfaces
            ),

            "wireless_interfaces": sum(
                interface.is_wireless
                for interface in interfaces
            ),

            "ethernet_interfaces": sum(
                interface.is_ethernet
                for interface in interfaces
            ),

            "virtual_interfaces": sum(
                interface.is_virtual
                for interface in interfaces
            ),

            "loopback_interfaces": sum(
                interface.is_loopback
                for interface in interfaces
            ),

            "ipv4_interfaces": sum(
                interface.has_ipv4
                for interface in interfaces
            ),

            "ipv6_interfaces": sum(
                interface.has_ipv6
                for interface in interfaces
            ),

            "discovery_interfaces": len(
                self.get_discovery_interfaces(
                    refresh=False
                )
            ),
        }

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def get_interface_data(
        self,
        refresh: bool = True
    ) -> list[dict]:
        """Return serialized interface information."""

        return [
            interface.to_dict()
            for interface in self.get_interfaces(refresh)
        ]

    def get_network_summary(self) -> dict:
        """Return local network information for the GUI."""

        self.refresh()

        preferred = self.get_preferred_interface(
            refresh=False
        )

        return {
            "hostname": self.get_hostname(),

            "statistics":
                self.get_interface_statistics(
                    refresh=False
                ),

            "interfaces":
                self.get_interface_data(
                    refresh=False
                ),

            "ipv4_addresses":
                self.get_local_ipv4_addresses(
                    refresh=False
                ),

            "ipv6_addresses":
                self.get_local_ipv6_addresses(
                    refresh=False
                ),

            "networks":
                self.get_local_networks(
                    refresh=False
                ),

            "preferred_interface": (
                preferred.to_dict()
                if preferred is not None
                else None
            ),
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

    manager = InterfaceManager()

    print("\nCIRCUITVAULT NETWORK INTERFACE MANAGER")
    print("=" * 60)

    print(
        f"\nHostname: {manager.get_hostname()}"
    )

    print("\nAVAILABLE INTERFACES")

    for interface in manager.get_interfaces():

        print(f"\n{interface}")

        print(
            f"  IPv4: {interface.ipv4_addresses}"
        )

        print(
            f"  IPv6: {interface.ipv6_addresses}"
        )

        print(
            f"  MAC: {interface.mac_address}"
        )

        print(
            f"  Networks: {interface.ipv4_networks}"
        )

        print(
            f"  MTU: {interface.mtu}"
        )

    print("\nINTERFACE STATISTICS")

    pprint(
        manager.get_interface_statistics(
            refresh=False
        )
    )

    print("\nPREFERRED INTERFACE")

    preferred = manager.get_preferred_interface(
        refresh=False
    )

    print(
        preferred
        if preferred is not None
        else "No eligible interface found."
    )

    target = input("\nKnown device IPv4 address (optional): ").strip()
    if target:
        try:
            matches = manager.get_matching_interfaces(target)
            if not matches:
                print("No eligible adapter has a matching configured subnet.")
            for interface in matches:
                pprint(manager.get_interface_diagnostics(interface.name))
        except ValueError as error:
            print(f"Invalid IPv4 address: {error}")
