"""
CircuitVault - Discovered Device Model
Version: 0.3.0

Responsibilities:
    - Represent temporary device discovery results
    - Validate network and USB device information
    - Store classification confidence
    - Store discovery metadata
    - Generate candidate device identity keys
    - Convert discovered devices into registered devices
    - Support discovery history serialization
"""

import json
import math

from copy import deepcopy
from dataclasses import dataclass, field, asdict
from typing import Optional, Mapping, Any

from models.device import (
    Device,
    DeviceType,
    ConnectionType,
    DiscoveryMethod,
    DeviceStatus,
    normalize_text,
    normalize_enum,
    utc_timestamp,
)


# ============================================================
# DISCOVERED DEVICE MODEL
# ============================================================

@dataclass
class DiscoveredDevice:
    """Represent a device observed during discovery."""

    name: str

    connection_type: ConnectionType

    discovery_method: DiscoveryMethod

    device_type: str = DeviceType.UNKNOWN.value

    # Device identification.

    manufacturer: str = ""

    model: str = ""

    # Network identification.

    hostname: str = ""

    ip_address: str = ""

    mac_address: str = ""

    service_name: str = ""

    service_type: str = ""

    port: Optional[int] = None

    # USB identification.

    serial_port: str = ""

    serial_number: str = ""

    vendor_id: Optional[int] = None

    product_id: Optional[int] = None

    # Classification information.

    classification_confidence: float = 0.0

    # Discovery information.

    discovered_at: str = field(
        default_factory=utc_timestamp
    )

    metadata: dict = field(
        default_factory=dict
    )

    registered_device_id: Optional[int] = None

    # ========================================================
    # INITIALIZATION
    # ========================================================

    def __post_init__(self) -> None:
        """Normalize and validate discovery information."""

        self.normalize()
        self.validate()

    # ========================================================
    # NORMALIZATION
    # ========================================================

    def normalize(self) -> None:
        """Normalize discovery fields."""

        if isinstance(self.device_type, DeviceType):
            self.device_type = self.device_type.value

        self.connection_type = normalize_enum(
            self.connection_type,
            ConnectionType
        )

        self.discovery_method = normalize_enum(
            self.discovery_method,
            DiscoveryMethod
        )

        # Reuse the registered device model's normalization.

        device = self._build_device()

        normalized_fields = (
            "name",
            "device_type",
            "manufacturer",
            "model",
            "hostname",
            "ip_address",
            "mac_address",
            "service_name",
            "service_type",
            "serial_port",
            "serial_number",
        )

        for field_name in normalized_fields:

            setattr(
                self,
                field_name,
                getattr(device, field_name)
            )

        self.discovered_at = normalize_text(
            self.discovered_at
        )

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            raise ValueError(
                "Discovery metadata must be a dictionary."
            )

        self.metadata = deepcopy(self.metadata)

        if isinstance(
            self.classification_confidence,
            bool
        ):
            raise ValueError(
                "Classification confidence must be numeric."
            )

        try:

            self.classification_confidence = float(
                self.classification_confidence
            )

        except (ValueError, TypeError, OverflowError) as error:

            raise ValueError(
                "Invalid classification confidence."
            ) from error

    # ========================================================
    # VALIDATION
    # ========================================================

    def validate(self) -> None:
        """Validate all discovery information."""

        self._build_device()

        self.validate_connection()

        self.validate_confidence()

        self.validate_metadata()

        self.validate_registration()

        if not self.discovered_at:
            raise ValueError(
                "Discovery timestamp is required."
            )

    def validate_connection(self) -> None:
        """Validate discovery method and connection type."""

        if self.connection_type == ConnectionType.NETWORK:

            if self.discovery_method != DiscoveryMethod.MDNS:

                raise ValueError(
                    "Network discovery requires mDNS."
                )

            if not any((
                self.hostname,
                self.ip_address,
                self.service_name,
            )):

                raise ValueError(
                    "Network identification is required."
                )

        elif self.connection_type == ConnectionType.USB:

            if self.discovery_method != DiscoveryMethod.SERIAL:

                raise ValueError(
                    "USB discovery requires the Serial method."
                )

            if not self.serial_port:

                raise ValueError(
                    "USB discovery requires a serial port."
                )

        else:

            raise ValueError(
                "Discovered devices must use Network or USB."
            )

    def validate_confidence(self) -> None:
        """Validate classification confidence."""

        confidence = self.classification_confidence

        if not math.isfinite(confidence):

            raise ValueError(
                "Classification confidence must be finite."
            )

        if not 0.0 <= confidence <= 1.0:

            raise ValueError(
                "Classification confidence must be "
                "between 0.0 and 1.0."
            )

    def validate_metadata(self) -> None:
        """Ensure metadata can be stored as JSON."""

        if not isinstance(self.metadata, dict):

            raise ValueError(
                "Discovery metadata must be a dictionary."
            )

        try:

            json.dumps(
                self.metadata,
                allow_nan=False
            )

        except (TypeError, ValueError, OverflowError) as error:

            raise ValueError(
                "Discovery metadata must be JSON serializable."
            ) from error

    def validate_registration(self) -> None:
        """Validate the optional registered device ID."""

        if self.registered_device_id is None:
            return

        if (
            type(self.registered_device_id) is not int
            or self.registered_device_id <= 0
        ):

            raise ValueError(
                "Registered device ID must be "
                "a positive integer."
            )

    # ========================================================
    # INTERNAL DEVICE CONSTRUCTION
    # ========================================================

    def _build_device(self) -> Device:
        """Construct a Device for shared field validation."""

        return Device(
            id=self.registered_device_id,
            name=self.name,
            device_type=self.device_type,
            manufacturer=self.manufacturer,
            model=self.model,
            hostname=self.hostname,
            ip_address=self.ip_address,
            mac_address=self.mac_address,
            connection_type=self.connection_type,
            discovery_method=self.discovery_method,
            service_name=self.service_name,
            service_type=self.service_type,
            port=self.port,
            serial_port=self.serial_port,
            serial_number=self.serial_number,
            vendor_id=self.vendor_id,
            product_id=self.product_id,
            discovery_status=DeviceStatus.ONLINE,
            status="Online",
            last_seen=self.discovered_at,
            first_discovered=self.discovered_at,
            last_discovered=self.discovered_at,
            updated_at=self.discovered_at,
        )

    # ========================================================
    # CONNECTION PROPERTIES
    # ========================================================

    @property
    def is_network_device(self) -> bool:
        """Return whether this is a network device."""

        return (
            self.connection_type == ConnectionType.NETWORK
        )

    @property
    def is_usb_device(self) -> bool:
        """Return whether this is a USB device."""

        return (
            self.connection_type == ConnectionType.USB
        )

    @property
    def is_registered(self) -> bool:
        """Return whether a registered device is associated."""

        return self.registered_device_id is not None

    @property
    def is_classified(self) -> bool:
        """Return whether a device classification is available."""

        return (
            self.device_type.casefold()
            != DeviceType.UNKNOWN.value.casefold()
        )

    # ========================================================
    # CLASSIFICATION PROPERTIES
    # ========================================================

    @property
    def confidence_percentage(self) -> float:
        """Return classification confidence as a percentage."""

        return round(
            self.classification_confidence * 100,
            2
        )

    @property
    def confidence_label(self) -> str:
        """Return a descriptive confidence label."""

        if self.classification_confidence >= 0.90:
            return "Very High"

        if self.classification_confidence >= 0.75:
            return "High"

        if self.classification_confidence >= 0.50:
            return "Medium"

        if self.classification_confidence > 0.0:
            return "Low"

        return "Unknown"

    # ========================================================
    # DISPLAY PROPERTIES
    # ========================================================

    @property
    def display_name(self) -> str:
        """Return the device display name."""

        return self._build_device().display_name

    @property
    def display_address(self) -> str:
        """Return the network address or serial port."""

        return self._build_device().display_address

    @property
    def identity_key(self) -> str:
        """Return a candidate device identity key."""

        return self._build_device().identity_key

    @property
    def usb_identifier(self) -> str:
        """Return the USB VID/PID identifier."""

        return self._build_device().usb_identifier

    @property
    def registration_status(self) -> str:
        """Return the registration status for GUI display."""

        return (
            "Registered"
            if self.is_registered
            else "Not Registered"
        )

    # ========================================================
    # CLASSIFICATION MANAGEMENT
    # ========================================================

    def set_classification(
        self,
        device_type: str,
        confidence: float,
        manufacturer: Optional[str] = None,
        model: Optional[str] = None
    ) -> None:
        """Update the device classification."""

        if isinstance(device_type, DeviceType):
            device_type = device_type.value

        device_type = (
            normalize_text(device_type)
            or DeviceType.UNKNOWN.value
        )

        if isinstance(confidence, bool):

            raise ValueError(
                "Classification confidence must be numeric."
            )

        confidence = float(confidence)

        if (
            not math.isfinite(confidence)
            or not 0.0 <= confidence <= 1.0
        ):

            raise ValueError(
                "Classification confidence must be "
                "between 0.0 and 1.0."
            )

        self.device_type = device_type

        self.classification_confidence = confidence

        if manufacturer is not None:

            self.manufacturer = normalize_text(
                manufacturer
            )

        if model is not None:

            self.model = normalize_text(model)

    # ========================================================
    # METADATA MANAGEMENT
    # ========================================================

    def add_metadata(
        self,
        key: str,
        value: Any
    ) -> None:
        """Add a JSON-compatible metadata value."""

        key = normalize_text(key)

        if not key:

            raise ValueError(
                "Metadata key cannot be empty."
            )

        # Validate before modifying the model.

        json.dumps(
            value,
            allow_nan=False
        )

        self.metadata[key] = deepcopy(value)

    def get_metadata(
        self,
        key: str,
        default=None
    ) -> Any:
        """Retrieve a metadata value."""

        return deepcopy(
            self.metadata.get(key, default)
        )

    def remove_metadata(
        self,
        key: str
    ) -> None:
        """Remove a metadata value."""

        self.metadata.pop(key, None)

    def get_metadata_json(self) -> str:
        """Serialize metadata for database storage."""

        self.validate_metadata()

        return json.dumps(
            self.metadata,
            ensure_ascii=False,
            allow_nan=False
        )

    # ========================================================
    # REGISTRATION MANAGEMENT
    # ========================================================

    def mark_registered(
        self,
        device_id: int
    ) -> None:
        """Associate the observation with a registered device."""

        if type(device_id) is not int or device_id <= 0:

            raise ValueError(
                "Device ID must be a positive integer."
            )

        self.registered_device_id = device_id

    def clear_registration(self) -> None:
        """Remove the registered device association."""

        self.registered_device_id = None

    def to_device(
        self,
        notes: str = ""
    ) -> Device:
        """Convert this observation into a Device model."""

        self.normalize()
        self.validate()

        device = self._build_device()

        device.notes = normalize_text(notes)

        return device

    # ========================================================
    # FACTORY METHODS
    # ========================================================

    @classmethod
    def from_mdns(
        cls,
        name: str,
        hostname: str = "",
        ip_address: str = "",
        service_name: str = "",
        service_type: str = "",
        port: Optional[int] = None,
        metadata: Optional[dict] = None,
        device_type: str = DeviceType.UNKNOWN.value,
        manufacturer: str = "",
        model: str = "",
        classification_confidence: float = 0.0
    ) -> "DiscoveredDevice":
        """Create a discovery result from an mDNS observation."""

        return cls(
            name=name,
            connection_type=ConnectionType.NETWORK,
            discovery_method=DiscoveryMethod.MDNS,
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            hostname=hostname,
            ip_address=ip_address,
            service_name=service_name,
            service_type=service_type,
            port=port,
            metadata=(
                metadata if metadata is not None else {}
            ),
            classification_confidence=(
                classification_confidence
            ),
        )

    @classmethod
    def from_serial(
        cls,
        name: str,
        serial_port: str,
        manufacturer: str = "",
        model: str = "",
        serial_number: str = "",
        vendor_id: Optional[int] = None,
        product_id: Optional[int] = None,
        metadata: Optional[dict] = None,
        device_type: str = DeviceType.UNKNOWN.value,
        classification_confidence: float = 0.0
    ) -> "DiscoveredDevice":
        """Create a result from USB serial enumeration."""

        return cls(
            name=name,
            connection_type=ConnectionType.USB,
            discovery_method=DiscoveryMethod.SERIAL,
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            serial_port=serial_port,
            serial_number=serial_number,
            vendor_id=vendor_id,
            product_id=product_id,
            metadata=(
                metadata if metadata is not None else {}
            ),
            classification_confidence=(
                classification_confidence
            ),
        )

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:
        """Convert the discovery result into a dictionary."""

        data = asdict(self)

        data["connection_type"] = (
            self.connection_type.value
        )

        data["discovery_method"] = (
            self.discovery_method.value
        )

        return data

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "DiscoveredDevice":
        """Construct a discovery result from stored data."""

        data = dict(data)

        metadata = data.get("metadata", {})

        if isinstance(metadata, str):

            try:

                metadata = json.loads(metadata)

            except json.JSONDecodeError as error:

                raise ValueError(
                    "Invalid discovery metadata JSON."
                ) from error

        return cls(
            name=data.get(
                "name",
                data.get("device_name", "")
            ),
            connection_type=data.get("connection_type"),
            discovery_method=data.get("discovery_method"),
            device_type=data.get(
                "device_type",
                DeviceType.UNKNOWN.value
            ),
            manufacturer=data.get("manufacturer", ""),
            model=data.get("model", ""),
            hostname=data.get("hostname", ""),
            ip_address=data.get("ip_address", ""),
            mac_address=data.get("mac_address", ""),
            service_name=data.get("service_name", ""),
            service_type=data.get("service_type", ""),
            port=data.get("port"),
            serial_port=data.get("serial_port", ""),
            serial_number=data.get("serial_number", ""),
            vendor_id=data.get("vendor_id"),
            product_id=data.get("product_id"),
            classification_confidence=data.get(
                "classification_confidence",
                0.0
            ),
            discovered_at=data.get(
                "discovered_at",
                utc_timestamp()
            ),
            metadata=metadata,
            registered_device_id=data.get(
                "registered_device_id"
            ),
        )

    def to_database_dict(
        self,
        session_id: int
    ) -> dict:
        """Return fields for the discovery_records table."""

        if type(session_id) is not int or session_id <= 0:

            raise ValueError(
                "Session ID must be a positive integer."
            )

        self.normalize()
        self.validate()

        data = self.to_dict()

        data["session_id"] = session_id

        data["device_name"] = data.pop("name")

        data["metadata"] = self.get_metadata_json()

        return data

    # ========================================================
    # STRING REPRESENTATION
    # ========================================================

    def __str__(self) -> str:
        """Return a readable discovery result."""

        return (
            f"{self.display_name} | "
            f"{self.device_type} | "
            f"{self.connection_type.value} | "
            f"{self.display_address} | "
            f"Confidence: {self.confidence_percentage:.1f}% | "
            f"{self.registration_status}"
        )