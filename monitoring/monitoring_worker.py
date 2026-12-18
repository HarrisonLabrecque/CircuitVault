from threading import Event
from PySide6.QtCore import QThread, Signal


class MonitoringWorker(QThread):
    saved = Signal(int, object, object)
    failed = Signal(str)

    def __init__(self, manager, config, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.config = config
        self.stop_event = Event()

    def cancel(self):
        self.stop_event.set()

    def run(self):
        try:
            self.manager.run(self.config, self.stop_event, self.saved.emit)
        except Exception as exc:
            self.failed.emit(str(exc) or type(exc).__name__)
