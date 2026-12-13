"""
CircuitVault - Device Model
Version: 0.3.0

Responsibilities:
    - Represent registered electronic devices
    - Validate device information
    - Support network and USB connections
    - Manage discovery status
    - Store device identification information
    - Support database serialization
    - Maintain discovery timestamps
"""

import ipaddress
import re

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Mapping, Any


# ============================================================
# DEVICE ENUMERATIONS
# ============================================================

class DeviceType(str, Enum):
    """Supported device classifications."""

    RASPBERRY_PI = "Raspberry Pi"
    RASPBERRY_PI_PICO = "Raspberry Pi Pico"
    ESP32 = "ESP32"
    ESP8266 = "ESP8266"
    ARDUINO = "Arduino"
    MICROCONTROLLER = "Microcontroller"
    SINGLE_BOARD_COMPUTER = "Single Board Computer"
    SENSOR = "Sensor"
    COMPUTER = "Computer"
    NETWORK_DEVICE = "Network Device"
    OTHER = "Other"
    UNKNOWN = "Unknown"


class ConnectionType(str, Enum):
    """Supported device connection types."""

    MANUAL = "Manual"
    NETWORK = "Network"
    USB = "USB"


class DiscoveryMethod(str, Enum):
    """Supported device discovery methods."""

    MANUAL = "Manual"
    MDNS = "mDNS"
    SERIAL = "Serial"


class DeviceStatus(str, Enum):
    """Supported device discovery statuses."""

    ONLINE = "Online"
    OFFLINE = "Offline"
    UNKNOWN = "Unknown"


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def utc_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def normalize_text(value) -> str:
    """Normalize an optional text value."""

    if value is None:
        return ""

    return str(value).strip()


def normalize_enum(value, enum_class):
    """Convert a string into a supported enumeration."""

    if isinstance(value, enum_class):
        return value

    normalized = normalize_text(value).casefold()

    for member in enum_class:

        if member.value.casefold() == normalized:
            return member

    raise ValueError(
        f"Invalid {enum_class.__name__}: {value}"
    )


# ============================================================
# DEVICE MODEL
# ============================================================

