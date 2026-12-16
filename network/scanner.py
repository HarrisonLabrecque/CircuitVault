"""
CircuitVault - Network Scanner
Version: 0.3.1

Responsibilities:
    - Coordinate network and USB discovery
    - Manage discovery sessions
    - Integrate mDNS discovery
    - Integrate serial discovery
    - Classify discovered devices
    - Prevent duplicate observations
    - Manage discovery cancellation
    - Report discovery progress
    - Collect discovery statistics
    - Generate discovery records
    - Log engine results and rejected observations

Revision: dual-stack mDNS diagnostics; existing USB and registration APIs retained.
Hardware and integration tests remain pending.
"""

import logging
import time

from copy import deepcopy
from threading import Event, Lock
from typing import Callable, Optional
from collections import Counter

from models.device import normalize_enum

from models.discovered_device import DiscoveredDevice

from models.discovery_record import (
    DiscoveryType,
    DiscoverySession,
    DiscoveryRecord,
)

from network.interface_manager import InterfaceManager
from network.mdns_discovery import MDNSDiscovery
from network.serial_discovery import SerialDiscovery
from network.device_classifier import DeviceClassifier


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class ScannerError(RuntimeError):
    """Raised when device discovery fails."""


class ScannerBusyError(ScannerError):
    """Raised when a discovery operation is already running."""


# ============================================================
# NETWORK SCANNER
# ============================================================

