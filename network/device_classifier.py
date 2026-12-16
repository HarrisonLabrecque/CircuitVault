"""
CircuitVault - Device Classifier
Version: 0.3.1

Revision: Improve Raspberry Pi model recognition from advertised names.
Classification remains heuristic; hardware discovery has not been tested.

Responsibilities:
    - Classify discovered electronic devices
    - Identify Raspberry Pi boards
    - Identify Raspberry Pi Pico boards
    - Identify Arduino boards
    - Identify ESP32 and ESP8266 boards
    - Recognize USB-to-serial adapters
    - Analyze mDNS service metadata
    - Calculate heuristic classification confidence
    - Record classification evidence
    - Support batch device classification
    - Provide classification statistics
"""

import logging
import re

from collections import Counter
from dataclasses import dataclass, field, asdict
from typing import Optional, Iterable

from models.device import DeviceType
from models.discovered_device import DiscoveredDevice


LOGGER = logging.getLogger(__name__)


# ============================================================
# USB VENDOR IDENTIFIERS
# ============================================================

USB_VENDOR_IDS = {
    0x2341: "Arduino",
    0x2A03: "Arduino",
    0x2E8A: "Raspberry Pi",
    0x303A: "Espressif",
    0x10C4: "Silicon Labs",
    0x1A86: "QinHeng Electronics",
    0x0403: "FTDI",
    0x067B: "Prolific Technology",
    0x0483: "STMicroelectronics",
    0x239A: "Adafruit",
    0x16C0: "Van Ooijen Technische Informatica",
}


# ============================================================
# KNOWN USB DEVICE IDENTIFIERS
# ============================================================

USB_DEVICE_IDENTIFIERS = {
    (0x2341, 0x0043): (
        "Arduino",
        "Arduino",
        "Uno",
    ),

    (0x2341, 0x0001): (
        "Arduino",
        "Arduino",
        "Uno",
    ),

    (0x2341, 0x0042): (
        "Arduino",
        "Arduino",
        "Mega 2560",
    ),

    (0x2341, 0x0010): (
        "Arduino",
        "Arduino",
        "Mega 2560",
    ),

    (0x2341, 0x8036): (
        "Arduino",
        "Arduino",
        "Leonardo",
    ),

    (0x2A03, 0x0043): (
        "Arduino",
        "Arduino",
        "Uno",
    ),

    (0x2E8A, 0x0005): (
        "Microcontroller",
        "Raspberry Pi",
        "RP2040 USB Serial",
    ),
}


# ============================================================
# USB SERIAL ADAPTER IDENTIFIERS
# ============================================================

USB_SERIAL_ADAPTERS = {
    (0x10C4, 0xEA60): (
        "Silicon Labs",
        "CP210x",
    ),

    (0x1A86, 0x7523): (
        "QinHeng Electronics",
        "CH340",
    ),

    (0x1A86, 0x5523): (
        "QinHeng Electronics",
        "CH341",
    ),

    (0x0403, 0x6001): (
        "FTDI",
        "FT232",
    ),

    (0x0403, 0x6010): (
        "FTDI",
        "FT2232",
    ),

    (0x0403, 0x6015): (
        "FTDI",
        "FT-X Series",
    ),

    (0x067B, 0x2303): (
        "Prolific Technology",
        "PL2303",
    ),
}


# ============================================================
# CLASSIFICATION RESULT
# ============================================================

