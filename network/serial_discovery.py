"""
CircuitVault - Serial Device Discovery
Version: 0.3.0

Responsibilities:
    - Enumerate local serial ports
    - Detect USB-connected serial devices
    - Retrieve USB vendor and product identifiers
    - Retrieve manufacturer and product information
    - Retrieve hardware identifiers
    - Create DiscoveredDevice objects
    - Prevent duplicate observations
    - Support discovery cancellation
    - Report discovery progress
    - Provide discovery statistics
"""

import logging
import time

from threading import Event, Lock
from typing import Callable, Optional

from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo

from models.discovered_device import DiscoveredDevice


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class SerialDiscoveryError(RuntimeError):
    """Raised when serial device discovery fails."""


# ============================================================
# SERIAL DISCOVERY ENGINE
# ============================================================

class SerialDiscovery:
    """Discover locally connected USB serial devices."""

    def __init__(
        self,
        include_non_usb: bool = False
    ):

        if type(include_non_usb) is not bool:
            raise ValueError(
                "include_non_usb must be a boolean."
            )

        self.include_non_usb = include_non_usb

        self._cancel_event = Event()
        self._state_lock = Lock()

        self._running = False

        self._results: list[DiscoveredDevice] = []
        self._errors: list[str] = []

        self._duration = 0.0
        self._total_ports = 0
        self._skipped_ports = 0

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
        """Request cancellation of serial discovery."""

        self._cancel_event.set()

        LOGGER.info(
            "Serial discovery cancellation requested."
        )

    def get_results(self) -> list[DiscoveredDevice]:
        """Return the latest discovery results."""

        with self._state_lock:
            return list(self._results)

    def get_errors(self) -> list[str]:
        """Return discovery errors."""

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
    # SERIAL PORT ENUMERATION
    # ========================================================

    def enumerate_ports(self) -> list[ListPortInfo]:
        """Enumerate available local serial ports."""

        try:

            ports = list(
                list_ports.comports(
                    include_links=False
                )
            )

            ports.sort(
                key=lambda port: port.device.casefold()
            )

            LOGGER.info(
                "Detected %s serial ports.",
                len(ports)
            )

            return ports

        except Exception as error:

            raise SerialDiscoveryError(
                f"Unable to enumerate serial ports: {error}"
            ) from error

    @staticmethod
    def normalize_text(value) -> str:
        """Normalize optional serial port information."""

        if value is None:
            return ""

        return str(value).strip()

    @staticmethod
    def normalize_usb_identifier(
        value
    ) -> Optional[int]:
        """Normalize a USB vendor or product identifier."""

        if value is None:
            return None

        if type(value) is not int:
            return None

        if not 0 <= value <= 65535:
            return None

        return value

    # ========================================================
    # USB DEVICE IDENTIFICATION
    # ========================================================

    def is_usb_port(
        self,
        port: ListPortInfo
    ) -> bool:
        """Determine whether a port has USB identification."""

        vendor_id = self.normalize_usb_identifier(
            port.vid
        )

        product_id = self.normalize_usb_identifier(
            port.pid
        )

        if (
            vendor_id is not None
            and product_id is not None
        ):
            return True

        hardware_id = self.normalize_text(
            port.hwid
        ).upper()

        return hardware_id.startswith("USB")

    def is_eligible_port(
        self,
        port: ListPortInfo
    ) -> bool:
        """Determine whether a port should be discovered."""

        if not self.normalize_text(port.device):
            return False

        if self.is_usb_port(port):
            return True

        return self.include_non_usb

    # ========================================================
    # PORT INFORMATION
    # ========================================================

    def get_port_name(
        self,
        port: ListPortInfo
    ) -> str:
        """Determine a readable serial device name."""

        product = self.normalize_text(
            port.product
        )

        description = self.normalize_text(
            port.description
        )

        device = self.normalize_text(
            port.device
        )

        if product and product.casefold() != "n/a":
            return product

        if (
            description
            and description.casefold() != "n/a"
        ):
            return description

        return f"Serial Device ({device})"

    def get_manufacturer(
        self,
        port: ListPortInfo
    ) -> str:

        manufacturer = self.normalize_text(
            port.manufacturer
        )

        if manufacturer.casefold() == "n/a":
            return ""

        return manufacturer

    def get_product(
        self,
        port: ListPortInfo
    ) -> str:

        product = self.normalize_text(
            port.product
        )

        if product.casefold() == "n/a":
            return ""

        return product

    def get_serial_number(
        self,
        port: ListPortInfo
    ) -> str:

        serial_number = self.normalize_text(
            port.serial_number
        )

        if serial_number.casefold() == "n/a":
            return ""

        return serial_number

    # ========================================================
    # USB IDENTIFIER FORMATTING
    # ========================================================

    @staticmethod
    def format_usb_identifier(
        value: Optional[int]
    ) -> str:

        if value is None:
            return ""

        return f"0x{value:04X}"

    def get_usb_identifier(
        self,
        port: ListPortInfo
    ) -> str:

        vendor_id = self.normalize_usb_identifier(
            port.vid
        )

        product_id = self.normalize_usb_identifier(
            port.pid
        )

        if (
            vendor_id is None
            or product_id is None
        ):
            return ""

        return (
            f"{vendor_id:04X}:"
            f"{product_id:04X}"
        )

    # ========================================================
    # METADATA COLLECTION
    # ========================================================

    def create_port_metadata(
        self,
        port: ListPortInfo
    ) -> dict:
        """Collect JSON-compatible serial port information."""

        vendor_id = self.normalize_usb_identifier(
            port.vid
        )

        product_id = self.normalize_usb_identifier(
            port.pid
        )

        return {
            "source": "Serial",

            "device": self.normalize_text(
                port.device
            ),

            "name": self.normalize_text(
                port.name
            ),

            "description": self.normalize_text(
                port.description
            ),

            "hardware_id": self.normalize_text(
                port.hwid
            ),

            "manufacturer": self.get_manufacturer(
                port
            ),

            "product": self.get_product(
                port
            ),

            "serial_number": self.get_serial_number(
                port
            ),

            "location": self.normalize_text(
                port.location
            ),

            "interface": self.normalize_text(
                port.interface
            ),

            "vendor_id": vendor_id,

            "product_id": product_id,

            "vendor_id_hex":
                self.format_usb_identifier(vendor_id),

            "product_id_hex":
                self.format_usb_identifier(product_id),

            "usb_identifier":
                self.get_usb_identifier(port),

            "is_usb": self.is_usb_port(port),
        }

    # ========================================================
    # DEVICE CONSTRUCTION
    # ========================================================

    def create_discovered_device(
        self,
        port: ListPortInfo
    ) -> Optional[DiscoveredDevice]:
        """Convert a USB serial port into a device observation."""

        if not self.is_eligible_port(port):
            return None

        # The current database schema represents Serial
        # discovery as USB. Do not incorrectly register
        # non-USB ports as USB devices.

        if not self.is_usb_port(port):
            return None

        serial_port = self.normalize_text(
            port.device
        )

        if not serial_port:
            return None

        return DiscoveredDevice.from_serial(
            name=self.get_port_name(port),

            serial_port=serial_port,

            manufacturer=self.get_manufacturer(
                port
            ),

            model=self.get_product(port),

            serial_number=self.get_serial_number(
                port
            ),

            vendor_id=self.normalize_usb_identifier(
                port.vid
            ),

            product_id=self.normalize_usb_identifier(
                port.pid
            ),

            metadata=self.create_port_metadata(
                port
            ),

            device_type="Unknown",

            classification_confidence=0.0,
        )

    # ========================================================
    # DUPLICATE HANDLING
    # ========================================================

    @staticmethod
    def get_observation_key(
        device: DiscoveredDevice
    ) -> tuple:
        """Identify repeated observations of a serial port."""

        return (
            device.serial_port.casefold(),
            device.vendor_id,
            device.product_id,
            device.serial_number,
        )

    def add_result(
        self,
        device: DiscoveredDevice
    ) -> bool:
        """Add a unique device observation."""

        key = self.get_observation_key(device)

        with self._state_lock:

            for existing in self._results:

                if (
                    self.get_observation_key(existing)
                    == key
                ):
                    return False

            self._results.append(device)

        return True

    # ========================================================
    # CALLBACK MANAGEMENT
    # ========================================================

    @staticmethod
    def notify_progress(
        callback: Optional[
            Callable[[int, str], None]
        ],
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
                "Serial discovery progress callback failed."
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
                "Serial device callback failed."
            )

    # ========================================================
    # MAIN DISCOVERY OPERATION
    # ========================================================

    def discover(
        self,
        progress_callback: Optional[
            Callable[[int, str], None]
        ] = None,
        device_callback: Optional[
            Callable[[DiscoveredDevice], None]
        ] = None
    ) -> list[DiscoveredDevice]:
        """
        Enumerate USB serial devices.

        This operation does not open serial ports,
        transmit commands, or modify connected devices.

        Run in a worker thread when used by the GUI.
        """

        with self._state_lock:

            if self._running:

                raise SerialDiscoveryError(
                    "Serial discovery is already running."
                )

            self._running = True

            self._cancel_event.clear()

            self._results = []
            self._errors = []

            self._duration = 0.0
            self._total_ports = 0
            self._skipped_ports = 0

        started_at = time.monotonic()

        try:

            self.notify_progress(
                progress_callback,
                0,
                "Initializing serial discovery..."
            )

            if self.is_cancelled:
                return self.get_results()

            ports = self.enumerate_ports()

            self._total_ports = len(ports)

            self.notify_progress(
                progress_callback,
                10,
                f"Detected {self._total_ports} serial ports."
            )

            if not ports:

                if not self.is_cancelled:

                    self.notify_progress(
                        progress_callback,
                        100,
                        "No serial ports detected."
                    )

                return self.get_results()

            for index, port in enumerate(ports):

                if self.is_cancelled:
                    break

                try:

                    device = self.create_discovered_device(
                        port
                    )

                    if device is None:

                        self._skipped_ports += 1

                    elif self.add_result(device):

                        self.notify_device(
                            device_callback,
                            device
                        )

                except Exception as error:

                    self._record_error(
                        f"Unable to process port "
                        f"{port.device}: {error}"
                    )

                progress = 10 + int(
                    ((index + 1) / len(ports)) * 89
                )

                self.notify_progress(
                    progress_callback,
                    progress,
                    (
                        f"Processed {index + 1} "
                        f"of {len(ports)} serial ports."
                    )
                )

            if not self.is_cancelled:

                self.notify_progress(
                    progress_callback,
                    100,
                    (
                        "Serial discovery completed. "
                        f"{self.get_result_count()} "
                        "USB serial observations found."
                    )
                )

            return self.get_results()

        except Exception as error:

            self._record_error(str(error))

            LOGGER.exception(
                "Serial discovery failed."
            )

            raise SerialDiscoveryError(
                f"Serial discovery failed: {error}"
            ) from error

        finally:

            self._duration = round(
                time.monotonic() - started_at,
                3
            )

            with self._state_lock:
                self._running = False

            if self.is_cancelled:

                LOGGER.info(
                    "Serial discovery cancelled."
                )

            LOGGER.info(
                "Serial discovery ended after %.3f seconds.",
                self._duration
            )

    # ========================================================
    # PORT RETRIEVAL
    # ========================================================

    def get_available_ports(self) -> list[dict]:
        """Return information about eligible serial ports."""

        return [
            self.create_port_metadata(port)
            for port in self.enumerate_ports()
            if self.is_eligible_port(port)
        ]

    def get_usb_ports(self) -> list[dict]:
        """Return locally connected USB serial ports."""

        return [
            self.create_port_metadata(port)
            for port in self.enumerate_ports()
            if self.is_usb_port(port)
        ]

    def get_port(
        self,
        port_name: str
    ) -> Optional[dict]:
        """Retrieve information about a specific port."""

        if (
            not isinstance(port_name, str)
            or not port_name.strip()
        ):

            raise ValueError(
                "Serial port name is required."
            )

        target = port_name.strip().casefold()

        for port in self.enumerate_ports():

            if port.device.casefold() == target:

                return self.create_port_metadata(
                    port
                )

        return None

    def is_port_available(
        self,
        port_name: str
    ) -> bool:
        """Check whether a port appears in local enumeration."""

        return self.get_port(port_name) is not None

    # ========================================================
    # DISCOVERY STATISTICS
    # ========================================================

    def get_statistics(self) -> dict:
        """Return statistics for the latest discovery."""

        results = self.get_results()

        manufacturers = {}
        device_types = {}
        usb_identifiers = {}

        serial_numbers = set()

        for device in results:

            manufacturer = (
                device.manufacturer or "Unknown"
            )

            manufacturers[manufacturer] = (
                manufacturers.get(manufacturer, 0) + 1
            )

            device_type = device.device_type

            device_types[device_type] = (
                device_types.get(device_type, 0) + 1
            )

            identifier = (
                device.usb_identifier or "Unknown"
            )

            usb_identifiers[identifier] = (
                usb_identifiers.get(identifier, 0) + 1
            )

            if device.serial_number:

                serial_numbers.add(
                    device.serial_number
                )

        return {
            "is_running": self.is_running,

            "is_cancelled": self.is_cancelled,

            "duration_seconds": self.duration,

            "total_ports": self._total_ports,

            "skipped_ports": self._skipped_ports,

            "total_observations": len(results),

            "usb_devices": sum(
                device.is_usb_device
                for device in results
            ),

            "unique_serial_numbers": len(
                serial_numbers
            ),

            "manufacturers": manufacturers,

            "device_types": device_types,

            "usb_identifiers": usb_identifiers,

            "error_count": len(self.get_errors()),
        }

    def get_discovery_summary(self) -> dict:
        """Return serialized serial discovery information."""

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

    discovery = SerialDiscovery()

    print("\nCIRCUITVAULT SERIAL DISCOVERY")
    print("=" * 60)

    try:

        results = discovery.discover(

            progress_callback=lambda progress, message:
                print(f"[{progress:3d}%] {message}"),

            device_callback=lambda device:
                print(f"Found: {device.display_name}")
        )

        print("\nDISCOVERED USB SERIAL DEVICES")

        if not results:

            print("No USB serial devices detected.")

        for device in results:

            print(f"\n{device}")

            print(
                f"  Manufacturer: "
                f"{device.manufacturer or 'Unknown'}"
            )

            print(
                f"  Model: "
                f"{device.model or 'Unknown'}"
            )

            print(
                f"  Serial Port: {device.serial_port}"
            )

            print(
                f"  Serial Number: "
                f"{device.serial_number or 'Unknown'}"
            )

            print(
                f"  USB Identifier: "
                f"{device.usb_identifier or 'Unknown'}"
            )

        print("\nDISCOVERY STATISTICS")

        pprint(discovery.get_statistics())

    except KeyboardInterrupt:

        discovery.cancel()

        print("\nSerial discovery interrupted.")

    except SerialDiscoveryError as error:

        print(f"\nError: {error}")