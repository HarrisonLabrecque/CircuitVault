"""Sensor configuration and legacy-compatible manual reading dialogs."""
from PySide6.QtWidgets import (QDialog,QFormLayout,QVBoxLayout,QComboBox,QLineEdit,
    QCheckBox,QDialogButtonBox,QMessageBox,QLabel)
from models.sensor import Sensor
from models.sensor_reading import SensorReading


class SensorDialog(QDialog):
    def __init__(self,devices,sensor=None,parent=None):
        super().__init__(parent)
        self.original = sensor
        self._sensor = None
        self.setWindowTitle('Edit sensor' if sensor else 'Configure sensor')
        self.resize(480,340)
        layout=QVBoxLayout(self); form=QFormLayout(); layout.addLayout(form)
        self.device_input=QComboBox()
        for device in devices:
            self.device_input.addItem(f"{device['name']} (#{device['id']})",device['id'])
        self.name_input=QLineEdit(sensor.name if sensor else '')
        self.metric_input=QLineEdit(sensor.metric if sensor else '')
        self.unit_input=QLineEdit(sensor.unit if sensor else '')
        self.description_input=QLineEdit(sensor.description if sensor else '')
        self.minimum_input=QLineEdit(str(sensor.minimum_value) if sensor and sensor.minimum_value is not None else '')
        self.maximum_input=QLineEdit(str(sensor.maximum_value) if sensor and sensor.maximum_value is not None else '')
        self.enabled_input=QCheckBox('Enabled'); self.enabled_input.setChecked(sensor.enabled if sensor else True)
        if sensor:
            self.device_input.setCurrentIndex(self.device_input.findData(sensor.device_id))
        for label,widget in [('Device',self.device_input),('Sensor name',self.name_input),('Metric',self.metric_input),
                             ('Unit',self.unit_input),('Description',self.description_input),('Minimum (optional)',self.minimum_input),
                             ('Maximum (optional)',self.maximum_input),('',self.enabled_input)]:
            form.addRow(label,widget)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate_and_accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def validate_and_accept(self):
        try:
            self._sensor=Sensor(device_id=self.device_input.currentData(),name=self.name_input.text(),metric=self.metric_input.text(),
                unit=self.unit_input.text(),description=self.description_input.text(),minimum_value=self.minimum_input.text().strip() or None,
                maximum_value=self.maximum_input.text().strip() or None,enabled=self.enabled_input.isChecked(),
                id=self.original.id if self.original else None)
        except ValueError as error:
            QMessageBox.warning(self,'Invalid sensor',str(error)); return
        self.accept()

    def get_sensor(self):
        return self._sensor

    def get_data(self):
        return self._sensor.to_dict() if self._sensor else None


class ManualReadingDialog(QDialog):
    def __init__(self,devices,sensors,parent=None):
        super().__init__(parent)
        self._reading=None; self.sensors=sensors
        self.setWindowTitle('Record manual reading'); self.resize(460,280)
        layout=QVBoxLayout(self); form=QFormLayout(); layout.addLayout(form)
        self.device_input=QComboBox()
        for device in devices:
            self.device_input.addItem(f"{device['name']} (#{device['id']})",device['id'])
        self.sensor_input=QComboBox(); self.name_input=QLineEdit(); self.metric_input=QLineEdit()
        self.value_input=QLineEdit(); self.unit_input=QLineEdit()
        for label,widget in [('Device',self.device_input),('Configured sensor',self.sensor_input),('Sensor name',self.name_input),
                             ('Metric',self.metric_input),('Value',self.value_input),('Unit',self.unit_input)]:
            form.addRow(label,widget)
        self.device_input.currentIndexChanged.connect(self.reload_sensors)
        self.sensor_input.currentIndexChanged.connect(self.select_sensor)
        self.reload_sensors()
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate_and_accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def reload_sensors(self,*_):
        self.sensor_input.clear(); self.sensor_input.addItem('Unconfigured / manual',None)
        for sensor in self.sensors:
            if sensor.device_id==self.device_input.currentData() and sensor.enabled:
                self.sensor_input.addItem(f'{sensor.name} — {sensor.metric}',sensor)
        self.select_sensor()

    def select_sensor(self,*_):
        sensor=self.sensor_input.currentData()
        for widget,value in [(self.name_input,sensor.name if sensor else ''),(self.metric_input,sensor.metric if sensor else ''),
                             (self.unit_input,sensor.unit if sensor else '')]:
            widget.setText(value); widget.setReadOnly(sensor is not None)

    def validate_and_accept(self):
        try:
            sensor=self.sensor_input.currentData()
            self._reading=SensorReading(device_id=self.device_input.currentData(),sensor_name=self.name_input.text(),
                metric=self.metric_input.text(),value=self.value_input.text(),unit=self.unit_input.text(),sensor_id=sensor.id if sensor else None)
        except ValueError as error:
            QMessageBox.warning(self,'Invalid reading',str(error)); return
        self.accept()

    def get_reading(self):
        return self._reading

    def get_data(self):
        return self._reading.to_dict() if self._reading else None
