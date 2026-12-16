"""Nonblocking manual connectivity check; requires PySide6."""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QCheckBox
from network.connectivity_checker import check_connectivity

class ConnectivityWorker(QThread):
    result_ready = Signal(object)

    def __init__(self, host, port, parent=None):
        super().__init__(parent)
        self.host, self.port = host, port

    def run(self):
        self.result_ready.emit(check_connectivity(self.host, self.port))

class ConnectivityDialog(QDialog):
    def __init__(self, device, parent=None):
        super().__init__(parent)
        self.device = device
        self.result = None
        self.worker = None
        self.setWindowTitle('Verify device connectivity')
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f'{device.name}: {device.ip_address}:{device.port}'))
        self.permission = QCheckBox('I am authorized to check this endpoint.')
        layout.addWidget(self.permission)
        self.output = QLabel('Ready')
        self.output.setWordWrap(True)
        layout.addWidget(self.output)
        self.start_button = QPushButton('Check connectivity')
        self.start_button.setEnabled(False)
        self.permission.toggled.connect(self.start_button.setEnabled)
        self.start_button.clicked.connect(self.start)
        layout.addWidget(self.start_button)
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button)

    def start(self):
        if not self.permission.isChecked() or self.worker is not None:
            return
        self.start_button.setEnabled(False)
        self.permission.setEnabled(False)
        self.close_button.setEnabled(False)
        self.output.setText('Checking…')
        self.worker = ConnectivityWorker(self.device.ip_address, self.device.port, self)
        self.worker.result_ready.connect(self.show_result)
        self.worker.finished.connect(self.finished_check)
        self.worker.start()

    def show_result(self, result):
        self.result = result
        latency = '' if result.latency_ms is None else f' ({result.latency_ms} ms)'
        self.output.setText(f'{result.status}{latency}: {result.detail}')

    def finished_check(self):
        self.worker.deleteLater()
        self.worker = None
        self.permission.setEnabled(True)
        self.start_button.setEnabled(self.permission.isChecked())
        self.close_button.setEnabled(True)

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
