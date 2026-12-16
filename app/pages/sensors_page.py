"""Live and historical sensor readings with background acquisition."""
from PySide6.QtCore import Qt,Signal,QTimer,Slot
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QComboBox,
    QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView,QSplitter,QTabWidget,QFileDialog,QMessageBox,QDialog)
from database.database import DatabaseManager
from services.sensor_service import SensorService
from services.sensor_export_service import SensorExportService
from sensors.acquisition_worker import AcquisitionController
from app.widgets.sensor_plot import SensorPlot
from app.dialogs.sensor_dialog import SensorDialog,ManualReadingDialog
from app.dialogs.acquisition_dialog import AcquisitionDialog


class SensorsPage(QWidget):
    sensor_readings_changed=Signal()

    def __init__(self,parent=None,*,database=None,sensor_service=None):
        super().__init__(parent)
        if sensor_service is None:
            database=database or DatabaseManager()
            database.initialize_database()
            sensor_service=SensorService(database)
        self.service=sensor_service; self.database=sensor_service.database
        self.export_service=SensorExportService(self.service)
        self.controller=AcquisitionController(self.service,self)
        self._dirty=False; self._devices=[]; self._sensors=[]; self._readings=[]
        self.setObjectName('SensorsPage')
        layout=QVBoxLayout(self)
        title=QLabel('Sensors'); title.setObjectName('PageTitle'); layout.addWidget(title)
        self.status_label=QLabel('Ready — configure a sensor or record a manual reading.'); self.status_label.setTextFormat(Qt.TextFormat.PlainText); self.status_label.setWordWrap(True); layout.addWidget(self.status_label)
        filters=QHBoxLayout(); filters.addWidget(QLabel('Device:'))
        self.device_filter=QComboBox(); filters.addWidget(self.device_filter,1); filters.addWidget(QLabel('Sensor:'))
        self.sensor_filter=QComboBox(); filters.addWidget(self.sensor_filter,1)
        refresh=QPushButton('Refresh'); refresh.clicked.connect(self.refresh_page); filters.addWidget(refresh); layout.addLayout(filters)
        controls=QGridLayout(); layout.addLayout(controls)
        self.add_button=self._button(controls,'Configure sensor',0,0,self.add_sensor)
        self.edit_button=self._button(controls,'Edit selected sensor',0,1,self.edit_sensor)
        self.delete_sensor_button=self._button(controls,'Remove sensor',0,2,self.remove_sensor)
        self.manual_button=self._button(controls,'Manual reading',0,3,self.add_manual_reading)
        self.start_button=self._button(controls,'Start acquisition',1,0,self.start_acquisition)
        self.stop_button=self._button(controls,'Stop acquisition',1,1,self.stop_acquisition)
        self.export_button=self._button(controls,'Export CSV',1,2,self.export_csv)
        self.delete_reading_button=self._button(controls,'Delete reading',1,3,self.remove_reading)
        self.summary_label=QLabel(); self.summary_label.setWordWrap(True); layout.addWidget(self.summary_label)
        splitter=QSplitter(Qt.Orientation.Vertical); layout.addWidget(splitter,1)
        tabs=QTabWidget(); splitter.addWidget(tabs)
        self.readings_table=self._table(['Timestamp','Device','Sensor','Metric','Value','Unit','Source'])
        self.sensor_table=self._table(['Device','Name','Metric','Unit','Minimum','Maximum','Enabled'])
        self.sessions_table=self._table(['ID','Device','Adapter','Endpoint','Status','Saved','Rejected','Started'])
        tabs.addTab(self.readings_table,'Readings'); tabs.addTab(self.sensor_table,'Configured sensors'); tabs.addTab(self.sessions_table,'Sessions')
        self.plot=SensorPlot(); splitter.addWidget(self.plot); splitter.setStretchFactor(0,3); splitter.setStretchFactor(1,2)
        self.device_filter.currentIndexChanged.connect(self.on_device_filter)
        self.sensor_filter.currentIndexChanged.connect(self.refresh_readings)
        self.controller.reading_received.connect(self.on_reading)
        self.controller.status_changed.connect(self._status)
        self.controller.result_ready.connect(self.on_result)
        self.controller.failed.connect(self.on_failure)
        self.controller.running_changed.connect(self.update_controls)
        self.controller.finished.connect(self.on_finished)
        self._timer=QTimer(self); self._timer.setInterval(1000); self._timer.timeout.connect(self.flush_updates); self._timer.start()
        self.refresh_page()

    def _button(self,layout,text,row,col,handler):
        button=QPushButton(text); button.clicked.connect(handler); layout.addWidget(button,row,col); return button

    @staticmethod
    def _table(headers):
        table=QTableWidget(0,len(headers)); table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setAlternatingRowColors(True); table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    @staticmethod
    def _fill(table,rows):
        selected=table.item(table.currentRow(),0); selected_id=selected.data(Qt.ItemDataRole.UserRole) if selected else None
        table.setRowCount(len(rows))
        for index,(key,values) in enumerate(rows):
            for col,value in enumerate(values):
                item=QTableWidgetItem('' if value is None else str(value)); item.setToolTip(item.text())
                if col==0: item.setData(Qt.ItemDataRole.UserRole,key)
                table.setItem(index,col,item)
            if key==selected_id: table.selectRow(index)

    @staticmethod
    def _selected(table):
        item=table.item(table.currentRow(),0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    @staticmethod
    def _reload_combo(combo,items,all_label):
        previous=combo.currentData(); combo.blockSignals(True)
        try:
            combo.clear(); combo.addItem(all_label,None)
            for label,key in items: combo.addItem(label,key)
            index=combo.findData(previous); combo.setCurrentIndex(max(index,0))
        finally: combo.blockSignals(False)

    def refresh_page(self,*_):
        self._devices=self.service.get_devices()
        self._reload_combo(self.device_filter,[(f"{d['name']} (#{d['id']})",d['id']) for d in self._devices],'All devices')
        self.on_device_filter(); self.refresh_sessions(); self.refresh_summary(); self.update_controls()

    refresh=refresh_sensors=refresh_page

    def on_device_filter(self,*_):
        self._sensors=self.service.get_sensors(self.device_filter.currentData())
        names={d['id']:d['name'] for d in self._devices}
        self._reload_combo(self.sensor_filter,[(f'{names.get(s.device_id,s.device_id)}: {s.name} — {s.metric}',s.id) for s in self._sensors],'All sensors')
        self._fill(self.sensor_table,[(s.id,[names.get(s.device_id,s.device_id),s.name,s.metric,s.unit,s.minimum_value,s.maximum_value,'Yes' if s.enabled else 'No']) for s in self._sensors])
        self.refresh_readings()

    def refresh_readings(self,*_):
        self._readings=self.service.get_readings(self.device_filter.currentData(),self.sensor_filter.currentData(),limit=500)
        names={d['id']:d['name'] for d in self._devices}
        self._fill(self.readings_table,[(r.id,[r.timestamp,names.get(r.device_id,r.device_id),r.sensor_name,r.metric,f'{r.value:.8g}',r.unit,r.source.value]) for r in self._readings])
        self.plot.set_readings(self._readings)

    def refresh_sessions(self):
        self._fill(self.sessions_table,[(s['id'],[s['id'],s['device_name'],s['adapter_type'],s['endpoint'],s['status'],s['readings_saved'],s['readings_rejected'],s['started_at']]) for s in self.database.get_recent_acquisition_sessions(100)])

    def refresh_summary(self):
        stats=self.database.get_sensor_statistics(); sessions=self.database.get_acquisition_statistics()
        self.summary_label.setText(f"Configured: {stats['total_sensors']}  |  Stored readings: {stats['total_readings']}  |  Acquisition saved: {sessions['total_readings_saved']}  |  Rejected: {sessions['total_readings_rejected']}")

    def update_controls(self,*_):
        running=self.controller.is_running
        for button in (self.add_button,self.edit_button,self.delete_sensor_button,self.manual_button,self.start_button,self.delete_reading_button):
            button.setEnabled(not running and bool(self._devices))
        self.stop_button.setEnabled(running)

    def _error(self,error): QMessageBox.warning(self,'Sensors',str(error))

    def _changed(self):
        self.refresh_page(); self.sensor_readings_changed.emit()

    def add_sensor(self):
        dialog=SensorDialog(self._devices,parent=self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try: self.service.add_sensor(dialog.get_sensor()); self._changed()
            except Exception as error: self._error(error)

    def edit_sensor(self):
        key=self._selected(self.sensor_table)
        sensor=next((s for s in self._sensors if s.id==key),None)
        if sensor is None: self._error('Select a configured sensor.'); return
        dialog=SensorDialog(self._devices,sensor,self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try: self.service.update_sensor(key,dialog.get_sensor()); self._changed()
            except Exception as error: self._error(error)

    def remove_sensor(self):
        key=self._selected(self.sensor_table)
        if key is None: self._error('Select a configured sensor.'); return
        if QMessageBox.question(self,'Remove sensor','Remove the sensor definition? Historical readings will remain.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            try: self.service.delete_sensor(key); self._changed()
            except Exception as error: self._error(error)

    def add_manual_reading(self):
        dialog=ManualReadingDialog(self._devices,self.service.get_sensors(),self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try: self.service.add_manual_reading(dialog.get_reading()); self._changed()
            except Exception as error: self._error(error)

    def remove_reading(self):
        key=self._selected(self.readings_table)
        if key is None: self._error('Select a reading.'); return
        if QMessageBox.question(self,'Delete reading','Permanently delete this stored reading?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            try: self.service.delete_reading(key); self._changed()
            except Exception as error: self._error(error)

    def start_acquisition(self):
        dialog=AcquisitionDialog(self._devices,self.device_filter.currentData(),self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            config=dialog.get_config()
            try:
                if not self.service.get_sensors(config.device_id,enabled_only=True):
                    raise ValueError('Configure at least one enabled sensor on this device first.')
                self.device_filter.setCurrentIndex(self.device_filter.findData(config.device_id)); self.sensor_filter.setCurrentIndex(0)
                self.controller.start(config)
            except Exception as error: self._error(error)

    def stop_acquisition(self):
        self.controller.cancel(); self.status_label.setText('Stopping acquisition...')

    @Slot(str)
    def _status(self,message): self.status_label.setText(message)

    @Slot(object)
    def on_reading(self,reading): self._dirty=True

    def flush_updates(self):
        if self._dirty or self.controller.is_running:
            changed=self._dirty; self._dirty=False
            try:
                self.refresh_readings(); self.refresh_sessions(); self.refresh_summary()
                if changed: self.sensor_readings_changed.emit()
            except Exception as error:
                self.status_label.setText(f'Refresh failed: {error}')

    @Slot(object)
    def on_result(self,result):
        self.status_label.setText(f'{result.status.value}: {result.readings_saved} saved, {result.readings_rejected} rejected. {result.error_message or ""}')
        self._dirty=True

    @Slot(str)
    def on_failure(self,message): self.status_label.setText(f'Acquisition error: {message}'); self._dirty=True

    @Slot()
    def on_finished(self): self._dirty=True; self.flush_updates(); self.update_controls()

    def export_csv(self):
        path,_=QFileDialog.getSaveFileName(self,'Export latest 10,000 filtered readings','sensor_readings.csv','CSV files (*.csv)')
        if not path: return
        try:
            count=self.export_service.export_readings(path,self.device_filter.currentData(),self.sensor_filter.currentData(),overwrite=True)
            QMessageBox.information(self,'Export',f'Exported {count} readings (up to 10,000).')
        except Exception as error: self._error(error)

    def shutdown(self):
        if not self.controller.shutdown():
            self.status_label.setText('Stopping acquisition; close CircuitVault again when finished.')
            return False
        self._timer.stop(); return True