@dataclass
class Device:
    """Represent a registered CircuitVault device."""

    name: str

    device_type: str = DeviceType.UNKNOWN.value

    id: Optional[int] = None

    # Legacy device properties.

    hostname: str = ""

    ip_address: str = ""

    mac_address: str = ""

    status: str = "Offline"

    last_seen: Optional[str] = None

    created_at: Optional[str] = None

    # Device identification.

    manufacturer: str = ""

    model: str = ""

    # Connection and discovery.

    connection_type: ConnectionType = ConnectionType.MANUAL

    discovery_method: DiscoveryMethod = DiscoveryMethod.MANUAL

    discovery_status: DeviceStatus = DeviceStatus.UNKNOWN

    # Network service information.

    service_name: str = ""

    service_type: str = ""

    port: Optional[int] = None

    # USB device information.

    serial_port: str = ""

    serial_number: str = ""

    vendor_id: Optional[int] = None

    product_id: Optional[int] = None

    # Discovery timestamps.

    first_discovered: Optional[str] = None

    last_discovered: Optional[str] = None

    updated_at: Optional[str] = None

    # Additional information.

    notes: str = ""

    # ========================================================
    # INITIALIZATION
    # ========================================================

    def __post_init__(self) -> None:
        """Normalize and validate device information."""

        self.normalize()

        self.validate()

    # ========================================================
    # NORMALIZATION
    # ========================================================

    def normalize(self) -> None:
        """Normalize device fields."""

        text_fields = (
            "name",
            "device_type",
            "hostname",
            "ip_address",
            "mac_address",
            "manufacturer",
            "model",
            "service_name",
            "service_type",
            "serial_port",
            "serial_number",
            "notes",
        )

        for field_name in text_fields:

            setattr(
                self,
                field_name,
                normalize_text(
                    getattr(self, field_name)
                )
            )

        if not self.device_type:
            self.device_type = DeviceType.UNKNOWN.value

        self.connection_type = normalize_enum(
            self.connection_type,
            ConnectionType
        )

        self.discovery_method = normalize_enum(
            self.discovery_method,
            DiscoveryMethod
        )

        self.discovery_status = normalize_enum(
            self.discovery_status,
            DeviceStatus
        )

        self.status = normalize_text(
            self.status
        ).title()

        self.hostname = self.hostname.rstrip(".")

        if self.ip_address:

            self.ip_address = str(
                ipaddress.ip_address(self.ip_address)
            )

        if self.mac_address:

            self.mac_address = self.normalize_mac_address(
                self.mac_address
            )

        timestamp_fields = (
            "last_seen",
            "created_at",
            "first_discovered",
            "last_discovered",
            "updated_at",
        )

        for field_name in timestamp_fields:

            value = getattr(self, field_name)

            setattr(
                self,
                field_name,
                normalize_text(value) or None
            )

    # ========================================================
    # VALIDATION
    # ========================================================

    def validate(self) -> None:
        """Validate all device information."""

        if not self.name:

            raise ValueError(
                "Device name is required."
            )

        if not self.device_type:

            raise ValueError(
                "Device type is required."
            )

        self.validate_id()

        self.validate_ip_address()

        self.validate_mac_address()

        self.validate_port()

        self.validate_usb_identifiers()

        self.validate_connection_type()

        self.validate_discovery_method()

        self.validate_status()

        self.validate_timestamps()

    def validate_id(self) -> None:
        """Validate the database identifier."""

        if self.id is None:
            return

        if type(self.id) is not int or self.id <= 0:

            raise ValueError(
                "Device ID must be a positive integer."
            )

    def validate_ip_address(self) -> None:
        """Validate IPv4 or IPv6 addresses."""

        if not self.ip_address:
            return

        try:

            ipaddress.ip_address(self.ip_address)

        except ValueError as error:

            raise ValueError(
                f"Invalid IP address: {self.ip_address}"
            ) from error

    def validate_mac_address(self) -> None:
        """Validate the device MAC address."""

        if not self.mac_address:
            return

        pattern = (
            r"^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}$"
        )

        if not re.fullmatch(
            pattern,
            self.mac_address
        ):

            raise ValueError(
                "Invalid MAC address."
            )

    def validate_port(self) -> None:
        """Validate the optional network service port."""

        if self.port is None:
            return

        if (
            type(self.port) is not int
            or not 1 <= self.port <= 65535
        ):

            raise ValueError(
                "Port must be between 1 and 65535."
            )

    def validate_usb_identifiers(self) -> None:
        """Validate USB vendor and product identifiers."""

        identifiers = (
            ("Vendor ID", self.vendor_id),
            ("Product ID", self.product_id),
        )

        for label, value in identifiers:

            if value is None:
                continue

            if (
                type(value) is not int
                or not 0 <= value <= 65535
            ):

                raise ValueError(
                    f"{label} must be between 0 and 65535."
                )

    def validate_connection_type(self) -> None:
        """Validate the connection type."""

        if not isinstance(
            self.connection_type,
            ConnectionType
        ):

            raise ValueError(
                "Invalid connection type."
            )

    def validate_discovery_method(self) -> None:
        """Validate the discovery method and connection."""

        if not isinstance(
            self.discovery_method,
            DiscoveryMethod
        ):

            raise ValueError(
                "Invalid discovery method."
            )

        if (
            self.discovery_method == DiscoveryMethod.MDNS
            and self.connection_type != ConnectionType.NETWORK
        ):

            raise ValueError(
                "mDNS discovery requires a network connection."
            )

        if (
            self.discovery_method == DiscoveryMethod.SERIAL
            and self.connection_type != ConnectionType.USB
        ):

            raise ValueError(
                "Serial discovery requires a USB connection."
            )

    def validate_status(self) -> None:
        """Validate legacy and discovery statuses."""

        if self.status not in ("Online", "Offline"):

            raise ValueError(
                "Legacy status must be Online or Offline."
            )

        if not isinstance(
            self.discovery_status,
            DeviceStatus
        ):

            raise ValueError(
                "Invalid discovery status."
            )

    def validate_timestamps(self) -> None:
        """Validate optional ISO-compatible timestamps."""

        timestamp_fields = (
            "last_seen",
            "created_at",
            "first_discovered",
            "last_discovered",
            "updated_at",
        )

        for field_name in timestamp_fields:

            value = getattr(self, field_name)

            if value is None:
                continue

            try:

                datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )

            except (ValueError, TypeError) as error:

                raise ValueError(
                    f"Invalid timestamp for {field_name}."
                ) from error

    # ========================================================
    # MAC ADDRESS NORMALIZATION
    # ========================================================

    @staticmethod
    def normalize_mac_address(value: str) -> str:
        """Convert a MAC address to colon-separated format."""

        value = normalize_text(value)

        if not value:
            return ""

        cleaned = (
            value.replace(":", "")
            .replace("-", "")
            .replace(".", "")
            .upper()
        )

        if not re.fullmatch(
            r"[0-9A-F]{12}",
            cleaned
        ):

            raise ValueError(
                "Invalid MAC address."
            )

        return ":".join(
            cleaned[index:index + 2]
            for index in range(0, 12, 2)
        )

    # ========================================================
    # DEVICE PROPERTIES
    # ========================================================

    @property
    def is_online(self) -> bool:
        """Return whether the device was recorded as online."""

        return self.discovery_status == DeviceStatus.ONLINE

    @property
    def is_offline(self) -> bool:
        """Return whether the device was recorded as offline."""

        return self.discovery_status == DeviceStatus.OFFLINE

    @property
    def is_unknown(self) -> bool:
        """Return whether connectivity is unknown."""

        return self.discovery_status == DeviceStatus.UNKNOWN

    @property
    def is_network_device(self) -> bool:
        """Return whether the device uses a network connection."""

        return self.connection_type == ConnectionType.NETWORK

    @property
    def is_usb_device(self) -> bool:
        """Return whether the device uses a USB connection."""

        return self.connection_type == ConnectionType.USB

    @property
    def is_manual_device(self) -> bool:
        """Return whether the device uses manual registration."""

        return self.connection_type == ConnectionType.MANUAL

    @property
    def is_discovered(self) -> bool:
        """Return whether a discovery timestamp exists."""

        return self.first_discovered is not None

    @property
    def is_registered(self) -> bool:
        """Return whether the device has a database ID."""

        return self.id is not None

    @property
    def is_ipv4(self) -> bool:
        """Return whether the device has an IPv4 address."""

        if not self.ip_address:
            return False

        return isinstance(
            ipaddress.ip_address(self.ip_address),
            ipaddress.IPv4Address
        )

    @property
    def is_ipv6(self) -> bool:
        """Return whether the device has an IPv6 address."""

        if not self.ip_address:
            return False

        return isinstance(
            ipaddress.ip_address(self.ip_address),
            ipaddress.IPv6Address
        )

    # ========================================================
    # DISPLAY PROPERTIES
    # ========================================================

    @property
    def display_name(self) -> str:
        """Return the device name and optional model."""

        if (
            self.model
            and self.model.casefold() not in self.name.casefold()
        ):

            return f"{self.name} ({self.model})"

        return self.name

    @property
    def display_address(self) -> str:
        """Return the most relevant connection address."""

        if self.is_usb_device:

            return self.serial_port or "USB"

        if self.ip_address:

            if self.port is not None:

                if self.is_ipv6:

                    return f"[{self.ip_address}]:{self.port}"

                return f"{self.ip_address}:{self.port}"

            return self.ip_address

        if self.hostname:

            return self.hostname

        return "Not available"

    @property
    def vendor_id_hex(self) -> str:
        """Return the USB vendor ID in hexadecimal format."""

        if self.vendor_id is None:
            return ""

        return f"0x{self.vendor_id:04X}"

    @property
    def product_id_hex(self) -> str:
        """Return the USB product ID in hexadecimal format."""

        if self.product_id is None:
            return ""

        return f"0x{self.product_id:04X}"

    @property
    def usb_identifier(self) -> str:
        """Return a formatted USB VID/PID identifier."""

        if (
            self.vendor_id is None
            or self.product_id is None
        ):

            return ""

        return (
            f"{self.vendor_id:04X}:"
            f"{self.product_id:04X}"
        )

    @property
    def status_label(self) -> str:
        """Return the discovery status for GUI display."""

        return self.discovery_status.value

    # ========================================================
    # DEVICE IDENTITY
    # ========================================================

    @property
    def identity_key(self) -> str:
        """Return a candidate identity for duplicate matching."""

        if self.is_usb_device:

            if self.serial_number:

                return (
                    f"usb:{self.usb_identifier}:"
                    f"{self.serial_number}"
                )

            if self.serial_port:

                return (
                    f"usb-port:"
                    f"{self.serial_port.casefold()}"
                )

        if self.mac_address:

            return f"mac:{self.mac_address}"

        if self.hostname:

            return (
                f"hostname:"
                f"{self.hostname.casefold()}"
            )

        if self.service_name and self.service_type:

            return (
                f"service:"
                f"{self.service_type.casefold()}:"
                f"{self.service_name.casefold()}"
            )

        if self.ip_address:

            return f"ip:{self.ip_address}"

        return (
            f"manual:"
            f"{self.device_type.casefold()}:"
            f"{self.name.casefold()}"
        )

    # ========================================================
    # STATUS MANAGEMENT
    # ========================================================

    def mark_online(
        self,
        timestamp: Optional[str] = None
    ) -> None:
        """Record a positive device observation."""

        timestamp = timestamp or utc_timestamp()

        datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        self.discovery_status = DeviceStatus.ONLINE

        self.status = "Online"

        self.last_seen = timestamp

        self.updated_at = timestamp

    def mark_offline(self) -> None:
        """Record an explicitly established offline status."""

        self.discovery_status = DeviceStatus.OFFLINE

        self.status = "Offline"

        self.updated_at = utc_timestamp()

    def mark_unknown(self) -> None:
        """Record an unknown connectivity status."""

        self.discovery_status = DeviceStatus.UNKNOWN

        # The legacy status field has no Unknown value.
        # Preserve the last recorded legacy status.

        self.updated_at = utc_timestamp()

    def record_discovery(
        self,
        timestamp: Optional[str] = None
    ) -> None:
        """Record a successful device discovery."""

        if self.discovery_method == DiscoveryMethod.MANUAL:

            raise ValueError(
                "A discovery method must be assigned first."
            )

        timestamp = timestamp or utc_timestamp()

        datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        if self.first_discovered is None:

            self.first_discovered = timestamp

        self.last_discovered = timestamp

        self.mark_online(timestamp)

    # ========================================================
    # FACTORY METHODS
    # ========================================================

    @classmethod
    def create_network_device(
        cls,
        name: str,
        device_type: str = DeviceType.UNKNOWN.value,
        hostname: str = "",
        ip_address: str = "",
        mac_address: str = "",
        manufacturer: str = "",
        model: str = "",
        service_name: str = "",
        service_type: str = "",
        port: Optional[int] = None,
        notes: str = ""
    ) -> "Device":
        """Create a device from an observed mDNS service."""

        if not any(
            normalize_text(value)
            for value in (
                hostname,
                ip_address,
                service_name,
            )
        ):

            raise ValueError(
                "Network identification is required."
            )

        device = cls(
            name=name,
            device_type=device_type,
            hostname=hostname,
            ip_address=ip_address,
            mac_address=mac_address,
            manufacturer=manufacturer,
            model=model,
            connection_type=ConnectionType.NETWORK,
            discovery_method=DiscoveryMethod.MDNS,
            service_name=service_name,
            service_type=service_type,
            port=port,
            notes=notes,
        )

        device.record_discovery()

        return device

    @classmethod
    def create_usb_device(
        cls,
        name: str,
        serial_port: str,
        device_type: str = DeviceType.UNKNOWN.value,
        manufacturer: str = "",
        model: str = "",
        serial_number: str = "",
        vendor_id: Optional[int] = None,
        product_id: Optional[int] = None,
        notes: str = ""
    ) -> "Device":
        """Create a device from an observed USB serial port."""

        if not normalize_text(serial_port):

            raise ValueError(
                "Serial port is required."
            )

        device = cls(
            name=name,
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            connection_type=ConnectionType.USB,
            discovery_method=DiscoveryMethod.SERIAL,
            serial_port=serial_port,
            serial_number=serial_number,
            vendor_id=vendor_id,
            product_id=product_id,
            notes=notes,
        )

        device.record_discovery()

        return device

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:
        """Convert the device into a dictionary."""

        data = asdict(self)

        data["connection_type"] = (
            self.connection_type.value
        )

        data["discovery_method"] = (
            self.discovery_method.value
        )

        data["discovery_status"] = (
            self.discovery_status.value
        )

        return data

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "Device":
        """Construct a device from a dictionary or SQLite row."""

        data = dict(data)

        return cls(
            id=data.get("id"),
            name=data.get("name", ""),
            device_type=data.get(
                "device_type",
                DeviceType.UNKNOWN.value
            ),
            hostname=data.get("hostname", ""),
            ip_address=data.get("ip_address", ""),
            mac_address=data.get("mac_address", ""),
            status=data.get("status", "Offline"),
            last_seen=data.get("last_seen"),
            created_at=data.get("created_at"),
            manufacturer=data.get("manufacturer", ""),
            model=data.get("model", ""),
            connection_type=data.get(
                "connection_type",
                ConnectionType.MANUAL.value
            ),
            discovery_method=data.get(
                "discovery_method",
                DiscoveryMethod.MANUAL.value
            ),
            discovery_status=data.get(
                "discovery_status",
                DeviceStatus.UNKNOWN.value
            ),
            service_name=data.get("service_name", ""),
            service_type=data.get("service_type", ""),
            port=data.get("port"),
            serial_port=data.get("serial_port", ""),
            serial_number=data.get("serial_number", ""),
            vendor_id=data.get("vendor_id"),
            product_id=data.get("product_id"),
            first_discovered=data.get("first_discovered"),
            last_discovered=data.get("last_discovered"),
            updated_at=data.get("updated_at"),
            notes=data.get("notes", ""),
        )

    def to_database_dict(self) -> dict:
        """Return fields suitable for database persistence."""

        self.normalize()

        self.validate()

        data = self.to_dict()

        # Database-generated fields.

        data.pop("id", None)

        data.pop("created_at", None)

        return data

    # ========================================================
    # STRING REPRESENTATION
    # ========================================================

    def __str__(self) -> str:
        """Return a readable device representation."""

        return (
            f"{self.display_name} | "
            f"{self.device_type} | "
            f"{self.connection_type.value} | "
            f"{self.display_address} | "
            f"{self.discovery_status.value}"
        )