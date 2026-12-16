"""Qt background thread controller with cooperative cancellation."""
from threading import Event
from PySide6.QtCore import QObject,QThread,Signal,Slot


class AcquisitionWorker(QObject):
    reading_received = Signal(object)
    status_changed = Signal(str)
    result_ready = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self,service,config,stop_event):
        super().__init__()
        self.service,self.config,self.stop_event = service,config,stop_event

    @Slot()
    def run(self):
        try:
            result = self.service.acquire(self.config,stop_event=self.stop_event,
                reading_callback=self.reading_received.emit,status_callback=self.status_changed.emit)
            self.result_ready.emit(result)
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            self.finished.emit()


class AcquisitionController(QObject):
    reading_received = Signal(object)
    status_changed = Signal(str)
    result_ready = Signal(object)
    failed = Signal(str)
    running_changed = Signal(bool)
    finished = Signal()

    def __init__(self,service,parent=None):
        super().__init__(parent)
        self.service = service
        self._thread = self._worker = self._stop = None

    @property
    def is_running(self):
        return self._thread is not None

    def start(self,config):
        if self.is_running:
            raise RuntimeError('Acquisition already running.')
        self._stop = Event()
        self._thread = QThread(self)
        self._worker = AcquisitionWorker(self.service,config,self._stop)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.reading_received.connect(self._relay_reading)
        self._worker.status_changed.connect(self._relay_status)
        self._worker.result_ready.connect(self._relay_result)
        self._worker.failed.connect(self._relay_failure)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._cleanup)
        self.running_changed.emit(True)
        self._thread.start()

    @Slot(object)
    def _relay_reading(self, reading):
        self.reading_received.emit(reading)

    @Slot(str)
    def _relay_status(self, message):
        self.status_changed.emit(message)

    @Slot(object)
    def _relay_result(self, result):
        self.result_ready.emit(result)

    @Slot(str)
    def _relay_failure(self, message):
        self.failed.emit(message)

    def cancel(self):
        if self._stop is not None:
            self._stop.set()

    def shutdown(self):
        if self.is_running:
            self.cancel()
            return False
        return True

    @Slot()
    def _cleanup(self):
        thread = self._thread
        self._worker = self._thread = self._stop = None
        if thread is not None:
            thread.deleteLater()
        self.running_changed.emit(False)
        self.finished.emit()
