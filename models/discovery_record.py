"""
CircuitVault - Discovery Record Models
Version: 0.3.0

Responsibilities:
    - Represent device discovery sessions
    - Represent individual discovery observations
    - Manage discovery session lifecycle
    - Validate discovery records
    - Calculate session duration
    - Track device registration associations
    - Support SQLite serialization
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Mapping, Any

from models.device import (
    normalize_text,
    normalize_enum,
    utc_timestamp,
)

from models.discovered_device import DiscoveredDevice


# ============================================================
# ENUMERATIONS
# ============================================================

class DiscoveryType(str, Enum):
    """Supported discovery operation types."""

    NETWORK = "Network"
    USB = "USB"
    COMBINED = "Combined"


class DiscoverySessionStatus(str, Enum):
    """Supported discovery session states."""

    RUNNING = "Running"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    FAILED = "Failed"


# ============================================================
# VALIDATION UTILITIES
# ============================================================

def validate_identifier(
    value: Optional[int],
    field_name: str,
    required: bool = False
) -> None:
    """Validate a database identifier."""

    if value is None and not required:
        return

    if type(value) is not int or value <= 0:
        raise ValueError(
            f"{field_name} must be a positive integer."
        )


def validate_count(value: int, field_name: str) -> None:
    """Validate a nonnegative integer."""

    if type(value) is not int or value < 0:
        raise ValueError(
            f"{field_name} must be a nonnegative integer."
        )


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO-compatible timestamp as UTC."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Timestamp is required.")

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except ValueError as error:
        raise ValueError(
            f"Invalid timestamp: {value}"
        ) from error

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(
            tzinfo=timezone.utc
        )

    return timestamp.astimezone(timezone.utc)


def normalize_timestamp(value: str) -> str:
    """Normalize a timestamp for SQLite storage."""

    return parse_timestamp(value).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


# ============================================================
# DISCOVERY SESSION
# ============================================================

@dataclass
class DiscoverySession:
    """Represent a complete device discovery operation."""

    discovery_type: DiscoveryType

    id: Optional[int] = None

    interface_name: str = ""

    started_at: str = field(
        default_factory=utc_timestamp
    )

    completed_at: Optional[str] = None

    status: DiscoverySessionStatus = (
        DiscoverySessionStatus.RUNNING
    )

    devices_found: int = 0

    error_message: str = ""

    # --------------------------------------------------------
    # Initialization
    # --------------------------------------------------------

    def __post_init__(self) -> None:

        self.normalize()
        self.validate()

    # --------------------------------------------------------
    # Normalization
    # --------------------------------------------------------

    def normalize(self) -> None:

        self.discovery_type = normalize_enum(
            self.discovery_type,
            DiscoveryType
        )

        self.status = normalize_enum(
            self.status,
            DiscoverySessionStatus
        )

        self.interface_name = normalize_text(
            self.interface_name
        )

        self.error_message = normalize_text(
            self.error_message
        )

        self.started_at = normalize_timestamp(
            self.started_at
        )

        if self.completed_at is not None:

            self.completed_at = normalize_timestamp(
                self.completed_at
            )

    # --------------------------------------------------------
    # Validation
    # --------------------------------------------------------

    def validate(self) -> None:

        validate_identifier(
            self.id,
            "Session ID"
        )

        validate_count(
            self.devices_found,
            "Devices found"
        )

        if not isinstance(
            self.discovery_type,
            DiscoveryType
        ):
            raise ValueError(
                "Invalid discovery type."
            )

        if not isinstance(
            self.status,
            DiscoverySessionStatus
        ):
            raise ValueError(
                "Invalid discovery session status."
            )

        started = parse_timestamp(
            self.started_at
        )

        if self.completed_at is not None:

            completed = parse_timestamp(
                self.completed_at
            )

            if completed < started:
                raise ValueError(
                    "Completion cannot precede session start."
                )

        if self.is_running:

            if self.completed_at is not None:
                raise ValueError(
                    "A running session cannot have "
                    "a completion timestamp."
                )

        elif self.completed_at is None:

            raise ValueError(
                "A finished session requires "
                "a completion timestamp."
            )

        if self.is_failed and not self.error_message:

            raise ValueError(
                "A failed session requires an error message."
            )

    # ========================================================
    # SESSION PROPERTIES
    # ========================================================

    @property
    def is_running(self) -> bool:

        return (
            self.status
            == DiscoverySessionStatus.RUNNING
        )

    @property
    def is_completed(self) -> bool:

        return (
            self.status
            == DiscoverySessionStatus.COMPLETED
        )

    @property
    def is_cancelled(self) -> bool:

        return (
            self.status
            == DiscoverySessionStatus.CANCELLED
        )

    @property
    def is_failed(self) -> bool:

        return (
            self.status
            == DiscoverySessionStatus.FAILED
        )

    @property
    def is_finished(self) -> bool:

        return not self.is_running

    @property
    def is_persisted(self) -> bool:

        return self.id is not None

    @property
    def duration_seconds(self) -> float:
        """Return the elapsed session duration."""

        started = parse_timestamp(
            self.started_at
        )

        ended = (
            parse_timestamp(self.completed_at)
            if self.completed_at is not None
            else datetime.now(timezone.utc)
        )

        return max(
            0.0,
            (ended - started).total_seconds()
        )

    @property
    def formatted_duration(self) -> str:
        """Return a readable session duration."""

        total_seconds = int(
            self.duration_seconds
        )

        hours, remainder = divmod(
            total_seconds,
            3600
        )

        minutes, seconds = divmod(
            remainder,
            60
        )

        if hours:
            return (
                f"{hours}h {minutes}m {seconds}s"
            )

        if minutes:
            return f"{minutes}m {seconds}s"

        return f"{seconds}s"

    @property
    def status_label(self) -> str:

        return self.status.value

    @property
    def discovery_type_label(self) -> str:

        return self.discovery_type.value

    # ========================================================
    # SESSION LIFECYCLE
    # ========================================================

    def ensure_running(self) -> None:

        if not self.is_running:
            raise RuntimeError(
                "The discovery session has already finished."
            )

    def update_devices_found(
        self,
        count: int
    ) -> None:
        """Update the number of discovered observations."""

        self.ensure_running()

        validate_count(
            count,
            "Devices found"
        )

        self.devices_found = count

    def increment_devices_found(
        self,
        count: int = 1
    ) -> None:

        self.ensure_running()

        validate_count(
            count,
            "Increment"
        )

        self.devices_found += count

    def _finish(
        self,
        status: DiscoverySessionStatus,
        devices_found: Optional[int] = None,
        error_message: str = "",
        timestamp: Optional[str] = None
    ) -> None:
        """Apply a validated terminal session state."""

        self.ensure_running()

        status = normalize_enum(
            status,
            DiscoverySessionStatus
        )

        if status == DiscoverySessionStatus.RUNNING:
            raise ValueError(
                "A terminal session status is required."
            )

        count = (
            self.devices_found
            if devices_found is None
            else devices_found
        )

        validate_count(
            count,
            "Devices found"
        )

        completed_at = normalize_timestamp(
            timestamp or utc_timestamp()
        )

        if (
            parse_timestamp(completed_at)
            < parse_timestamp(self.started_at)
        ):
            raise ValueError(
                "Completion cannot precede session start."
            )

        error_message = normalize_text(
            error_message
        )

        if (
            status == DiscoverySessionStatus.FAILED
            and not error_message
        ):
            raise ValueError(
                "An error message is required."
            )

        self.status = status
        self.devices_found = count
        self.completed_at = completed_at
        self.error_message = error_message

    def complete(
        self,
        devices_found: Optional[int] = None,
        timestamp: Optional[str] = None
    ) -> None:
        """Mark the session as successfully completed."""

        self._finish(
            status=DiscoverySessionStatus.COMPLETED,
            devices_found=devices_found,
            timestamp=timestamp
        )

    def cancel(
        self,
        devices_found: Optional[int] = None,
        timestamp: Optional[str] = None
    ) -> None:
        """Mark the session as cancelled."""

        self._finish(
            status=DiscoverySessionStatus.CANCELLED,
            devices_found=devices_found,
            timestamp=timestamp
        )

    def fail(
        self,
        error_message: str,
        devices_found: Optional[int] = None,
        timestamp: Optional[str] = None
    ) -> None:
        """Mark the session as failed."""

        self._finish(
            status=DiscoverySessionStatus.FAILED,
            devices_found=devices_found,
            error_message=error_message,
            timestamp=timestamp
        )

    # ========================================================
    # FACTORY METHOD
    # ========================================================

    @classmethod
    def create(
        cls,
        discovery_type: DiscoveryType,
        interface_name: str = ""
    ) -> "DiscoverySession":

        return cls(
            discovery_type=discovery_type,
            interface_name=interface_name,
            status=DiscoverySessionStatus.RUNNING
        )

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:

        data = asdict(self)

        data["discovery_type"] = (
            self.discovery_type.value
        )

        data["status"] = self.status.value

        return data

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "DiscoverySession":

        data = dict(data)

        return cls(
            id=data.get("id"),
            discovery_type=data.get("discovery_type"),
            interface_name=data.get(
                "interface_name",
                ""
            ),
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            status=data.get(
                "status",
                DiscoverySessionStatus.RUNNING.value
            ),
            devices_found=data.get(
                "devices_found",
                0
            ),
            error_message=data.get(
                "error_message",
                ""
            ),
        )

    def to_database_dict(self) -> dict:

        self.normalize()
        self.validate()

        data = self.to_dict()

        data.pop("id", None)

        return data

    def __str__(self) -> str:

        return (
            f"Session {self.id or 'New'} | "
            f"{self.discovery_type.value} | "
            f"{self.status.value} | "
            f"Found: {self.devices_found} | "
            f"Duration: {self.formatted_duration}"
        )


# ============================================================
# DISCOVERY RECORD
# ============================================================

@dataclass
class DiscoveryRecord:
    """Represent a persistent device discovery observation."""

    session_id: int

    device: DiscoveredDevice

    id: Optional[int] = None

    # --------------------------------------------------------
    # Initialization
    # --------------------------------------------------------

    def __post_init__(self) -> None:

        self.normalize()
        self.validate()

    def normalize(self) -> None:

        if isinstance(self.device, Mapping):

            self.device = DiscoveredDevice.from_dict(
                self.device
            )

        if not isinstance(
            self.device,
            DiscoveredDevice
        ):
            raise TypeError(
                "Device must be a DiscoveredDevice instance."
            )

        self.device.normalize()

        self.device.discovered_at = normalize_timestamp(
            self.device.discovered_at
        )

    def validate(self) -> None:

        validate_identifier(
            self.id,
            "Discovery record ID"
        )

        validate_identifier(
            self.session_id,
            "Session ID",
            required=True
        )

        self.device.validate()

        parse_timestamp(
            self.device.discovered_at
        )

    # ========================================================
    # RECORD PROPERTIES
    # ========================================================

    @property
    def device_name(self) -> str:

        return self.device.name

    @property
    def device_type(self) -> str:

        return self.device.device_type

    @property
    def connection_type(self) -> str:

        return self.device.connection_type.value

    @property
    def discovery_method(self) -> str:

        return self.device.discovery_method.value

    @property
    def discovered_at(self) -> str:

        return self.device.discovered_at

    @property
    def registered_device_id(self) -> Optional[int]:

        return self.device.registered_device_id

    @property
    def is_registered(self) -> bool:

        return self.device.is_registered

    @property
    def is_persisted(self) -> bool:

        return self.id is not None

    @property
    def is_network_device(self) -> bool:

        return self.device.is_network_device

    @property
    def is_usb_device(self) -> bool:

        return self.device.is_usb_device

    @property
    def display_name(self) -> str:

        return self.device.display_name

    @property
    def display_address(self) -> str:

        return self.device.display_address

    @property
    def identity_key(self) -> str:

        return self.device.identity_key

    @property
    def classification_confidence(self) -> float:

        return self.device.classification_confidence

    @property
    def confidence_percentage(self) -> float:

        return self.device.confidence_percentage

    @property
    def registration_status(self) -> str:

        return self.device.registration_status

    # ========================================================
    # REGISTRATION MANAGEMENT
    # ========================================================

    def mark_registered(
        self,
        device_id: int
    ) -> None:

        self.device.mark_registered(device_id)

    def clear_registration(self) -> None:

        self.device.clear_registration()

    # ========================================================
    # FACTORY METHOD
    # ========================================================

    @classmethod
    def from_discovered_device(
        cls,
        session_id: int,
        device: DiscoveredDevice
    ) -> "DiscoveryRecord":
        """Create an independent snapshot of an observation."""

        if not isinstance(
            device,
            DiscoveredDevice
        ):
            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        snapshot = DiscoveredDevice.from_dict(
            device.to_dict()
        )

        return cls(
            session_id=session_id,
            device=snapshot
        )

    # ========================================================
    # SERIALIZATION
    # ========================================================

    def to_dict(self) -> dict:
        """Return a flat discovery record dictionary."""

        data = self.device.to_dict()

        data["device_name"] = data.pop("name")

        data["id"] = self.id

        data["session_id"] = self.session_id

        return data

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "DiscoveryRecord":
        """Construct a record from a dictionary or SQLite row."""

        data = dict(data)

        device = DiscoveredDevice.from_dict(data)

        return cls(
            id=data.get("id"),
            session_id=data.get("session_id"),
            device=device
        )

    def to_database_dict(self) -> dict:
        """Return fields for the discovery_records table."""

        self.normalize()
        self.validate()

        return self.device.to_database_dict(
            session_id=self.session_id
        )

    def __str__(self) -> str:

        return (
            f"Record {self.id or 'New'} | "
            f"Session {self.session_id} | "
            f"{self.display_name} | "
            f"{self.display_address} | "
            f"{self.registration_status}"
        )