class NetworkScanner:
    """Coordinate CircuitVault device discovery operations."""

    def __init__(
        self,
        interface_manager: Optional[InterfaceManager] = None,
        mdns_discovery: Optional[MDNSDiscovery] = None,
        serial_discovery: Optional[SerialDiscovery] = None,
        device_classifier: Optional[DeviceClassifier] = None,
    ):

        self.interface_manager = (
            interface_manager
            if interface_manager is not None
            else InterfaceManager()
        )

        self.mdns_discovery = (
            mdns_discovery
            if mdns_discovery is not None
            else MDNSDiscovery(
                interface_manager=self.interface_manager
            )
        )

        self.serial_discovery = (
            serial_discovery
            if serial_discovery is not None
            else SerialDiscovery()
        )

        self.device_classifier = (
            device_classifier
            if device_classifier is not None
            else DeviceClassifier()
        )

        self._state_lock = Lock()

        self._cancel_event = Event()

        self._running = False

        self._results: list[DiscoveredDevice] = []

        self._observation_keys: set[tuple] = set()

        self._errors: list[str] = []

        self._session: Optional[DiscoverySession] = None

        self._duration = 0.0

        self._progress = 0

        self._status_message = "Ready"

    # ========================================================
    # SCANNER STATE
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

        with self._state_lock:
            return self._duration

    @property
    def progress(self) -> int:

        with self._state_lock:
            return self._progress

    @property
    def status_message(self) -> str:

        with self._state_lock:
            return self._status_message

    def get_session(self) -> Optional[DiscoverySession]:
        """Return a snapshot of the latest session."""

        with self._state_lock:
            return deepcopy(self._session)

    def get_results(self) -> list[DiscoveredDevice]:
        """Return independent discovery result snapshots."""

        with self._state_lock:
            return deepcopy(self._results)

    def get_result_count(self) -> int:

        with self._state_lock:
            return len(self._results)

    def get_errors(self) -> list[str]:

        with self._state_lock:
            return list(self._errors)

    # ========================================================
    # INTERFACE MANAGEMENT
    # ========================================================

    def get_available_interfaces(self) -> list[dict]:
        """Return eligible local discovery interfaces."""

        interfaces = (
            self.interface_manager.get_discovery_interfaces()
        )

        return [
            interface.to_dict()
            for interface in interfaces
        ]

    def get_preferred_interface(self) -> Optional[dict]:
        """Suggest a network interface for user selection."""

        interface = (
            self.interface_manager.get_preferred_interface()
        )

        if interface is None:
            return None

        return interface.to_dict()

    def get_network_summary(self) -> dict:

        return self.interface_manager.get_network_summary()

    def validate_interface(
        self,
        interface_name: str
    ) -> None:
        """Validate an explicitly selected local interface."""

        if (
            not isinstance(interface_name, str)
            or not interface_name.strip()
        ):
            raise ScannerError(
                "A network interface must be selected."
            )

        eligible_interfaces = (
            self.interface_manager.get_discovery_interfaces()
        )

        eligible_names = {
            interface.name
            for interface in eligible_interfaces
        }

        if interface_name not in eligible_names:

            raise ScannerError(
                f"Interface is unavailable or ineligible: "
                f"{interface_name}"
            )

    # ========================================================
    # SESSION MANAGEMENT
    # ========================================================

    def _initialize_scan(
        self,
        discovery_type: DiscoveryType,
        interface_name: str = "",
    ) -> None:

        session = DiscoverySession.create(
            discovery_type=discovery_type,
            interface_name=interface_name,
        )

        with self._state_lock:

            if self._running:

                raise ScannerBusyError(
                    "A discovery operation is already running."
                )

            self._cancel_event.clear()

            self._running = True

            self._results = []

            self._observation_keys = set()

            self._errors = []

            self._duration = 0.0

            self._progress = 0

            self._status_message = (
                "Initializing discovery..."
            )

            self._session = session

    def _complete_session(self) -> None:

        with self._state_lock:

            if (
                self._session is not None
                and self._session.is_running
            ):

                self._session.complete(
                    devices_found=len(self._results)
                )

    def _cancel_session(self) -> None:

        with self._state_lock:

            if (
                self._session is not None
                and self._session.is_running
            ):

                self._session.cancel(
                    devices_found=len(self._results)
                )

    def _fail_session(self, message: str) -> None:

        with self._state_lock:

            if (
                self._session is not None
                and self._session.is_running
            ):

                self._session.fail(
                    error_message=message,
                    devices_found=len(self._results),
                )

    # ========================================================
    # CANCELLATION
    # ========================================================

    def cancel(self) -> None:
        """Request cancellation of the active discovery."""

        with self._state_lock:

            if not self._running:
                return

            self._cancel_event.set()

            self._status_message = (
                "Cancelling discovery..."
            )

        self.mdns_discovery.cancel()

        self.serial_discovery.cancel()

        LOGGER.info(
            "CircuitVault discovery cancellation requested."
        )

    # ========================================================
    # ERROR MANAGEMENT
    # ========================================================

    def _record_error(self, message: str) -> None:

        message = str(message).strip()

        if not message:
            message = "Unknown discovery error."

        with self._state_lock:

            if message not in self._errors:
                self._errors.append(message)

        LOGGER.warning("%s", message)

    def _collect_engine_errors(
        self,
        engine_name: str,
        errors: list[str],
    ) -> None:

        for error in errors:

            self._record_error(
                f"{engine_name}: {error}"
            )

    # ========================================================
    # CALLBACK MANAGEMENT
    # ========================================================

    def _notify_progress(
        self,
        callback: Optional[Callable[[int, str], None]],
        progress: int,
        message: str,
    ) -> None:

        progress = max(0, min(100, int(progress)))

        with self._state_lock:

            self._progress = max(
                self._progress,
                progress,
            )

            self._status_message = message

            current_progress = self._progress

        if callback is None:
            return

        try:

            callback(
                current_progress,
                message,
            )

        except Exception:

            LOGGER.exception(
                "Scanner progress callback failed."
            )

    @staticmethod
    def _notify_device(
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
                "Scanner device callback failed."
            )

    def _create_progress_callback(
        self,
        callback: Optional[Callable[[int, str], None]],
        start: int,
        end: int,
        prefix: str,
        engine,
    ) -> Callable[[int, str], None]:
        """Map engine progress into overall scanner progress."""

        def update(progress: int, message: str) -> None:

            if self.is_cancelled:
                engine.cancel()
                return

            progress = max(
                0,
                min(100, int(progress))
            )

            mapped_progress = start + int(
                (progress / 100) * (end - start)
            )

            self._notify_progress(
                callback,
                mapped_progress,
                f"{prefix}: {message}",
            )

        return update

    # ========================================================
    # DUPLICATE HANDLING
    # ========================================================

    @staticmethod
    def get_observation_key(
        device: DiscoveredDevice
    ) -> tuple:
        """
        Identify repeated observations.

        Different services or USB interfaces are preserved
        because they may belong to distinct observations.
        """

        if device.is_usb_device:

            return (
                "USB",
                device.serial_port.casefold(),
                device.vendor_id,
                device.product_id,
                device.serial_number,
            )

        return (
            "Network",
            device.service_type.casefold(),
            device.service_name.casefold(),
            device.hostname.casefold(),
            device.ip_address,
            device.port,
        )

    def is_duplicate(
        self,
        device: DiscoveredDevice
    ) -> bool:

        key = self.get_observation_key(device)

        with self._state_lock:
            return key in self._observation_keys

    def _add_result(
        self,
        device: DiscoveredDevice
    ) -> bool:

        key = self.get_observation_key(device)

        with self._state_lock:

            if key in self._observation_keys:
                return False

            self._observation_keys.add(key)

            self._results.append(
                deepcopy(device)
            )

            if (
                self._session is not None
                and self._session.is_running
            ):

                self._session.update_devices_found(
                    len(self._results)
                )

        return True

    # ========================================================
    # DEVICE CLASSIFICATION
    # ========================================================

    def _process_device(
        self,
        device: DiscoveredDevice,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,
    ) -> None:

        if self.is_cancelled:
            return

        if not isinstance(device, DiscoveredDevice):

            self._record_error(
                "Discovery engine returned an invalid device."
            )

            return

        if self.is_duplicate(device):
            LOGGER.debug("Duplicate observation skipped: %s", device.name)
            return

        try:

            observation = deepcopy(device)

            LOGGER.debug("Validating observation: %s", observation.name)
            observation.validate()

            try:

                self.device_classifier.classify(
                    observation,
                    apply_result=True,
                )

            except Exception as error:

                self._record_error(
                    f"Classification failed for "
                    f"{observation.name}: {error}"
                )

            if self.is_cancelled:
                return

            if self._add_result(observation):
                LOGGER.info("Accepted observation: %s | %s",
                            observation.name, observation.device_type)

                self._notify_device(
                    device_callback,
                    observation,
                )

        except Exception as error:

            self._record_error(
                f"Unable to process device "
                f"{device.name}: {error}"
            )

    def _create_device_callback(
        self,
        callback: Optional[
            Callable[[DiscoveredDevice], None]
        ],
    ) -> Callable[[DiscoveredDevice], None]:

        def process(device: DiscoveredDevice) -> None:

            self._process_device(
                device,
                device_callback=callback,
            )

        return process

    # ========================================================
    # NETWORK DISCOVERY
    # ========================================================

    def _run_network_discovery(
        self,
        interface_name: str,
        progress_callback: Optional[
            Callable[[int, str], None]
        ],
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ],
        start_progress: int = 0,
        end_progress: int = 100,
    ) -> None:

        if self.is_cancelled:
            return

        try:

            self._notify_progress(
                progress_callback,
                start_progress,
                "Starting network discovery...",
            )

            if self.is_cancelled:
                return

            LOGGER.info("Network discovery interface: %s", interface_name)
            results = self.mdns_discovery.discover(
                interface_name=interface_name,

                progress_callback=(
                    self._create_progress_callback(
                        progress_callback,
                        start_progress,
                        end_progress,
                        "Network",
                        self.mdns_discovery,
                    )
                ),

                device_callback=(
                    self._create_device_callback(
                        device_callback
                    )
                ),
            )

            LOGGER.info("mDNS engine returned %d observations", len(results))
            # Report protocol diagnostics without changing discovery records.
            statistics = getattr(self.mdns_discovery, "get_statistics", None)
            if callable(statistics):
                LOGGER.info("mDNS statistics: %s", statistics())
            if not results and not self.is_cancelled:
                LOGGER.warning("No mDNS observations received on %s; check adapter selection and service advertisements.", interface_name)

            # Process returned observations that were not
            # already delivered through the callback.

            for device in results:

                if self.is_cancelled:
                    break

                self._process_device(
                    device,
                    device_callback,
                )

        finally:

            LOGGER.info("Scanner accepted %d observations so far", self.get_result_count())
            self._collect_engine_errors(
                "mDNS",
                self.mdns_discovery.get_errors(),
            )

    # ========================================================
    # USB DISCOVERY
    # ========================================================

    def _run_usb_discovery(
        self,
        progress_callback: Optional[
            Callable[[int, str], None]
        ],
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ],
        start_progress: int = 0,
        end_progress: int = 100,
    ) -> None:

        if self.is_cancelled:
            return

        try:

            self._notify_progress(
                progress_callback,
                start_progress,
                "Starting USB discovery...",
            )

            if self.is_cancelled:
                return

            results = self.serial_discovery.discover(

                progress_callback=(
                    self._create_progress_callback(
                        progress_callback,
                        start_progress,
                        end_progress,
                        "USB",
                        self.serial_discovery,
                    )
                ),

                device_callback=(
                    self._create_device_callback(
                        device_callback
                    )
                ),
            )

            for device in results:

                if self.is_cancelled:
                    break

                self._process_device(
                    device,
                    device_callback,
                )

        finally:

            self._collect_engine_errors(
                "Serial",
                self.serial_discovery.get_errors(),
            )

    # ========================================================
    # MAIN DISCOVERY OPERATION
    # ========================================================

    def scan(
        self,
        discovery_type: DiscoveryType = DiscoveryType.COMBINED,
        interface_name: str = "",
        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,
    ) -> list[DiscoveredDevice]:
        """
        Execute a device discovery operation.

        Network discovery requires an explicitly selected
        interface on a network where discovery is authorized.

        This method is blocking and should be executed in
        a background worker when used by the GUI.
        """

        discovery_type = normalize_enum(
            discovery_type,
            DiscoveryType,
        )

        if discovery_type == DiscoveryType.USB:
            interface_name = ""

        self._initialize_scan(
            discovery_type,
            interface_name,
        )

        started_at = time.monotonic()

        try:

            self.device_classifier.reset_statistics()

            self._notify_progress(
                progress_callback,
                0,
                "Initializing device discovery...",
            )

            if self.is_cancelled:

                self._cancel_session()

                return self.get_results()

            if discovery_type in (
                DiscoveryType.NETWORK,
                DiscoveryType.COMBINED,
            ):

                self.validate_interface(
                    interface_name
                )

            # Network-only discovery.

            if discovery_type == DiscoveryType.NETWORK:

                self._run_network_discovery(
                    interface_name=interface_name,
                    progress_callback=progress_callback,
                    device_callback=device_callback,
                    start_progress=5,
                    end_progress=95,
                )

            # USB-only discovery.

            elif discovery_type == DiscoveryType.USB:

                self._run_usb_discovery(
                    progress_callback=progress_callback,
                    device_callback=device_callback,
                    start_progress=5,
                    end_progress=95,
                )

            # Combined discovery.

            elif discovery_type == DiscoveryType.COMBINED:

                failures = []

                try:

                    self._run_network_discovery(
                        interface_name=interface_name,
                        progress_callback=progress_callback,
                        device_callback=device_callback,
                        start_progress=5,
                        end_progress=75,
                    )

                except Exception as error:

                    message = (
                        f"Network discovery failed: {error}"
                    )

                    failures.append(message)

                    self._record_error(message)

                if not self.is_cancelled:

                    try:

                        self._run_usb_discovery(
                            progress_callback=progress_callback,
                            device_callback=device_callback,
                            start_progress=75,
                            end_progress=95,
                        )

                    except Exception as error:

                        message = (
                            f"USB discovery failed: {error}"
                        )

                        failures.append(message)

                        self._record_error(message)

                if failures and not self.is_cancelled:

                    raise ScannerError(
                        "; ".join(failures)
                    )

            # Finalize discovery session.

            if self.is_cancelled:

                self._cancel_session()

                self._notify_progress(
                    progress_callback,
                    self.progress,
                    "Discovery cancelled.",
                )

            else:

                self._complete_session()

                self._notify_progress(
                    progress_callback,
                    100,
                    (
                        "Discovery completed. "
                        f"{self.get_result_count()} "
                        "observations found."
                    ),
                )

            return self.get_results()

        except Exception as error:

            if self.is_cancelled:

                self._cancel_session()

                self._notify_progress(
                    progress_callback,
                    self.progress,
                    "Discovery cancelled.",
                )

                return self.get_results()

            message = str(error) or type(error).__name__

            self._record_error(message)

            self._fail_session(message)

            self._notify_progress(
                progress_callback,
                self.progress,
                f"Discovery failed: {message}",
            )

            LOGGER.exception(
                "CircuitVault discovery failed."
            )

            raise ScannerError(message) from error

        finally:

            with self._state_lock:

                # Ensure an interrupted operation does not
                # leave an in-memory session marked Running.

                if (
                    self._session is not None
                    and self._session.is_running
                ):

                    self._session.cancel(
                        devices_found=len(self._results)
                    )

                self._duration = round(
                    time.monotonic() - started_at,
                    3,
                )

                self._running = False

            LOGGER.info(
                "Discovery ended after %.3f seconds.",
                self.duration,
            )

    # ========================================================
    # CONVENIENCE METHODS
    # ========================================================

    def scan_network(
        self,
        interface_name: str,
        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,
    ) -> list[DiscoveredDevice]:

        return self.scan(
            discovery_type=DiscoveryType.NETWORK,
            interface_name=interface_name,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    def scan_usb(
        self,
        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,
    ) -> list[DiscoveredDevice]:

        return self.scan(
            discovery_type=DiscoveryType.USB,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    def scan_combined(
        self,
        interface_name: str,
        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None,
    ) -> list[DiscoveredDevice]:

        return self.scan(
            discovery_type=DiscoveryType.COMBINED,
            interface_name=interface_name,
            progress_callback=progress_callback,
            device_callback=device_callback,
        )

    # ========================================================
    # RESULT FILTERING
    # ========================================================

    def get_network_devices(self) -> list[DiscoveredDevice]:

        return [
            device
            for device in self.get_results()
            if device.is_network_device
        ]

    def get_usb_devices(self) -> list[DiscoveredDevice]:

        return [
            device
            for device in self.get_results()
            if device.is_usb_device
        ]

    def get_classified_devices(
        self
    ) -> list[DiscoveredDevice]:

        return [
            device
            for device in self.get_results()
            if device.is_classified
        ]

    def get_unknown_devices(
        self
    ) -> list[DiscoveredDevice]:

        return [
            device
            for device in self.get_results()
            if not device.is_classified
        ]

    def get_devices_by_type(
        self,
        device_type: str,
    ) -> list[DiscoveredDevice]:

        target = str(device_type).strip().casefold()

        return [
            device
            for device in self.get_results()
            if device.device_type.casefold() == target
        ]

    def get_high_confidence_devices(
        self,
        minimum_confidence: float = 0.75,
    ) -> list[DiscoveredDevice]:

        if isinstance(minimum_confidence, bool):

            raise ValueError(
                "Confidence must be numeric."
            )

        minimum_confidence = float(
            minimum_confidence
        )

        if not 0.0 <= minimum_confidence <= 1.0:

            raise ValueError(
                "Confidence must be between 0.0 and 1.0."
            )

        return [
            device
            for device in self.get_results()
            if (
                device.classification_confidence
                >= minimum_confidence
            )
        ]

    # ========================================================
    # DISCOVERY RECORD GENERATION
    # ========================================================

    def create_discovery_records(
        self,
        session_id: int,
    ) -> list[DiscoveryRecord]:
        """
        Convert observations into persistent record models.

        The session must first be saved by the discovery
        repository to obtain a valid database identifier.
        """

        if type(session_id) is not int or session_id <= 0:

            raise ValueError(
                "Session ID must be a positive integer."
            )

        with self._state_lock:

            if self._running:

                raise ScannerBusyError(
                    "Wait until discovery has finished."
                )

            results = deepcopy(self._results)

        return [
            DiscoveryRecord.from_discovered_device(
                session_id=session_id,
                device=device,
            )
            for device in results
        ]

    # ========================================================
    # STATISTICS
    # ========================================================

    def get_statistics(self) -> dict:

        with self._state_lock:

            results = deepcopy(self._results)

            session = deepcopy(self._session)

            running = self._running

            duration = self._duration

            progress = self._progress

            status_message = self._status_message

            error_count = len(self._errors)

        device_types = Counter(
            device.device_type
            for device in results
        )

        manufacturers = Counter(
            device.manufacturer or "Unknown"
            for device in results
        )

        connection_types = Counter(
            device.connection_type.value
            for device in results
        )

        discovery_methods = Counter(
            device.discovery_method.value
            for device in results
        )

        candidate_identities = {
            device.identity_key
            for device in results
        }

        classified_count = sum(
            device.is_classified
            for device in results
        )

        average_confidence = (
            sum(
                device.classification_confidence
                for device in results
            ) / len(results)
            if results
            else 0.0
        )

        return {
            "is_running": running,

            "is_cancelled": self.is_cancelled,

            "duration_seconds": duration,

            "progress": progress,

            "status_message": status_message,

            "session_status": (
                session.status.value
                if session is not None
                else "Not Started"
            ),

            "discovery_type": (
                session.discovery_type.value
                if session is not None
                else None
            ),

            "interface_name": (
                session.interface_name
                if session is not None
                else None
            ),

            "total_observations": len(results),

            "candidate_identity_count": len(
                candidate_identities
            ),

            "network_devices": sum(
                device.is_network_device
                for device in results
            ),

            "usb_devices": sum(
                device.is_usb_device
                for device in results
            ),

            "classified_devices": classified_count,

            "unknown_devices": (
                len(results) - classified_count
            ),

            "registered_devices": sum(
                device.is_registered
                for device in results
            ),

            "average_confidence": round(
                average_confidence,
                4,
            ),

            "average_confidence_percentage": round(
                average_confidence * 100,
                2,
            ),

            "device_types": dict(device_types),

            "manufacturers": dict(manufacturers),

            "connection_types": dict(connection_types),

            "discovery_methods": dict(discovery_methods),

            "error_count": error_count,
        }

    def get_discovery_summary(self) -> dict:

        session = self.get_session()

        return {
            "session": (
                session.to_dict()
                if session is not None
                else None
            ),

            "statistics": self.get_statistics(),

            "devices": [
                device.to_dict()
                for device in self.get_results()
            ],

            "errors": self.get_errors(),
        }

    # ========================================================
    # RESET
    # ========================================================

    def reset(self) -> None:
        """Clear the latest scanner results."""

        with self._state_lock:

            if self._running:

                raise ScannerBusyError(
                    "Cannot reset an active scanner."
                )

            self._results = []

            self._observation_keys.clear()

            self._errors = []

            self._session = None

            self._duration = 0.0

            self._progress = 0

            self._status_message = "Ready"

            self._cancel_event.clear()

            self.device_classifier.reset_statistics()


# ============================================================
# DEVELOPMENT ENTRY POINT
# ============================================================

if __name__ == "__main__":

    from pprint import pprint

    logging.basicConfig(
        level=logging.DEBUG,
        format="%(levelname)s | %(message)s",
    )

    scanner = NetworkScanner()

    print("\nCIRCUITVAULT DEVICE SCANNER")
    print("=" * 60)

    print("\n1. Network discovery")
    print("2. USB discovery")
    print("3. Combined discovery")

    try:

        selection = input(
            "\nSelect discovery mode: "
        ).strip()

        modes = {
            "1": DiscoveryType.NETWORK,
            "2": DiscoveryType.USB,
            "3": DiscoveryType.COMBINED,
        }

        if selection not in modes:

            raise ValueError(
                "Invalid discovery mode."
            )

        discovery_type = modes[selection]

        interface_name = ""

        if discovery_type in (
            DiscoveryType.NETWORK,
            DiscoveryType.COMBINED,
        ):

            interfaces = (
                scanner.get_available_interfaces()
            )

            if not interfaces:

                raise ScannerError(
                    "No eligible network interfaces found."
                )

            print("\nAVAILABLE NETWORK INTERFACES")

            for index, interface in enumerate(
                interfaces,
                start=1,
            ):

                print(
                    f"{index}. "
                    f"{interface['name']} "
                    f"({interface['primary_ipv4']})"
                )

            print(
                "\nSelect only a local network where "
                "you have permission to discover devices."
            )

            interface_selection = int(
                input("\nSelect interface: ")
            )

            if not (
                1 <= interface_selection <= len(interfaces)
            ):

                raise ValueError(
                    "Invalid interface selection."
                )

            interface_name = interfaces[
                interface_selection - 1
            ]["name"]

            confirmation = input(
                "Start authorized discovery? [y/N]: "
            )

            if confirmation.strip().lower() != "y":

                raise SystemExit(0)

        scanner.scan(
            discovery_type=discovery_type,
            interface_name=interface_name,

            progress_callback=lambda progress, message:
                print(f"[{progress:3d}%] {message}"),

            device_callback=lambda device:
                print(
                    f"Found: {device.display_name} | "
                    f"{device.device_type}"
                ),
        )

    except KeyboardInterrupt:

        scanner.cancel()

        print("\nDiscovery interrupted.")

    except (ValueError, ScannerError) as error:

        print(f"\nError: {error}")

    finally:

        print("\nDISCOVERED DEVICES")

        for device in scanner.get_results():

            print(f"\n{device}")

        print("\nDISCOVERY STATISTICS")

        pprint(scanner.get_statistics())

        errors = scanner.get_errors()

        if errors:

            print("\nDISCOVERY ERRORS")

            for error in errors:

                print(f" - {error}")