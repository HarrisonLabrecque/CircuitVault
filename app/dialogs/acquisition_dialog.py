"""Choose an explicit registered endpoint and telemetry protocol."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QComboBox,QLineEdit,QSpinBox,
    QDoubleSpinBox,QCheckBox,QLabel,QDialogButtonBox,QMessageBox)
from models.acquisition_session import AcquisitionConfig,AdapterType


class AcquisitionDialog(QDialog):
    def __init__(self,devices,device_id=None,parent=None):
        super().__init__(parent)
        self.devices={d['id']:d for d in devices}; self._config=None
        self.setWindowTitle('Live sensor acquisition'); self.resize(560,400)
        layout=QVBoxLayout(self)
        note=QLabel('Use hardware you are authorized to monitor. The device must publish newline-delimited JSON or CSV telemetry. TCP requires a telemetry server, not an SSH connection.')
        note.setWordWrap(True); layout.addWidget(note)
        form=QFormLayout(); layout.addLayout(form)
        self.device_input=QComboBox()
        for d in devices:
            self.device_input.addItem(f"{d['name']} (#{d['id']})",d['id'])
        if device_id is not None:
            index=self.device_input.findData(device_id)
            if index>=0: self.device_input.setCurrentIndex(index)
        self.adapter_input=QComboBox(); self.adapter_input.addItems(['Serial','TCP'])
        self.endpoint_input=QLineEdit(); self.port_input=QSpinBox(); self.port_input.setRange(1,65535); self.port_input.setValue(8765)
        self.baud_input=QComboBox(); self.baud_input.addItems(['9600','19200','38400','57600','115200','230400']); self.baud_input.setCurrentText('115200')
        self.format_input=QComboBox(); self.format_input.addItems(['JSON','CSV'])
        self.interval_input=QDoubleSpinBox(); self.interval_input.setRange(.05,3600); self.interval_input.setDecimals(2); self.interval_input.setValue(1); self.interval_input.setSuffix(' s')
        self.authorization_checkbox=QCheckBox('I am authorized to read telemetry from this device.')
        for label,widget in [('Device',self.device_input),('Adapter',self.adapter_input),('Host / serial port',self.endpoint_input),
                             ('TCP telemetry port',self.port_input),('Serial baud rate',self.baud_input),('Data format',self.format_input),
                             ('Minimum interval between frames',self.interval_input)]: form.addRow(label,widget)
        layout.addWidget(self.authorization_checkbox)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Start acquisition')
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.buttons.accepted.connect(self.validate_and_accept); self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.authorization_checkbox.toggled.connect(self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled)
        self.device_input.currentIndexChanged.connect(self.update_endpoint)
        self.adapter_input.currentIndexChanged.connect(self.update_endpoint)
        self.endpoint_input.textChanged.connect(lambda _: self.authorization_checkbox.setChecked(False))
        self.port_input.valueChanged.connect(lambda _: self.authorization_checkbox.setChecked(False))
        self.update_endpoint()

    def update_endpoint(self,*_):
        device=self.devices.get(self.device_input.currentData(),{})
        tcp=self.adapter_input.currentText()=='TCP'
        self.port_input.setEnabled(tcp); self.baud_input.setEnabled(not tcp)
        self.endpoint_input.setText((device.get('ip_address') or device.get('hostname') or '') if tcp else (device.get('serial_port') or ''))
        self.authorization_checkbox.setChecked(False)

    def validate_and_accept(self):
        if not self.authorization_checkbox.isChecked(): return
        try:
            self._config=AcquisitionConfig(device_id=self.device_input.currentData(),adapter_type=AdapterType(self.adapter_input.currentText()),
                endpoint=self.endpoint_input.text(),port=self.port_input.value(),baudrate=int(self.baud_input.currentText()),
                data_format=self.format_input.currentText(),sampling_interval=self.interval_input.value())
        except ValueError as error:
            QMessageBox.warning(self,'Invalid configuration',str(error)); return
        self.accept()

    def get_config(self):
        return self._config