@dataclass
class ClassificationResult:
    """Represent the result of device classification."""

    device_type: str = DeviceType.UNKNOWN.value

    manufacturer: str = ""

    model: str = ""

    confidence: float = 0.0

    method: str = "Unknown"

    evidence: list[str] = field(
        default_factory=list
    )

    is_serial_adapter: bool = False

    # --------------------------------------------------------
    # Properties
    # --------------------------------------------------------

    @property
    def confidence_percentage(self) -> float:

        return round(
            self.confidence * 100,
            2
        )

    @property
    def confidence_label(self) -> str:

        if self.confidence >= 0.90:
            return "Very High"

        if self.confidence >= 0.75:
            return "High"

        if self.confidence >= 0.50:
            return "Medium"

        if self.confidence > 0.0:
            return "Low"

        return "Unknown"

    @property
    def is_classified(self) -> bool:

        return (
            self.device_type
            != DeviceType.UNKNOWN.value
        )

    # --------------------------------------------------------
    # Serialization
    # --------------------------------------------------------

    def to_dict(self) -> dict:

        data = asdict(self)

        data["confidence_percentage"] = (
            self.confidence_percentage
        )

        data["confidence_label"] = (
            self.confidence_label
        )

        data["is_classified"] = (
            self.is_classified
        )

        return data

    def __str__(self) -> str:

        return (
            f"{self.device_type} | "
            f"{self.manufacturer or 'Unknown'} | "
            f"{self.model or 'Unknown'} | "
            f"{self.confidence_percentage:.1f}%"
        )


# ============================================================
# DEVICE CLASSIFIER
# ============================================================

