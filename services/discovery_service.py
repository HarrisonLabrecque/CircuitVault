"""
CircuitVault - Discovery Service
Version: 0.3.0

Responsibilities:
    - Coordinate device discovery operations
    - Manage discovery execution
    - Persist discovery sessions and observations
    - Identify potential registered device matches
    - Register discovered devices
    - Update existing registered devices
    - Manage connectivity status
    - Support discovery cancellation
    - Retrieve discovery history
    - Provide dashboard statistics
"""

import logging

from copy import deepcopy
from dataclasses import dataclass, field
from threading import Lock
from typing import Callable, Optional, Union

from database.database import DatabaseManager

from database.device_repository import (
    DeviceRepository,
    DeviceNotFoundError,
    DuplicateDeviceError,
)

from database.discovery_repository import (
    DiscoveryRepository,
    DiscoverySessionNotFoundError,
    DiscoveryRecordNotFoundError,
)

from models.device import (
    Device,
    DeviceStatus,
    normalize_enum,
)

from models.discovered_device import DiscoveredDevice

from models.discovery_record import (
    DiscoveryType,
    DiscoverySession,
    DiscoveryRecord,
)

from network.scanner import NetworkScanner


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class DiscoveryServiceError(RuntimeError):
    """Base discovery service exception."""


class DiscoveryBusyError(DiscoveryServiceError):
    """Raised when discovery is already running."""


class DiscoveryPersistenceError(DiscoveryServiceError):
    """Raised when discovery results cannot be persisted."""


class DeviceRegistrationError(DiscoveryServiceError):
    """Raised when device registration fails."""


# ============================================================
# DISCOVERY RESULT
# ============================================================

@dataclass
class DiscoveryResult:
    """Represent the outcome of a discovery operation."""

    session: DiscoverySession

    devices: list[DiscoveredDevice] = field(
        default_factory=list
    )

    records: list[DiscoveryRecord] = field(
        default_factory=list
    )

    errors: list[str] = field(
        default_factory=list
    )

    statistics: dict = field(
        default_factory=dict
    )

    persisted: bool = False

    @property
    def session_id(self) -> Optional[int]:

        return self.session.id

    @property
    def total_devices(self) -> int:

        return len(self.devices)

    @property
    def network_devices(self) -> int:

        return sum(
            device.is_network_device
            for device in self.devices
        )

    @property
    def usb_devices(self) -> int:

        return sum(
            device.is_usb_device
            for device in self.devices
        )

    @property
    def classified_devices(self) -> int:

        return sum(
            device.is_classified
            for device in self.devices
        )

    @property
    def unknown_devices(self) -> int:

        return (
            self.total_devices
            - self.classified_devices
        )

    @property
    def registered_devices(self) -> int:

        return sum(
            device.is_registered
            for device in self.devices
        )

    @property
    def unregistered_devices(self) -> int:

        return (
            self.total_devices
            - self.registered_devices
        )

    @property
    def is_completed(self) -> bool:

        return self.session.is_completed

    @property
    def is_cancelled(self) -> bool:

        return self.session.is_cancelled

    @property
    def is_failed(self) -> bool:

        return self.session.is_failed

    @property
    def success(self) -> bool:

        return self.is_completed and self.persisted

    @property
    def has_errors(self) -> bool:

        return bool(self.errors)

    def to_dict(self) -> dict:

        return {
            "session": self.session.to_dict(),
            "session_id": self.session_id,
            "persisted": self.persisted,
            "success": self.success,
            "total_devices": self.total_devices,
            "network_devices": self.network_devices,
            "usb_devices": self.usb_devices,
            "classified_devices": self.classified_devices,
            "unknown_devices": self.unknown_devices,
            "registered_devices": self.registered_devices,
            "unregistered_devices": self.unregistered_devices,
            "devices": [
                device.to_dict()
                for device in self.devices
            ],
            "records": [
                record.to_dict()
                for record in self.records
            ],
            "errors": list(self.errors),
            "statistics": deepcopy(self.statistics),
        }


# ============================================================
# DISCOVERY SERVICE
# ============================================================

