"""
CircuitVault - Device Dialog
Version: 0.3.0

Responsibilities:
    - Register and edit devices
    - Display hardware information
    - Configure network device information
    - Configure USB device information
    - Manage device status
    - Display discovery metadata
    - Validate device information
"""

from typing import Optional, Union, Mapping

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QLabel,
    QLineEdit,
    QComboBox,
    QPlainTextEdit,
    QSpinBox,
    QGroupBox,
    QFormLayout,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QDialogButtonBox,
    QMessageBox,
)

from models.device import (
    Device,
    DeviceType,
    DeviceStatus,
    ConnectionType,
    DiscoveryMethod,
)

from models.discovered_device import DiscoveredDevice


# ============================================================
# DEVICE DIALOG
# ============================================================

class DeviceDialog(QDialog):
    """Dialog for registering and editing devices."""

    def __init__(
        self,
        device: Optional[
            Union[Device, DiscoveredDevice, Mapping]
        ] = None,
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.original_device = self.normalize_device(device)

        self._result_device: Optional[Device] = None

        self.is_editing = (
            self.original_device is not None
            and self.original_device.id is not None
        )

        self.setObjectName("DeviceDialog")

        self.setWindowTitle(
            "Edit Device"
            if self.is_editing
            else "Register Device"
        )

        self.setMinimumSize(650, 580)
        self.resize(720, 640)

        self.setModal(True)

        self.setup_ui()
        self.connect_signals()
        self.populate_fields()
        self.update_connection_fields()
        self.update_preview()

    # ========================================================
    # MODEL NORMALIZATION
    # ========================================================

    @staticmethod
    def normalize_device(device) -> Optional[Device]:

        if device is None:
            return None

        if isinstance(device, DiscoveredDevice):

            return device.to_device()

        if isinstance(device, Device):

            return Device.from_dict(device.to_dict())

        if isinstance(device, Mapping):

            return Device.from_dict(device)

        raise TypeError(
            "Expected a Device, DiscoveredDevice, "
            "mapping or None."
        )

    # ========================================================
    # USER INTERFACE
    # ========================================================

    def setup_ui(self) -> None:

        layout = QVBoxLayout(self)

        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        self.create_header(layout)

        self.tabs = QTabWidget()

        self.tabs.setObjectName("DeviceTabs")

        self.tabs.addTab(
            self.create_general_tab(),
            "General",
        )

        self.tabs.addTab(
            self.create_network_tab(),
            "Network",
        )

        self.tabs.addTab(
            self.create_usb_tab(),
            "USB",
        )

        self.tabs.addTab(
            self.create_discovery_tab(),
            "Discovery",
        )

        self.tabs.addTab(
            self.create_notes_tab(),
            "Notes",
        )

        layout.addWidget(self.tabs, 1)

        layout.addWidget(
            self.create_preview_section()
        )

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        save_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Save
        )

        save_button.setObjectName("PrimaryButton")

        save_button.setText(
            "Save Changes"
            if self.is_editing
            else "Register Device"
        )

        cancel_button = self.button_box.button(
            QDialogButtonBox.StandardButton.Cancel
        )

        cancel_button.setObjectName("SecondaryButton")

        layout.addWidget(self.button_box)

    # ========================================================
    # HEADER
    # ========================================================

    def create_header(self, layout) -> None:

        title = QLabel(
            "Edit Device"
            if self.is_editing
            else "Register New Device"
        )

        title.setObjectName("PageTitle")

        description = QLabel(
            "Manage hardware information, connection "
            "settings and device discovery details."
        )

        description.setObjectName("PageDescription")
        description.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(description)

    # ========================================================
    # GENERAL TAB
    # ========================================================

    def create_general_tab(self) -> QWidget:

        tab = QWidget()
        layout = QVBoxLayout(tab)

        hardware_group = QGroupBox(
            "Hardware Information"
        )

        hardware_form = QFormLayout(hardware_group)

        self.name_input = QLineEdit()

        self.name_input.setPlaceholderText(
            "Enter device name"
        )

        self.name_input.setMaxLength(200)

        self.device_type_input = QComboBox()

        self.device_type_input.setEditable(True)

        self.device_type_input.addItems([
            device_type.value
            for device_type in DeviceType
        ])

        self.manufacturer_input = QLineEdit()

        self.manufacturer_input.setPlaceholderText(
            "e.g. Espressif Systems"
        )

        self.model_input = QLineEdit()

        self.model_input.setPlaceholderText(
            "e.g. ESP32-WROOM-32"
        )

        hardware_form.addRow(
            "Device name *",
            self.name_input,
        )

        hardware_form.addRow(
            "Device type",
            self.device_type_input,
        )

        hardware_form.addRow(
            "Manufacturer",
            self.manufacturer_input,
        )

        hardware_form.addRow(
            "Model",
            self.model_input,
        )

        layout.addWidget(hardware_group)

        connection_group = QGroupBox(
            "Connection Information"
        )

        connection_form = QFormLayout(
            connection_group
        )

        self.connection_type_input = QComboBox()

        self.connection_type_input.addItems([
            connection.value
            for connection in ConnectionType
        ])

        self.discovery_method_input = QComboBox()

        self.discovery_status_input = QComboBox()

        self.discovery_status_input.addItems([
            status.value
            for status in DeviceStatus
        ])

        connection_form.addRow(
            "Connection type",
            self.connection_type_input,
        )

        connection_form.addRow(
            "Discovery method",
            self.discovery_method_input,
        )

        connection_form.addRow(
            "Recorded status",
            self.discovery_status_input,
        )

        layout.addWidget(connection_group)

        information = QLabel(
            "Recorded status represents the last known "
            "device state, not continuous live monitoring."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        layout.addWidget(information)
        layout.addStretch()

        return tab

    # ========================================================
    # NETWORK TAB
    # ========================================================

    def create_network_tab(self) -> QWidget:

        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.network_group = QGroupBox(
            "Network Configuration"
        )

        form = QFormLayout(self.network_group)

        self.hostname_input = QLineEdit()

        self.hostname_input.setPlaceholderText(
            "e.g. raspberrypi.local"
        )

        self.ip_address_input = QLineEdit()

        self.ip_address_input.setPlaceholderText(
            "e.g. 192.168.1.100"
        )

        self.mac_address_input = QLineEdit()

        self.mac_address_input.setPlaceholderText(
            "e.g. 02:00:00:00:00:01"
        )

        self.port_input = QSpinBox()

        self.port_input.setRange(0, 65535)

        self.port_input.setSpecialValueText(
            "Not specified"
        )

        form.addRow(
            "Hostname",
            self.hostname_input,
        )

        form.addRow(
            "IP address",
            self.ip_address_input,
        )

        form.addRow(
            "MAC address",
            self.mac_address_input,
        )

        form.addRow(
            "Service port",
            self.port_input,
        )

        layout.addWidget(self.network_group)

        self.service_group = QGroupBox(
            "mDNS Service Information"
        )

        service_form = QFormLayout(
            self.service_group
        )

        self.service_name_input = QLineEdit()

        self.service_name_input.setPlaceholderText(
            "Advertised service name"
        )

        self.service_type_input = QLineEdit()

        self.service_type_input.setPlaceholderText(
            "e.g. _http._tcp.local."
        )

        service_form.addRow(
            "Service name",
            self.service_name_input,
        )

        service_form.addRow(
            "Service type",
            self.service_type_input,
        )

        layout.addWidget(self.service_group)

        information = QLabel(
            "Network information is stored for device "
            "identification. Saving this dialog does not "
            "change the device's network configuration."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        layout.addWidget(information)
        layout.addStretch()

        return tab

    # ========================================================
    # USB TAB
    # ========================================================

    def create_usb_tab(self) -> QWidget:

        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.usb_group = QGroupBox(
            "USB Hardware Information"
        )

        form = QFormLayout(self.usb_group)

        self.serial_port_input = QLineEdit()

        self.serial_port_input.setPlaceholderText(
            "e.g. COM3 or /dev/ttyUSB0"
        )

        self.serial_number_input = QLineEdit()

        self.serial_number_input.setPlaceholderText(
            "Hardware serial number"
        )

        self.vendor_id_input = QLineEdit()

        self.vendor_id_input.setPlaceholderText(
            "e.g. 0x303A"
        )

        self.vendor_id_input.setMaxLength(10)

        self.product_id_input = QLineEdit()

        self.product_id_input.setPlaceholderText(
            "e.g. 0x1001"
        )

        self.product_id_input.setMaxLength(10)

        form.addRow(
            "Serial port",
            self.serial_port_input,
        )

        form.addRow(
            "Serial number",
            self.serial_number_input,
        )

        form.addRow(
            "Vendor ID (VID)",
            self.vendor_id_input,
        )

        form.addRow(
            "Product ID (PID)",
            self.product_id_input,
        )

        layout.addWidget(self.usb_group)

        information = QLabel(
            "USB identifiers accept hexadecimal values "
            "such as 0x303A or decimal integers. "
            "Leave unknown identifiers empty."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        layout.addWidget(information)
        layout.addStretch()

        return tab

    # ========================================================
    # DISCOVERY TAB
    # ========================================================

    def create_discovery_tab(self) -> QWidget:

        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Discovery History")

        form = QFormLayout(group)

        self.device_id_label = QLabel("Not registered")

        self.first_discovered_label = QLabel(
            "Not discovered"
        )

        self.last_discovered_label = QLabel(
            "Not discovered"
        )

        self.last_seen_label = QLabel(
            "Not recorded"
        )

        self.created_at_label = QLabel(
            "Not created"
        )

        self.updated_at_label = QLabel(
            "Not updated"
        )

        labels = (
            self.device_id_label,
            self.first_discovered_label,
            self.last_discovered_label,
            self.last_seen_label,
            self.created_at_label,
            self.updated_at_label,
        )

        for label in labels:

            label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

        form.addRow(
            "Device ID",
            self.device_id_label,
        )

        form.addRow(
            "First discovered (UTC)",
            self.first_discovered_label,
        )

        form.addRow(
            "Last discovered (UTC)",
            self.last_discovered_label,
        )

        form.addRow(
            "Last seen (UTC)",
            self.last_seen_label,
        )

        form.addRow(
            "Created at (UTC)",
            self.created_at_label,
        )

        form.addRow(
            "Updated at (UTC)",
            self.updated_at_label,
        )

        layout.addWidget(group)

        information = QLabel(
            "Discovery timestamps are maintained by "
            "CircuitVault and cannot be edited directly."
        )

        information.setObjectName("InformationLabel")
        information.setWordWrap(True)

        layout.addWidget(information)
        layout.addStretch()

        return tab

    # ========================================================
    # NOTES TAB
    # ========================================================

    def create_notes_tab(self) -> QWidget:

        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Device Notes")

        group_layout = QVBoxLayout(group)

        self.notes_input = QPlainTextEdit()

        self.notes_input.setPlaceholderText(
            "Enter hardware specifications, project usage, "
            "firmware information or maintenance notes..."
        )

        group_layout.addWidget(self.notes_input)

        layout.addWidget(group)

        return tab

    # ========================================================
    # PREVIEW SECTION
    # ========================================================

    def create_preview_section(self) -> QGroupBox:

        group = QGroupBox("Device Preview")

        group.setObjectName("DevicePreview")

        layout = QHBoxLayout(group)

        information_layout = QVBoxLayout()

        self.preview_name_label = QLabel(
            "Unnamed Device"
        )

        self.preview_name_label.setObjectName(
            "SectionTitle"
        )

        self.preview_name_label.setWordWrap(True)

        self.preview_type_label = QLabel("Unknown")

        self.preview_address_label = QLabel(
            "Not available"
        )

        self.preview_address_label.setWordWrap(True)

        information_layout.addWidget(
            self.preview_name_label
        )

        information_layout.addWidget(
            self.preview_type_label
        )

        information_layout.addWidget(
            self.preview_address_label
        )

        layout.addLayout(information_layout, 1)

        self.preview_status_label = QLabel("Unknown")

        self.preview_status_label.setObjectName(
            "DeviceStatus"
        )

        self.preview_status_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.preview_status_label.setMinimumWidth(100)

        layout.addWidget(self.preview_status_label)

        return group

    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================

    def connect_signals(self) -> None:

        self.button_box.accepted.connect(
            self.accept
        )

        self.button_box.rejected.connect(
            self.reject
        )

        self.connection_type_input.currentTextChanged.connect(
            self.update_connection_fields
        )

        self.discovery_method_input.currentTextChanged.connect(
            self.update_preview
        )

        self.discovery_status_input.currentTextChanged.connect(
            self.update_preview
        )

        self.device_type_input.currentTextChanged.connect(
            self.update_preview
        )

        preview_inputs = (
            self.name_input,
            self.manufacturer_input,
            self.model_input,
            self.hostname_input,
            self.ip_address_input,
            self.serial_port_input,
        )

        for widget in preview_inputs:

            widget.textChanged.connect(
                self.update_preview
            )

        self.port_input.valueChanged.connect(
            self.update_preview
        )

    # ========================================================
    # POPULATE EXISTING DEVICE
    # ========================================================

    def populate_fields(self) -> None:

        device = self.original_device

        if device is None:

            self.device_type_input.setCurrentText(
                DeviceType.UNKNOWN.value
            )

            self.connection_type_input.setCurrentText(
                ConnectionType.MANUAL.value
            )

            self.discovery_status_input.setCurrentText(
                DeviceStatus.UNKNOWN.value
            )

            return

        self.name_input.setText(device.name)

        self.device_type_input.setCurrentText(
            device.device_type
        )

        self.manufacturer_input.setText(
            device.manufacturer
        )

        self.model_input.setText(device.model)

        self.connection_type_input.setCurrentText(
            device.connection_type.value
        )

        self.update_connection_fields()

        self.discovery_method_input.setCurrentText(
            device.discovery_method.value
        )

        self.discovery_status_input.setCurrentText(
            device.discovery_status.value
        )

        self.hostname_input.setText(
            device.hostname
        )

        self.ip_address_input.setText(
            device.ip_address
        )

        self.mac_address_input.setText(
            device.mac_address
        )

        self.port_input.setValue(
            device.port or 0
        )

        self.service_name_input.setText(
            device.service_name
        )

        self.service_type_input.setText(
            device.service_type
        )

        self.serial_port_input.setText(
            device.serial_port
        )

        self.serial_number_input.setText(
            device.serial_number
        )

        self.vendor_id_input.setText(
            self.format_usb_identifier(
                device.vendor_id
            )
        )

        self.product_id_input.setText(
            self.format_usb_identifier(
                device.product_id
            )
        )

        self.notes_input.setPlainText(
            device.notes
        )

        self.device_id_label.setText(
            str(device.id)
            if device.id is not None
            else "Not registered"
        )

        self.first_discovered_label.setText(
            device.first_discovered
            or "Not discovered"
        )

        self.last_discovered_label.setText(
            device.last_discovered
            or "Not discovered"
        )

        self.last_seen_label.setText(
            device.last_seen
            or "Not recorded"
        )

        self.created_at_label.setText(
            device.created_at
            or "Not created"
        )

        self.updated_at_label.setText(
            device.updated_at
            or "Not updated"
        )

    # ========================================================
    # CONNECTION TYPE MANAGEMENT
    # ========================================================

    def update_connection_fields(self, *_args) -> None:

        connection_type = (
            self.connection_type_input.currentText()
        )

        is_network = (
            connection_type
            == ConnectionType.NETWORK.value
        )

        is_usb = (
            connection_type
            == ConnectionType.USB.value
        )

        is_manual = (
            connection_type
            == ConnectionType.MANUAL.value
        )

        previous_method = (
            self.discovery_method_input.currentText()
        )

        methods = [
            DiscoveryMethod.MANUAL.value
        ]

        if is_network:

            methods.append(
                DiscoveryMethod.MDNS.value
            )

        elif is_usb:

            methods.append(
                DiscoveryMethod.SERIAL.value
            )

        self.discovery_method_input.blockSignals(True)

        try:

            self.discovery_method_input.clear()

            self.discovery_method_input.addItems(
                methods
            )

            if previous_method in methods:

                self.discovery_method_input.setCurrentText(
                    previous_method
                )

            else:

                self.discovery_method_input.setCurrentIndex(
                    0
                )

        finally:

            self.discovery_method_input.blockSignals(
                False
            )

        self.network_group.setEnabled(
            is_network or is_manual
        )

        self.service_group.setEnabled(
            is_network
        )

        self.usb_group.setEnabled(
            is_usb or is_manual
        )

        self.tabs.setTabEnabled(
            1,
            is_network or is_manual,
        )

        self.tabs.setTabEnabled(
            2,
            is_usb or is_manual,
        )

        self.update_preview()

    # ========================================================
    # USB IDENTIFIER UTILITIES
    # ========================================================

    @staticmethod
    def parse_usb_identifier(
        value: str,
        field_name: str,
    ) -> Optional[int]:

        value = value.strip()

        if not value:
            return None

        try:

            if value.lower().startswith("0x"):

                identifier = int(value, 16)

            else:

                identifier = int(value, 10)

        except ValueError as error:

            raise ValueError(
                f"{field_name} must be a decimal "
                "or hexadecimal integer."
            ) from error

        if not 0 <= identifier <= 65535:

            raise ValueError(
                f"{field_name} must be between "
                "0x0000 and 0xFFFF."
            )

        return identifier

    @staticmethod
    def format_usb_identifier(
        value: Optional[int],
    ) -> str:

        if value is None:
            return ""

        return f"0x{value:04X}"

    # ========================================================
    # DEVICE PREVIEW
    # ========================================================

    def update_preview(self, *_args) -> None:

        name = (
            self.name_input.text().strip()
            or "Unnamed Device"
        )

        device_type = (
            self.device_type_input.currentText().strip()
            or DeviceType.UNKNOWN.value
        )

        manufacturer = (
            self.manufacturer_input.text().strip()
        )

        model = self.model_input.text().strip()

        connection_type = (
            self.connection_type_input.currentText()
        )

        status = (
            self.discovery_status_input.currentText()
        )

        self.preview_name_label.setText(name)

        hardware_description = " | ".join(
            value
            for value in (
                device_type,
                manufacturer,
                model,
            )
            if value
        )

        self.preview_type_label.setText(
            hardware_description
        )

        if connection_type == ConnectionType.USB.value:

            address = (
                self.serial_port_input.text().strip()
                or "USB device"
            )

        else:

            address = (
                self.ip_address_input.text().strip()
                or self.hostname_input.text().strip()
                or "Not available"
            )

            port = self.port_input.value()

            if port and address != "Not available":

                if ":" in address:

                    address = f"[{address}]:{port}"

                else:

                    address = f"{address}:{port}"

        self.preview_address_label.setText(
            f"{connection_type} | {address}"
        )

        self.preview_status_label.setText(
            status or DeviceStatus.UNKNOWN.value
        )

        self.preview_status_label.setProperty(
            "deviceStatus",
            status.lower(),
        )

        style = self.preview_status_label.style()

        style.unpolish(
            self.preview_status_label
        )

        style.polish(
            self.preview_status_label
        )

        self.preview_status_label.update()

    # ========================================================
    # BUILD DEVICE MODEL
    # ========================================================

    def build_device(self) -> Device:

        original = self.original_device

        connection_type = ConnectionType(
            self.connection_type_input.currentText()
        )

        discovery_method = DiscoveryMethod(
            self.discovery_method_input.currentText()
        )

        discovery_status = DeviceStatus(
            self.discovery_status_input.currentText()
        )

        include_network = connection_type in (
            ConnectionType.NETWORK,
            ConnectionType.MANUAL,
        )

        include_usb = connection_type in (
            ConnectionType.USB,
            ConnectionType.MANUAL,
        )

        include_service = (
            connection_type == ConnectionType.NETWORK
        )

        # Preserve legacy status when the new status
        # is Unknown.

        if discovery_status == DeviceStatus.ONLINE:

            legacy_status = "Online"

        elif discovery_status == DeviceStatus.OFFLINE:

            legacy_status = "Offline"

        else:

            legacy_status = (
                original.status
                if original is not None
                else "Offline"
            )

        device = Device(

            id=(
                original.id
                if original is not None
                else None
            ),

            name=self.name_input.text().strip(),

            device_type=(
                self.device_type_input
                .currentText().strip()
            ),

            manufacturer=(
                self.manufacturer_input.text().strip()
            ),

            model=self.model_input.text().strip(),

            hostname=(
                self.hostname_input.text().strip()
                if include_network
                else ""
            ),

            ip_address=(
                self.ip_address_input.text().strip()
                if include_network
                else ""
            ),

            mac_address=(
                self.mac_address_input.text().strip()
                if include_network
                else ""
            ),

            port=(
                self.port_input.value() or None
                if include_network
                else None
            ),

            service_name=(
                self.service_name_input.text().strip()
                if include_service
                else ""
            ),

            service_type=(
                self.service_type_input.text().strip()
                if include_service
                else ""
            ),

            serial_port=(
                self.serial_port_input.text().strip()
                if include_usb
                else ""
            ),

            serial_number=(
                self.serial_number_input.text().strip()
                if include_usb
                else ""
            ),

            vendor_id=(
                self.parse_usb_identifier(
                    self.vendor_id_input.text(),
                    "Vendor ID",
                )
                if include_usb
                else None
            ),

            product_id=(
                self.parse_usb_identifier(
                    self.product_id_input.text(),
                    "Product ID",
                )
                if include_usb
                else None
            ),

            connection_type=connection_type,

            discovery_method=discovery_method,

            discovery_status=discovery_status,

            status=legacy_status,

            notes=self.notes_input.toPlainText().strip(),

            created_at=(
                original.created_at
                if original is not None
                else None
            ),

            updated_at=(
                original.updated_at
                if original is not None
                else None
            ),

            first_discovered=(
                original.first_discovered
                if original is not None
                else None
            ),

            last_discovered=(
                original.last_discovered
                if original is not None
                else None
            ),

            last_seen=(
                original.last_seen
                if original is not None
                else None
            ),
        )

        return device

    # ========================================================
    # VALIDATION
    # ========================================================

    def validate_device(
        self,
        device: Device,
    ) -> None:

        device.validate()

        if not device.name:

            raise ValueError(
                "Device name is required."
            )

        if (
            device.discovery_method
            == DiscoveryMethod.MDNS
        ):

            if not (
                device.hostname
                or device.ip_address
                or device.service_name
            ):

                raise ValueError(
                    "An mDNS device requires a hostname, "
                    "IP address or service name."
                )

        if (
            device.discovery_method
            == DiscoveryMethod.SERIAL
            and not device.serial_port
        ):

            raise ValueError(
                "A serial-discovered device requires "
                "a serial port."
            )

    # ========================================================
    # ACCEPT DIALOG
    # ========================================================

    def accept(self) -> None:

        try:

            device = self.build_device()

            self.validate_device(device)

        except (ValueError, TypeError) as error:

            QMessageBox.warning(
                self,
                "Invalid Device Information",
                str(error),
            )

            return

        # Changing connection type can remove information
        # belonging to the previous connection type.

        original = self.original_device

        if (
            original is not None
            and original.connection_type
            != device.connection_type
        ):

            removed_fields = []

            for field_name in (
                "hostname",
                "ip_address",
                "mac_address",
                "port",
                "service_name",
                "service_type",
                "serial_port",
                "serial_number",
                "vendor_id",
                "product_id",
            ):

                old_value = getattr(
                    original,
                    field_name,
                )

                new_value = getattr(
                    device,
                    field_name,
                )

                if (
                    old_value not in (None, "")
                    and new_value in (None, "")
                ):

                    removed_fields.append(
                        field_name.replace("_", " ")
                    )

            if removed_fields:

                answer = QMessageBox.question(
                    self,
                    "Change Connection Type",
                    "Changing the connection type will "
                    "remove the following information:\n\n"
                    + "\n".join(removed_fields)
                    + "\n\nContinue?",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )

                if answer != QMessageBox.StandardButton.Yes:

                    return

        self._result_device = device

        super().accept()

    # ========================================================
    # REJECT DIALOG
    # ========================================================

    def reject(self) -> None:

        self._result_device = None

        super().reject()

    # ========================================================
    # RESULT RETRIEVAL
    # ========================================================

    def get_device(self) -> Device:

        if self._result_device is None:

            raise RuntimeError(
                "The device dialog has not been accepted."
            )

        return Device.from_dict(
            self._result_device.to_dict()
        )

    def get_data(self) -> dict:

        return self.get_device().to_dict()

    def get_database_data(self) -> dict:

        return self.get_device().to_database_dict()