class DeviceClassifier:
    """Classify discovered network and USB devices."""

    def __init__(self):

        self._classification_count = 0

        self._classified_count = 0

        self._unknown_count = 0

        self._device_types = Counter()

        self._manufacturers = Counter()

        self._methods = Counter()

        self._confidence_scores: list[float] = []

    # ========================================================
    # TEXT UTILITIES
    # ========================================================

    @staticmethod
    def normalize_text(value) -> str:

        if value is None:
            return ""

        return str(value).strip().casefold()

    @staticmethod
    def contains_keyword(
        text: str,
        keyword: str
    ) -> bool:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(keyword.casefold())
            + r"(?![a-z0-9])"
        )

        return bool(
            re.search(pattern, text.casefold())
        )

    def contains_any(
        self,
        text: str,
        keywords: Iterable[str]
    ) -> bool:

        return any(
            self.contains_keyword(text, keyword)
            for keyword in keywords
        )

    # ========================================================
    # METADATA EXTRACTION
    # ========================================================

    def get_metadata_text(
        self,
        device: DiscoveredDevice
    ) -> str:
        """Collect relevant advertised identification fields."""

        metadata = device.metadata or {}

        values = []

        metadata_fields = (
            "manufacturer",
            "product",
            "description",
            "model",
            "hostname",
            "service_name",
            "interface",
        )

        for key in metadata_fields:

            value = metadata.get(key)

            if isinstance(value, str):

                values.append(value)

        properties = metadata.get(
            "properties",
            {}
        )

        if isinstance(properties, dict):

            allowed_keys = {
                "manufacturer",
                "vendor",
                "model",
                "product",
                "board",
                "platform",
                "hardware",
                "device",
                "device_type",
                "architecture",
            }

            for key, value in properties.items():

                if (
                    str(key).casefold() in allowed_keys
                    and isinstance(value, str)
                ):

                    values.append(value)

        return self.normalize_text(
            " ".join(values)
        )

    def get_device_text(
        self,
        device: DiscoveredDevice
    ) -> str:
        """Combine available device identification information."""

        values = (
            device.name,
            device.manufacturer,
            device.model,
            device.hostname,
            device.service_name,
            device.service_type,
            self.get_metadata_text(device),
        )

        return " ".join(
            self.normalize_text(value)
            for value in values
            if value
        )

    # ========================================================
    # USB CLASSIFICATION
    # ========================================================

    def classify_usb_identifier(
        self,
        device: DiscoveredDevice
    ) -> Optional[ClassificationResult]:
        """Classify a known USB VID/PID combination."""

        if not device.is_usb_device:
            return None

        if (
            device.vendor_id is None
            or device.product_id is None
        ):
            return None

        identifier = (
            device.vendor_id,
            device.product_id,
        )

        if identifier not in USB_DEVICE_IDENTIFIERS:

            return None

        device_type, manufacturer, model = (
            USB_DEVICE_IDENTIFIERS[identifier]
        )

        return ClassificationResult(
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            confidence=0.95,
            method="USB VID/PID",
            evidence=[
                (
                    "Known USB identifier: "
                    f"{device.vendor_id:04X}:"
                    f"{device.product_id:04X}"
                )
            ],
        )

    def classify_serial_adapter(
        self,
        device: DiscoveredDevice
    ) -> Optional[ClassificationResult]:
        """Identify a USB-to-serial adapter."""

        if not device.is_usb_device:
            return None

        identifier = (
            device.vendor_id,
            device.product_id,
        )

        adapter = USB_SERIAL_ADAPTERS.get(
            identifier
        )

        if adapter is None:
            return None

        manufacturer, model = adapter

        return ClassificationResult(
            device_type=DeviceType.OTHER.value,
            manufacturer=manufacturer,
            model=model,
            confidence=0.95,
            method="USB Serial Adapter",
            evidence=[
                (
                    "Known serial adapter identifier: "
                    f"{device.vendor_id:04X}:"
                    f"{device.product_id:04X}"
                ),
                (
                    "Adapter identity does not establish "
                    "the connected microcontroller type."
                ),
            ],
            is_serial_adapter=True,
        )

    def classify_usb_vendor(
        self,
        device: DiscoveredDevice
    ) -> Optional[ClassificationResult]:
        """Classify using USB vendor information."""

        if not device.is_usb_device:
            return None

        vendor_id = device.vendor_id

        if vendor_id not in USB_VENDOR_IDS:
            return None

        manufacturer = USB_VENDOR_IDS[vendor_id]

        device_type = DeviceType.UNKNOWN.value

        confidence = 0.0

        if vendor_id in (0x2341, 0x2A03):

            device_type = DeviceType.ARDUINO.value

            confidence = 0.80

        elif vendor_id == 0x303A:

            device_type = (
                DeviceType.MICROCONTROLLER.value
            )

            confidence = 0.75

        elif vendor_id == 0x2E8A:

            device_type = (
                DeviceType.MICROCONTROLLER.value
            )

            confidence = 0.60

        return ClassificationResult(
            device_type=device_type,
            manufacturer=manufacturer,
            model=device.model,
            confidence=confidence,
            method="USB Vendor",
            evidence=[
                f"Known USB vendor: {vendor_id:04X}",
                f"Vendor name: {manufacturer}",
            ],
        )

    # ========================================================
    # RASPBERRY PI PICO CLASSIFICATION
    # ========================================================

    def classify_pico(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        if not self.contains_any(
            text,
            (
                "raspberry pi pico",
                "raspberrypi pico",
                "pico w",
                "pico 2",
                "pico 2 w",
                "pico-w",
            )
        ):
            return None

        model = "Pico"

        if self.contains_keyword(text, "pico 2 w"):

            model = "Pico 2 W"

        elif self.contains_keyword(text, "pico 2"):

            model = "Pico 2"

        elif self.contains_any(
            text,
            ("pico w", "pico-w")
        ):

            model = "Pico W"

        confidence = (
            0.90
            if device.vendor_id == 0x2E8A
            else 0.80
        )

        return ClassificationResult(
            device_type=(
                DeviceType.RASPBERRY_PI_PICO.value
            ),
            manufacturer="Raspberry Pi",
            model=model,
            confidence=confidence,
            method="Product Identification",
            evidence=[
                "Raspberry Pi Pico product name detected."
            ],
        )

    # ========================================================
    # RASPBERRY PI CLASSIFICATION
    # ========================================================

    def classify_raspberry_pi(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        if not device.is_network_device:
            return None

        if self.contains_any(
            text,
            ("rp2040", "rp2350", "pico")
        ):
            return None

        if not self.contains_any(
            text,
            (
                "raspberry pi",
                "raspberrypi",
                "raspberry-pi",
                "raspberrypi.local",
                "raspberrypi4b",
                "raspberry pi zero",
            )
        ):
            return None

        model = device.model

        known_models = (
            ("raspberry pi zero 2 w", "Zero 2 W"),
            ("raspberry pi zero w", "Zero W"),
            ("raspberry pi zero", "Zero"),
            ("raspberry pi 5", "5"),
            ("raspberry pi 4 model b", "4B"),
            ("raspberry pi 4b", "4B"),
            ("raspberry pi 4 b", "4B"),
            ("raspberrypi 4b", "4B"),
            ("raspberry-pi-4b", "4B"),
            ("raspberrypi4b", "4B"),
            ("raspberry pi 4", "4"),
            ("raspberry pi 3", "3"),
            ("raspberry pi 2", "2"),
            ("raspberry pi 400", "400"),
            ("raspberry pi 500", "500"),
            ("compute module 5", "Compute Module 5"),
            ("compute module 4", "Compute Module 4"),
        )

        for keyword, model_name in known_models:

            if self.contains_keyword(text, keyword):

                model = model_name

                break

        return ClassificationResult(
            device_type=DeviceType.RASPBERRY_PI.value,
            manufacturer="Raspberry Pi",
            model=model,
            confidence=0.80,
            method="Network Identification",
            evidence=[
                (
                    "Raspberry Pi identification found "
                    "in advertised network information."
                )
            ],
        )

    # ========================================================
    # ESP32 CLASSIFICATION
    # ========================================================

    def classify_esp32(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        if not self.contains_keyword(text, "esp32"):

            return None

        model = "ESP32"

        variants = (
            "ESP32-S3",
            "ESP32-S2",
            "ESP32-C2",
            "ESP32-C3",
            "ESP32-C5",
            "ESP32-C6",
            "ESP32-H2",
            "ESP32-P4",
            "ESP32-WROOM",
            "ESP32-WROVER",
        )

        for variant in variants:

            if self.contains_keyword(
                text,
                variant
            ):

                model = variant

                break

        confidence = (
            0.90
            if device.vendor_id == 0x303A
            else 0.80
        )

        return ClassificationResult(
            device_type=DeviceType.ESP32.value,
            manufacturer="Espressif",
            model=model,
            confidence=confidence,
            method="Product Identification",
            evidence=[
                "ESP32 identification detected.",
                f"Detected model: {model}",
            ],
        )

    # ========================================================
    # ESP8266 CLASSIFICATION
    # ========================================================

    def classify_esp8266(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        if not self.contains_any(
            text,
            (
                "esp8266",
                "esp-01",
                "esp-12",
                "esp-12e",
                "esp-12f",
            )
        ):
            return None

        return ClassificationResult(
            device_type=DeviceType.ESP8266.value,
            manufacturer="Espressif",
            model="ESP8266",
            confidence=0.80,
            method="Product Identification",
            evidence=[
                "ESP8266 identification detected."
            ],
        )

    # ========================================================
    # ARDUINO CLASSIFICATION
    # ========================================================

    def classify_arduino(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        if not self.contains_keyword(
            text,
            "arduino"
        ):
            return None

        model = device.model

        known_models = (
            ("uno r4 wifi", "Uno R4 WiFi"),
            ("uno r4 minima", "Uno R4 Minima"),
            ("uno r3", "Uno R3"),
            ("uno", "Uno"),
            ("mega 2560", "Mega 2560"),
            ("mega", "Mega"),
            ("nano esp32", "Nano ESP32"),
            ("nano every", "Nano Every"),
            ("nano", "Nano"),
            ("leonardo", "Leonardo"),
            ("micro", "Micro"),
            ("due", "Due"),
            ("mkr", "MKR"),
            ("portenta", "Portenta"),
            ("giga r1", "Giga R1"),
        )

        for keyword, model_name in known_models:

            if self.contains_keyword(text, keyword):

                model = model_name

                break

        confidence = (
            0.90
            if device.vendor_id in (0x2341, 0x2A03)
            else 0.80
        )

        return ClassificationResult(
            device_type=DeviceType.ARDUINO.value,
            manufacturer="Arduino",
            model=model,
            confidence=confidence,
            method="Product Identification",
            evidence=[
                "Arduino identification detected."
            ],
        )

    # ========================================================
    # GENERIC MICROCONTROLLER CLASSIFICATION
    # ========================================================

    def classify_microcontroller(
        self,
        device: DiscoveredDevice,
        text: str
    ) -> Optional[ClassificationResult]:

        known_platforms = (
            ("rp2040", "Raspberry Pi", "RP2040"),
            ("rp2350", "Raspberry Pi", "RP2350"),
            ("stm32", "STMicroelectronics", "STM32"),
            ("atmega328p", "Microchip", "ATmega328P"),
            ("atmega2560", "Microchip", "ATmega2560"),
            ("nrf52840", "Nordic Semiconductor", "nRF52840"),
            ("nrf52832", "Nordic Semiconductor", "nRF52832"),
        )

        for keyword, manufacturer, model in known_platforms:

            if self.contains_keyword(text, keyword):

                return ClassificationResult(
                    device_type=(
                        DeviceType.MICROCONTROLLER.value
                    ),
                    manufacturer=manufacturer,
                    model=model,
                    confidence=0.75,
                    method="Microcontroller Identification",
                    evidence=[
                        f"Detected platform: {model}"
                    ],
                )

        return None

    # ========================================================
    # GENERIC NETWORK CLASSIFICATION
    # ========================================================

    def classify_network_service(
        self,
        device: DiscoveredDevice
    ) -> Optional[ClassificationResult]:

        if not device.is_network_device:
            return None

        service_type = self.normalize_text(
            device.service_type
        )

        service_rules = {
            "_esp32._tcp.local.": (
                DeviceType.ESP32.value,
                "Espressif",
                "ESP32",
                0.65,
            ),

            "_esp8266._tcp.local.": (
                DeviceType.ESP8266.value,
                "Espressif",
                "ESP8266",
                0.65,
            ),

            "_arduino._tcp.local.": (
                DeviceType.ARDUINO.value,
                "Arduino",
                "",
                0.65,
            ),

            "_raspberrypi._tcp.local.": (
                DeviceType.RASPBERRY_PI.value,
                "Raspberry Pi",
                "",
                0.65,
            ),

            "_workstation._tcp.local.": (
                DeviceType.COMPUTER.value,
                "",
                "",
                0.50,
            ),

            "_mqtt._tcp.local.": (
                DeviceType.NETWORK_DEVICE.value,
                "",
                "",
                0.40,
            ),

            "_ssh._tcp.local.": (
                DeviceType.NETWORK_DEVICE.value,
                "",
                "",
                0.35,
            ),

            "_http._tcp.local.": (
                DeviceType.NETWORK_DEVICE.value,
                "",
                "",
                0.30,
            ),

            "_https._tcp.local.": (
                DeviceType.NETWORK_DEVICE.value,
                "",
                "",
                0.30,
            ),
        }

        rule = service_rules.get(
            service_type
        )

        if rule is None:
            return None

        device_type, manufacturer, model, confidence = rule

        return ClassificationResult(
            device_type=device_type,
            manufacturer=manufacturer,
            model=model,
            confidence=confidence,
            method="mDNS Service",
            evidence=[
                f"Advertised service: {service_type}"
            ],
        )

    # ========================================================
    # UNKNOWN CLASSIFICATION
    # ========================================================

    @staticmethod
    def create_unknown_result(
        device: DiscoveredDevice
    ) -> ClassificationResult:

        return ClassificationResult(
            device_type=DeviceType.UNKNOWN.value,
            manufacturer=device.manufacturer,
            model=device.model,
            confidence=0.0,
            method="Unknown",
            evidence=[
                "Insufficient hardware identification."
            ],
        )

    # ========================================================
    # MAIN CLASSIFICATION OPERATION
    # ========================================================

    def classify(
        self,
        device: DiscoveredDevice,
        apply_result: bool = True
    ) -> ClassificationResult:
        """Classify an individual discovered device."""

        if not isinstance(
            device,
            DiscoveredDevice
        ):

            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        device.validate()

        text = self.get_device_text(device)

        candidates = []

        classifiers = (
            self.classify_pico,
            self.classify_arduino,
            self.classify_esp32,
            self.classify_esp8266,
            self.classify_raspberry_pi,
            self.classify_microcontroller,
        )

        # Collect classifications from advertised text.

        for classifier in classifiers:

            result = classifier(device, text)

            if result is not None:

                candidates.append(result)

        # Collect classifications from USB identifiers.

        usb_result = self.classify_usb_identifier(
            device
        )

        if usb_result is not None:

            candidates.append(usb_result)

        adapter_result = self.classify_serial_adapter(
            device
        )

        vendor_result = self.classify_usb_vendor(
            device
        )

        if vendor_result is not None:

            candidates.append(vendor_result)

        # Collect classifications from mDNS services.

        network_result = self.classify_network_service(
            device
        )

        if network_result is not None:

            candidates.append(network_result)

        # Preserve the distinction between a USB adapter
        # and the microcontroller connected to it.

        if adapter_result is not None:

            result = adapter_result

        elif candidates:

            result = max(
                candidates,
                key=lambda candidate: (
                    candidate.confidence,
                    candidate.device_type not in (
                        DeviceType.UNKNOWN.value,
                        DeviceType.MICROCONTROLLER.value,
                        DeviceType.NETWORK_DEVICE.value,
                    ),
                )
            )

            # Prefer explicit Pico product information over
            # a generic RP2040 USB serial identifier.

            pico_results = [
                candidate
                for candidate in candidates
                if candidate.device_type
                == DeviceType.RASPBERRY_PI_PICO.value
            ]

            if (
                pico_results
                and device.vendor_id == 0x2E8A
                and result.device_type
                == DeviceType.MICROCONTROLLER.value
            ):

                result = max(
                    pico_results,
                    key=lambda candidate:
                        candidate.confidence
                )

            # Prefer explicit ESP32 identification over
            # generic Espressif vendor classification.

            esp32_results = [
                candidate
                for candidate in candidates
                if candidate.device_type
                == DeviceType.ESP32.value
            ]

            if (
                esp32_results
                and result.device_type
                == DeviceType.MICROCONTROLLER.value
                and device.vendor_id == 0x303A
            ):

                result = max(
                    esp32_results,
                    key=lambda candidate:
                        candidate.confidence
                )

        else:

            result = self.create_unknown_result(
                device
            )

        if apply_result:

            self.apply_classification(
                device,
                result
            )

        self.record_statistics(result)

        LOGGER.debug(
            "Classified %s as %s with confidence %.2f",
            device.name,
            result.device_type,
            result.confidence
        )

        return result

    # ========================================================
    # APPLY CLASSIFICATION
    # ========================================================

    def apply_classification(
        self,
        device: DiscoveredDevice,
        result: ClassificationResult
    ) -> None:
        """Apply classification information to an observation."""

        device.set_classification(
            device_type=result.device_type,
            confidence=result.confidence,
            manufacturer=(
                result.manufacturer
                or device.manufacturer
            ),
            model=(
                result.model
                or device.model
            ),
        )

        device.add_metadata(
            "classification",
            result.to_dict()
        )

        device.add_metadata(
            "classification_method",
            result.method
        )

        device.add_metadata(
            "is_serial_adapter",
            result.is_serial_adapter
        )

    # ========================================================
    # BATCH CLASSIFICATION
    # ========================================================

    def classify_devices(
        self,
        devices: Iterable[DiscoveredDevice]
    ) -> list[DiscoveredDevice]:
        """Classify multiple discovered devices."""

        classified_devices = []

        for device in devices:

            self.classify(
                device,
                apply_result=True
            )

            classified_devices.append(device)

        return classified_devices

    def get_classification_results(
        self,
        devices: Iterable[DiscoveredDevice]
    ) -> list[ClassificationResult]:
        """Return classifications without modifying devices."""

        return [
            self.classify(
                device,
                apply_result=False
            )
            for device in devices
        ]

    # ========================================================
    # STATISTICS
    # ========================================================

    def record_statistics(
        self,
        result: ClassificationResult
    ) -> None:

        self._classification_count += 1

        if result.is_classified:

            self._classified_count += 1

        else:

            self._unknown_count += 1

        self._device_types[
            result.device_type
        ] += 1

        self._manufacturers[
            result.manufacturer or "Unknown"
        ] += 1

        self._methods[
            result.method
        ] += 1

        self._confidence_scores.append(
            result.confidence
        )

    def get_statistics(self) -> dict:

        average_confidence = (
            sum(self._confidence_scores)
            / len(self._confidence_scores)
            if self._confidence_scores
            else 0.0
        )

        classification_rate = (
            self._classified_count
            / self._classification_count
            * 100
            if self._classification_count
            else 0.0
        )

        return {
            "total_classifications":
                self._classification_count,

            "classified_devices":
                self._classified_count,

            "unknown_devices":
                self._unknown_count,

            "classification_rate":
                round(classification_rate, 2),

            "average_confidence":
                round(average_confidence, 4),

            "average_confidence_percentage":
                round(average_confidence * 100, 2),

            "device_types":
                dict(self._device_types),

            "manufacturers":
                dict(self._manufacturers),

            "classification_methods":
                dict(self._methods),
        }

    def reset_statistics(self) -> None:

        self._classification_count = 0

        self._classified_count = 0

        self._unknown_count = 0

        self._device_types.clear()

        self._manufacturers.clear()

        self._methods.clear()

        self._confidence_scores.clear()

    # ========================================================
    # SUPPORTED IDENTIFIERS
    # ========================================================

    @staticmethod
    def get_supported_device_types() -> list[str]:

        return [
            device_type.value
            for device_type in DeviceType
        ]

    @staticmethod
    def get_known_usb_vendors() -> dict:

        return dict(USB_VENDOR_IDS)

    @staticmethod
    def get_known_usb_devices() -> dict:

        return dict(USB_DEVICE_IDENTIFIERS)

    @staticmethod
    def get_known_serial_adapters() -> dict:

        return dict(USB_SERIAL_ADAPTERS)


# ============================================================
# DEVELOPMENT ENTRY POINT
# ============================================================

if __name__ == "__main__":

    from pprint import pprint

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s"
    )

    classifier = DeviceClassifier()

    devices = [
        DiscoveredDevice.from_mdns(
            name="Raspberry Pi 4B",
            hostname="raspberrypi.local",
            ip_address="192.168.1.100",
            service_type="_ssh._tcp.local.",
            port=22,
        ),

        DiscoveredDevice.from_mdns(
            name="ESP32-S3",
            hostname="esp32-s3.local",
            ip_address="192.168.1.101",
            service_type="_http._tcp.local.",
            port=80,
        ),

        DiscoveredDevice.from_serial(
            name="Arduino Uno",
            serial_port="COM3",
            vendor_id=0x2341,
            product_id=0x0043,
        ),

        DiscoveredDevice.from_serial(
            name="Raspberry Pi Pico",
            serial_port="COM4",
            vendor_id=0x2E8A,
            product_id=0x0005,
        ),

        DiscoveredDevice.from_serial(
            name="USB Serial Adapter",
            serial_port="COM5",
            vendor_id=0x10C4,
            product_id=0xEA60,
        ),
    ]

    print("\nCIRCUITVAULT DEVICE CLASSIFIER")
    print("=" * 60)

    for device in devices:

        result = classifier.classify(device)

        print(f"\nDevice: {device.name}")

        print(f"  Type: {result.device_type}")

        print(
            f"  Manufacturer: "
            f"{result.manufacturer or 'Unknown'}"
        )

        print(
            f"  Model: "
            f"{result.model or 'Unknown'}"
        )

        print(
            f"  Confidence: "
            f"{result.confidence_percentage:.1f}%"
        )

        print(
            f"  Method: {result.method}"
        )

        print("  Evidence:")

        for evidence in result.evidence:

            print(f"    - {evidence}")

    print("\nCLASSIFICATION STATISTICS")

    pprint(
        classifier.get_statistics()
    )