class DiscoveryService:
    """Coordinate discovery, registration and persistence."""

    def __init__(
        self,
        database: Optional[DatabaseManager] = None,
        scanner: Optional[NetworkScanner] = None,
        device_repository: Optional[DeviceRepository] = None,
        discovery_repository: Optional[
            DiscoveryRepository
        ] = None,
    ):

        self.database = (
            database
            if database is not None
            else DatabaseManager()
        )

        self.scanner = (
            scanner
            if scanner is not None
            else NetworkScanner()
        )

        self.device_repository = (
            device_repository
            if device_repository is not None
            else DeviceRepository(self.database)
        )

        self.discovery_repository = (
            discovery_repository
            if discovery_repository is not None
            else DiscoveryRepository(self.database)
        )

        self._state_lock = Lock()

        self._registration_lock = Lock()

        self._running = False

        self._cancel_requested = False

        self._last_result: Optional[
            DiscoveryResult
        ] = None

    # ========================================================
    # SERVICE STATE
    # ========================================================

    @property
    def is_running(self) -> bool:

        with self._state_lock:

            return self._running

    @property
    def is_cancelled(self) -> bool:

        with self._state_lock:

            return self._cancel_requested

    @property
    def progress(self) -> int:

        return self.scanner.progress

    @property
    def status_message(self) -> str:

        return self.scanner.status_message

    def get_last_result(
        self,
    ) -> Optional[DiscoveryResult]:

        with self._state_lock:

            return deepcopy(self._last_result)

    def get_current_devices(
        self,
    ) -> list[DiscoveredDevice]:

        return self.scanner.get_results()

    def get_current_session(
        self,
    ) -> Optional[DiscoverySession]:

        return self.scanner.get_session()

    def get_current_errors(self) -> list[str]:

        return self.scanner.get_errors()

    def get_current_statistics(self) -> dict:

        return self.scanner.get_statistics()

    # ========================================================
    # VALIDATION
    # ========================================================

    @staticmethod
    def validate_id(
        value: int,
        field_name: str = "ID",
    ) -> None:

        if type(value) is not int or value <= 0:

            raise ValueError(
                f"{field_name} must be a positive integer."
            )

    @staticmethod
    def validate_discovered_device(
        device: DiscoveredDevice,
    ) -> None:

        if not isinstance(device, DiscoveredDevice):

            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        device.validate()

    # ========================================================
    # INTERFACE MANAGEMENT
    # ========================================================

    def get_available_interfaces(self) -> list[dict]:

        return self.scanner.get_available_interfaces()

    def get_preferred_interface(self) -> Optional[dict]:

        return self.scanner.get_preferred_interface()

    def get_network_summary(self) -> dict:

        return self.scanner.get_network_summary()

    def validate_interface(
        self,
        interface_name: str,
    ) -> None:

        self.scanner.validate_interface(
            interface_name
        )

    # ========================================================
    # CALLBACK MANAGEMENT
    # ========================================================

    @staticmethod
    def notify_progress(
        callback: Optional[
            Callable[[int, str], None]
        ],
        progress: int,
        message: str,
    ) -> None:

        if callback is None:
            return

        try:

            callback(
                max(0, min(100, int(progress))),
                message,
            )

        except Exception:

            LOGGER.exception(
                "Discovery service progress callback failed."
            )

    @staticmethod
    def notify_device(
        callback: Optional[
            Callable[[DiscoveredDevice], None]
        ],
        device: DiscoveredDevice,
    ) -> None:

        if callback is None:
            return

        try:

            callback(deepcopy(device))

        except Exception:

            LOGGER.exception(
                "Discovery service device callback failed."
            )

    # ========================================================
    # DISCOVERY STATE MANAGEMENT
    # ========================================================

    def _begin_operation(self) -> None:

        with self._state_lock:

            if self._running:

                raise DiscoveryBusyError(
                    "A discovery operation is already running."
                )

            self._running = True

            self._cancel_requested = False

            self._last_result = None

    def _finish_operation(self) -> None:

        with self._state_lock:

            self._running = False

    def _store_result(
        self,
        result: DiscoveryResult,
    ) -> None:

        with self._state_lock:

            self._last_result = deepcopy(result)

    # ========================================================
    # CANCELLATION
    # ========================================================

    def cancel_discovery(self) -> None:
        """Request cancellation of active discovery."""

        with self._state_lock:

            if not self._running:
                return

            self._cancel_requested = True

        self.scanner.cancel()

        LOGGER.info(
            "Discovery cancellation requested."
        )

    def cancel(self) -> None:

        self.cancel_discovery()

    # ========================================================
    # DISCOVERY EXECUTION
    # ========================================================

    def discover(
        self,
        discovery_type: Union[
            DiscoveryType, str
        ] = DiscoveryType.COMBINED,

        interface_name: str = "",

        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,

        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,

    ) -> DiscoveryResult:
        """
        Execute discovery and persist the resulting session.

        Network discovery requires an explicitly selected
        authorized local network interface.

        This method is blocking and should be executed
        through DiscoveryWorker when used by the GUI.
        """

        discovery_type = normalize_enum(
            discovery_type,
            DiscoveryType,
        )

        if discovery_type == DiscoveryType.USB:

            interface_name = ""

        self._begin_operation()

        errors = []

        try:

            # Prevent stale results from a previous operation.

            self.scanner.reset()

            self.notify_progress(
                progress_callback,
                0,
                "Preparing device discovery...",
            )

            if self.is_cancelled:

                session = DiscoverySession.create(
                    discovery_type=discovery_type,
                    interface_name=interface_name,
                )

                session.cancel(devices_found=0)

                result = DiscoveryResult(
                    session=session,
                )

                return self._persist_result(result)

            # Map scanner progress to 0-90%.
            # The remaining 10% is reserved for persistence.

            def scanner_progress(
                progress: int,
                message: str,
            ) -> None:

                if self.is_cancelled:

                    self.scanner.cancel()

                    return

                mapped_progress = int(
                    progress * 0.90
                )

                self.notify_progress(
                    progress_callback,
                    mapped_progress,
                    message,
                )

            def scanner_device(
                device: DiscoveredDevice,
            ) -> None:

                if not self.is_cancelled:

                    self.notify_device(
                        device_callback,
                        device,
                    )

            # Run the scanner. Preserve partial observations
            # even when an engine reports a failure.

            try:

                self.scanner.scan(
                    discovery_type=discovery_type,
                    interface_name=interface_name,
                    progress_callback=scanner_progress,
                    device_callback=scanner_device,
                )

            except Exception as error:

                message = (
                    str(error)
                    or type(error).__name__
                )

                errors.append(message)

                LOGGER.exception(
                    "Device discovery failed."
                )

            session = self.scanner.get_session()

            devices = self.scanner.get_results()

            statistics = self.scanner.get_statistics()

            errors.extend(
                self.scanner.get_errors()
            )

            errors = list(
                dict.fromkeys(errors)
            )

            # Handle failures that occurred before the scanner
            # could initialize its session.

            if session is None:

                session = DiscoverySession.create(
                    discovery_type=discovery_type,
                    interface_name=interface_name,
                )

                if self.is_cancelled:

                    session.cancel(
                        devices_found=len(devices)
                    )

                else:

                    session.fail(
                        error_message=(
                            "; ".join(errors)
                            or "Discovery could not start."
                        ),
                        devices_found=len(devices),
                    )

            elif session.is_running:

                if self.is_cancelled:

                    session.cancel(
                        devices_found=len(devices)
                    )

                else:

                    session.fail(
                        error_message=(
                            "; ".join(errors)
                            or "Discovery ended unexpectedly."
                        ),
                        devices_found=len(devices),
                    )

            result = DiscoveryResult(
                session=session,
                devices=devices,
                errors=errors,
                statistics=statistics,
            )

            self.notify_progress(
                progress_callback,
                92,
                "Saving discovery history...",
            )

            result = self._persist_result(result)

            if result.is_cancelled:

                message = (
                    "Discovery cancelled. "
                    "Partial results saved."
                )

            elif result.is_failed:

                message = (
                    "Discovery failed. "
                    "Available results saved."
                )

            else:

                message = (
                    "Discovery completed. "
                    f"{result.total_devices} "
                    "observations saved."
                )

            self.notify_progress(
                progress_callback,
                100,
                message,
            )

            return result

        finally:

            self._finish_operation()

    # ========================================================
    # DISCOVERY PERSISTENCE
    # ========================================================

    def _persist_result(
        self,
        result: DiscoveryResult,
    ) -> DiscoveryResult:

        try:

            saved_session = (
                self.discovery_repository
                .save_discovery_results(
                    session=result.session,
                    devices=result.devices,
                )
            )

        except Exception as error:

            result.errors.append(
                f"Persistence failed: {error}"
            )

            result.persisted = False

            self._store_result(result)

            raise DiscoveryPersistenceError(
                f"Unable to save discovery results: {error}"
            ) from error

        # The transaction has committed at this point.

        result.session = saved_session

        result.persisted = True

        try:

            result.records = (
                self.discovery_repository
                .get_session_records(saved_session.id)
            )

        except Exception as error:

            result.errors.append(
                f"Unable to reload saved records: {error}"
            )

            LOGGER.exception(
                "Discovery records could not be reloaded."
            )

        self._store_result(result)

        LOGGER.info(
            "Discovery session %s saved with %s observations.",
            saved_session.id,
            result.total_devices,
        )

        return result

    def retry_persistence(self) -> DiscoveryResult:
        """Retry saving the latest unsaved discovery result."""

        self._registration_lock.acquire()

        try:

            with self._state_lock:

                if self._running:

                    raise DiscoveryBusyError(
                        "Discovery is currently running."
                    )

                result = deepcopy(self._last_result)

                if result is None:

                    raise DiscoveryServiceError(
                        "No discovery result is available."
                    )

                if result.persisted:

                    return result

                self._running = True

            try:

                return self._persist_result(result)

            finally:

                self._finish_operation()

        finally:

            self._registration_lock.release()

    # ========================================================
    # DISCOVERY CONVENIENCE METHODS
    # ========================================================

    def discover_network(
        self,
        interface_name: str,
        progress_callback=None,
        device_callback=None,
    ) -> DiscoveryResult:

        return self.discover(
            discovery_type=DiscoveryType.NETWORK,
            interface_name=interface_name,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    def discover_usb(
        self,
        progress_callback=None,
        device_callback=None,
    ) -> DiscoveryResult:

        return self.discover(
            discovery_type=DiscoveryType.USB,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    def discover_combined(
        self,
        interface_name: str,
        progress_callback=None,
        device_callback=None,
    ) -> DiscoveryResult:

        return self.discover(
            discovery_type=DiscoveryType.COMBINED,
            interface_name=interface_name,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    # ========================================================
    # DEVICE MATCHING
    # ========================================================

    def find_matching_devices(
        self,
        device: DiscoveredDevice,
    ) -> list[Device]:

        self.validate_discovered_device(device)

        return (
            self.device_repository
            .find_discovered_device_matches(device)
        )

    def find_record_matches(
        self,
        record_id: int,
    ) -> list[Device]:

        record = self.require_record(record_id)

        return self.find_matching_devices(
            record.device
        )

    def has_potential_duplicate(
        self,
        device: DiscoveredDevice,
    ) -> bool:

        return bool(
            self.find_matching_devices(device)
        )

    def get_registration_candidates(
        self,
        session_id: int,
    ) -> list[dict]:
        """Retrieve unregistered observations and matches."""

        records = (
            self.discovery_repository.filter_records(
                session_id=session_id,
                registered=False,
            )
        )

        candidates = []

        for record in records:

            matches = self.find_matching_devices(
                record.device
            )

            candidates.append({
                "record": record.to_dict(),

                "has_matches": bool(matches),

                "matches": [
                    device.to_dict()
                    for device in matches
                ],
            })

        return candidates

    # ========================================================
    # REQUIRED DATABASE OBJECTS
    # ========================================================

    def require_device(
        self,
        device_id: int,
    ) -> Device:

        self.validate_id(
            device_id,
            "Device ID",
        )

        device = (
            self.device_repository.get_device(
                device_id
            )
        )

        if device is None:

            raise DeviceNotFoundError(
                f"Device {device_id} not found."
            )

        return device

    def require_record(
        self,
        record_id: int,
    ) -> DiscoveryRecord:

        self.validate_id(
            record_id,
            "Record ID",
        )

        record = (
            self.discovery_repository.get_record(
                record_id
            )
        )

        if record is None:

            raise DiscoveryRecordNotFoundError(
                f"Discovery record {record_id} not found."
            )

        return record

    def require_session(
        self,
        session_id: int,
    ) -> DiscoverySession:

        self.validate_id(
            session_id,
            "Session ID",
        )

        session = (
            self.discovery_repository.get_session(
                session_id
            )
        )

        if session is None:

            raise DiscoverySessionNotFoundError(
                f"Discovery session {session_id} not found."
            )

        return session

    # ========================================================
    # MANUAL DEVICE REGISTRATION
    # ========================================================

    def register_device(
        self,
        device: Device,
        allow_duplicate: bool = False,
    ) -> int:

        return self.device_repository.add_device(
            device=device,
            allow_duplicate=allow_duplicate,
        )

    # ========================================================
    # DISCOVERED DEVICE REGISTRATION
    # ========================================================

    def register_discovered_device(
        self,
        device: DiscoveredDevice,
        notes: str = "",
        allow_duplicate: bool = False,
    ) -> int:
        """
        Register an observation as a new inventory device.

        This method does not associate a persistent discovery
        record. Use register_record() for saved observations.
        """

        self.validate_discovered_device(device)

        with self._registration_lock:

            return (
                self.device_repository
                .register_discovered_device(
                    discovered_device=device,
                    notes=notes,
                    allow_duplicate=allow_duplicate,
                )
            )

    def register_record(
        self,
        record_id: int,
        notes: str = "",
        allow_duplicate: bool = False,
    ) -> Device:
        """Register a saved observation as a new device."""

        with self._registration_lock:

            record = self.require_record(record_id)

            if record.is_registered:

                return self.require_device(
                    record.registered_device_id
                )

            device_id = (
                self.device_repository
                .register_discovered_device(
                    discovered_device=record.device,
                    notes=notes,
                    allow_duplicate=allow_duplicate,
                )
            )

            try:

                associated = (
                    self.discovery_repository
                    .associate_record(
                        record_id=record_id,
                        device_id=device_id,
                    )
                )

                if not associated:

                    raise DeviceRegistrationError(
                        "Discovery record association failed."
                    )

            except Exception as error:

                # Registration has already committed.
                # Preserve the device rather than risk
                # deleting inventory or related data.

                raise DeviceRegistrationError(
                    f"Device {device_id} was registered, "
                    "but its discovery record could not be "
                    f"associated: {error}"
                ) from error

            self._refresh_last_result_records()

            LOGGER.info(
                "Registered observation %s as device %s.",
                record_id,
                device_id,
            )

            return self.require_device(device_id)

    # ========================================================
    # EXISTING DEVICE ASSOCIATION
    # ========================================================

    def associate_record_with_device(
        self,
        record_id: int,
        device_id: int,
        update_classification: bool = False,
    ) -> Device:
        """
        Update an explicitly selected registered device
        using a saved discovery observation.
        """

        with self._registration_lock:

            record = self.require_record(record_id)

            self.require_device(device_id)

            if (
                record.is_registered
                and record.registered_device_id != device_id
            ):

                raise DeviceRegistrationError(
                    "The observation is already associated "
                    "with another registered device."
                )

            device = (
                self.device_repository.update_from_discovery(
                    device_id=device_id,
                    discovered_device=record.device,
                    update_classification=update_classification,
                )
            )

            try:

                associated = (
                    self.discovery_repository.associate_record(
                        record_id=record_id,
                        device_id=device_id,
                    )
                )

                if not associated:

                    raise DeviceRegistrationError(
                        "Unable to associate discovery record."
                    )

            except Exception as error:

                raise DeviceRegistrationError(
                    f"Device {device_id} was updated, "
                    "but the discovery association failed: "
                    f"{error}"
                ) from error

            self._refresh_last_result_records()

            return device

    def update_registered_device(
        self,
        device_id: int,
        observation: DiscoveredDevice,
        update_classification: bool = False,
    ) -> Device:

        self.validate_discovered_device(
            observation
        )

        with self._registration_lock:

            return (
                self.device_repository.update_from_discovery(
                    device_id=device_id,
                    discovered_device=observation,
                    update_classification=update_classification,
                )
            )

    # ========================================================
    # REGISTRATION RECOVERY
    # ========================================================

    def link_existing_registration(
        self,
        record_id: int,
        device_id: int,
    ) -> bool:
        """
        Repair a missing discovery association.

        The caller must explicitly select a matching device.
        No hardware information is modified.
        """

        with self._registration_lock:

            record = self.require_record(record_id)

            self.require_device(device_id)

            matches = self.find_matching_devices(
                record.device
            )

            matching_ids = {
                device.id
                for device in matches
            }

            if device_id not in matching_ids:

                raise DeviceRegistrationError(
                    "The selected device is not a "
                    "recognized registration candidate."
                )

            associated = (
                self.discovery_repository.associate_record(
                    record_id=record_id,
                    device_id=device_id,
                )
            )

            self._refresh_last_result_records()

            return associated

    # ========================================================
    # REMOVE REGISTRATION ASSOCIATION
    # ========================================================

    def clear_record_association(
        self,
        record_id: int,
    ) -> bool:
        """Remove an association without deleting a device."""

        with self._registration_lock:

            self.require_record(record_id)

            cleared = (
                self.discovery_repository
                .clear_record_association(record_id)
            )

            self._refresh_last_result_records()

            return cleared

    # ========================================================
    # RESULT REFRESH
    # ========================================================

    def _refresh_last_result_records(self) -> None:

        with self._state_lock:

            if (
                self._last_result is None
                or not self._last_result.persisted
            ):
                return

            session_id = (
                self._last_result.session_id
            )

        records = (
            self.discovery_repository.get_session_records(
                session_id
            )
        )

        with self._state_lock:

            if (
                self._last_result is not None
                and self._last_result.session_id == session_id
            ):

                self._last_result.records = records

                self._last_result.devices = [
                    deepcopy(record.device)
                    for record in records
                ]

    # ========================================================
    # DEVICE MANAGEMENT
    # ========================================================

    def get_device(
        self,
        device_id: int,
    ) -> Optional[Device]:

        return self.device_repository.get_device(
            device_id
        )

    def get_all_devices(self) -> list[Device]:

        return self.device_repository.get_all_devices()

    def update_device(
        self,
        device_id: int,
        device: Device,
        allow_duplicate: bool = False,
    ) -> bool:

        return self.device_repository.update_device(
            device_id=device_id,
            device=device,
            allow_duplicate=allow_duplicate,
        )

    def delete_device(
        self,
        device_id: int,
    ) -> bool:

        with self._registration_lock:

            deleted = (
                self.device_repository.delete_device(
                    device_id
                )
            )

            self._refresh_last_result_records()

            return deleted

    def search_devices(
        self,
        search_text: str,
    ) -> list[Device]:

        return self.device_repository.search_devices(
            search_text
        )

    def filter_devices(self, **filters) -> list[Device]:

        return self.device_repository.filter_devices(
            **filters
        )

    # ========================================================
    # CONNECTIVITY MANAGEMENT
    # ========================================================

    def update_device_status(
        self,
        device_id: int,
        status: Union[DeviceStatus, str],
    ) -> bool:

        return self.device_repository.update_device_status(
            device_id=device_id,
            status=status,
        )

    def mark_device_online(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.ONLINE,
        )

    def mark_device_offline(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.OFFLINE,
        )

    def mark_device_unknown(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.UNKNOWN,
        )

    def get_online_devices(self) -> list[Device]:

        return self.device_repository.get_online_devices()

    def get_offline_devices(self) -> list[Device]:

        return self.device_repository.get_offline_devices()

    def get_unknown_devices(self) -> list[Device]:

        return self.device_repository.get_unknown_devices()

    def get_network_devices(self) -> list[Device]:

        return self.device_repository.get_network_devices()

    def get_usb_devices(self) -> list[Device]:

        return self.device_repository.get_usb_devices()

    # ========================================================
    # DISCOVERY HISTORY
    # ========================================================

    def get_session(
        self,
        session_id: int,
    ) -> Optional[DiscoverySession]:

        return self.discovery_repository.get_session(
            session_id
        )

    def get_latest_session(
        self,
    ) -> Optional[DiscoverySession]:

        return self.discovery_repository.get_latest_session()

    def get_all_sessions(
        self,
    ) -> list[DiscoverySession]:

        return self.discovery_repository.get_all_sessions()

    def get_recent_sessions(
        self,
        limit: int = 10,
    ) -> list[DiscoverySession]:

        return self.discovery_repository.get_recent_sessions(
            limit
        )

    def filter_sessions(
        self,
        **filters,
    ) -> list[DiscoverySession]:

        return self.discovery_repository.filter_sessions(
            **filters
        )

    def get_session_records(
        self,
        session_id: int,
    ) -> list[DiscoveryRecord]:

        self.require_session(session_id)

        return self.discovery_repository.get_session_records(
            session_id
        )

    def get_session_details(
        self,
        session_id: int,
    ) -> dict:

        return self.discovery_repository.get_session_details(
            session_id
        )

    def get_device_history(
        self,
        device_id: int,
    ) -> list[DiscoveryRecord]:

        self.require_device(device_id)

        return self.discovery_repository.get_device_records(
            device_id
        )

    def get_recent_records(
        self,
        limit: int = 25,
    ) -> list[DiscoveryRecord]:

        return self.discovery_repository.get_recent_records(
            limit
        )

    def get_registered_records(
        self,
    ) -> list[DiscoveryRecord]:

        return (
            self.discovery_repository.get_registered_records()
        )

    def get_unregistered_records(
        self,
    ) -> list[DiscoveryRecord]:

        return (
            self.discovery_repository.get_unregistered_records()
        )

    def search_records(
        self,
        search_text: str,
    ) -> list[DiscoveryRecord]:

        return self.discovery_repository.search_records(
            search_text
        )

    def filter_records(
        self,
        **filters,
    ) -> list[DiscoveryRecord]:

        return self.discovery_repository.filter_records(
            **filters
        )

    # ========================================================
    # HISTORY MANAGEMENT
    # ========================================================

    def delete_record(
        self,
        record_id: int,
    ) -> bool:

        with self._registration_lock:

            deleted = (
                self.discovery_repository.delete_record(
                    record_id
                )
            )

            self._refresh_last_result_records()

            return deleted

    def delete_session(
        self,
        session_id: int,
    ) -> bool:

        with self._registration_lock:

            deleted = (
                self.discovery_repository.delete_session(
                    session_id
                )
            )

            with self._state_lock:

                if (
                    deleted
                    and self._last_result is not None
                    and self._last_result.session_id == session_id
                ):

                    self._last_result = None

            return deleted

    def clear_discovery_history(self) -> int:

        with self._registration_lock:

            deleted = (
                self.discovery_repository.clear_history()
            )

            with self._state_lock:

                if (
                    self._last_result is not None
                    and self._last_result.persisted
                ):

                    self._last_result = None

            return deleted

    # ========================================================
    # STATISTICS
    # ========================================================

    def get_device_statistics(self) -> dict:

        return self.device_repository.get_statistics()

    def get_discovery_statistics(self) -> dict:

        return self.discovery_repository.get_statistics()

    def get_session_statistics(
        self,
        session_id: int,
    ) -> dict:

        return (
            self.discovery_repository.get_session_statistics(
                session_id
            )
        )

    def get_device_type_statistics(self) -> list[dict]:

        return (
            self.device_repository.get_device_type_statistics()
        )

    def get_connection_type_statistics(self) -> list[dict]:

        return (
            self.device_repository
            .get_connection_type_statistics()
        )

    def get_discovery_method_statistics(self) -> list[dict]:

        return (
            self.device_repository
            .get_discovery_method_statistics()
        )

    def get_filter_options(self) -> dict:

        return self.device_repository.get_filter_options()

    # ========================================================
    # DASHBOARD DATA
    # ========================================================

    def get_dashboard_data(self) -> dict:

        latest_session = self.get_latest_session()

        return {
            "device_statistics":
                self.get_device_statistics(),

            "discovery_statistics":
                self.get_discovery_statistics(),

            "device_types":
                self.get_device_type_statistics(),

            "connection_types":
                self.get_connection_type_statistics(),

            "discovery_methods":
                self.get_discovery_method_statistics(),

            "latest_session": (
                latest_session.to_dict()
                if latest_session is not None
                else None
            ),

            "recent_sessions": [
                session.to_dict()
                for session in self.get_recent_sessions(10)
            ],

            "recent_records": [
                record.to_dict()
                for record in self.get_recent_records(10)
            ],

            "recent_devices": [
                device.to_dict()
                for device in
                self.device_repository
                .get_recently_discovered_devices(10)
            ],
        }