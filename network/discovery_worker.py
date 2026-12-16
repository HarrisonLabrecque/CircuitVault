"""
CircuitVault - Discovery Worker
Version: 0.3.0

Responsibilities:
    - Execute discovery in a background thread
    - Prevent GUI blocking
    - Report discovery progress
    - Emit discovered device observations
    - Support cooperative cancellation
    - Propagate errors
    - Return discovery results
    - Manage worker lifecycle
"""

import logging

from threading import Event, Lock
from typing import Optional, Union

from PySide6.QtCore import (
    QObject,
    QThread,
    Signal,
    Slot,
)

from models.device import normalize_enum
from models.discovered_device import DiscoveredDevice
from models.discovery_record import DiscoveryType

from services.discovery_service import (
    DiscoveryService,
    DiscoveryResult,
)


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class DiscoveryWorkerError(RuntimeError):
    """Base discovery worker exception."""


class DiscoveryWorkerBusyError(DiscoveryWorkerError):
    """Raised when a discovery worker is already running."""


# ============================================================
# DISCOVERY WORKER
# ============================================================

class DiscoveryWorker(QObject):
    """Execute a single discovery operation."""

    # Lifecycle signals
    started = Signal()
    finished = Signal()

    # Progress signals
    progress_changed = Signal(int)
    status_changed = Signal(str)
    progress_updated = Signal(int, str)

    # Discovery signals
    device_discovered = Signal(object)
    device_count_changed = Signal(int)

    # Result signals
    result_ready = Signal(object)
    completed = Signal(object)
    cancelled = Signal(object)
    failed = Signal(str)

    # Cancellation signals
    cancellation_requested = Signal()

    def __init__(
        self,
        discovery_service: DiscoveryService,
        discovery_type: Union[
            DiscoveryType, str
        ] = DiscoveryType.COMBINED,
        interface_name: str = "",
        parent: Optional[QObject] = None,
    ):

        super().__init__(parent)

        self.discovery_service = discovery_service

        self.discovery_type = normalize_enum(
            discovery_type,
            DiscoveryType,
        )

        self.interface_name = str(
            interface_name or ""
        ).strip()

        if self.discovery_type == DiscoveryType.USB:

            self.interface_name = ""

        self._state_lock = Lock()

        self._cancel_event = Event()

        self._running = False
        self._executed = False

        self._progress = 0
        self._device_count = 0

        self._status_message = "Ready"

        self._result: Optional[
            DiscoveryResult
        ] = None

        self._error_message = ""

    # ========================================================
    # WORKER STATE
    # ========================================================

    @property
    def is_running(self) -> bool:

        with self._state_lock:

            return self._running

    @property
    def is_cancelled(self) -> bool:

        return self._cancel_event.is_set()

    @property
    def progress(self) -> int:

        with self._state_lock:

            return self._progress

    @property
    def device_count(self) -> int:

        with self._state_lock:

            return self._device_count

    @property
    def status_message(self) -> str:

        with self._state_lock:

            return self._status_message

    @property
    def error_message(self) -> str:

        with self._state_lock:

            return self._error_message

    def get_result(
        self,
    ) -> Optional[DiscoveryResult]:

        with self._state_lock:

            return self._result

    # ========================================================
    # VALIDATION
    # ========================================================

    def validate_configuration(self) -> None:

        if self.discovery_type in (
            DiscoveryType.NETWORK,
            DiscoveryType.COMBINED,
        ):

            if not self.interface_name:

                raise DiscoveryWorkerError(
                    "Select an authorized local network "
                    "interface before starting discovery."
                )

            self.discovery_service.validate_interface(
                self.interface_name
            )

    # ========================================================
    # PROGRESS MANAGEMENT
    # ========================================================

    def _update_progress(
        self,
        progress: int,
        message: str,
    ) -> None:

        progress = max(
            0,
            min(100, int(progress)),
        )

        message = str(message)

        with self._state_lock:

            self._progress = progress

            self._status_message = message

        self.progress_changed.emit(progress)

        self.status_changed.emit(message)

        self.progress_updated.emit(
            progress,
            message,
        )

    def _update_status(
        self,
        message: str,
    ) -> None:

        with self._state_lock:

            self._status_message = str(message)

        self.status_changed.emit(
            str(message)
        )

    # ========================================================
    # DISCOVERY CALLBACKS
    # ========================================================

    def _on_progress(
        self,
        progress: int,
        message: str,
    ) -> None:

        if self.is_cancelled:

            self.discovery_service.cancel_discovery()

            return

        self._update_progress(
            progress,
            message,
        )

    def _on_device_discovered(
        self,
        device: DiscoveredDevice,
    ) -> None:

        if self.is_cancelled:
            return

        if not isinstance(
            device,
            DiscoveredDevice,
        ):

            LOGGER.warning(
                "Worker received an invalid observation."
            )

            return

        with self._state_lock:

            self._device_count += 1

            count = self._device_count

        self.device_discovered.emit(device)

        self.device_count_changed.emit(count)

    # ========================================================
    # CANCELLATION
    # ========================================================

    def cancel(self) -> None:
        """
        Request cooperative cancellation.

        This method may be called directly from the GUI
        thread. It does not access GUI widgets.
        """

        if self._cancel_event.is_set():
            return

        self._cancel_event.set()

        self.cancellation_requested.emit()

        self._update_status(
            "Cancelling discovery..."
        )

        try:

            self.discovery_service.cancel_discovery()

        except Exception:

            LOGGER.exception(
                "Unable to request discovery cancellation."
            )

    def request_cancellation(self) -> None:

        self.cancel()

    # ========================================================
    # RESULT MANAGEMENT
    # ========================================================

    def _store_result(
        self,
        result: DiscoveryResult,
    ) -> None:

        with self._state_lock:

            self._result = result

            self._device_count = result.total_devices

        self.device_count_changed.emit(
            result.total_devices
        )

    def _handle_result(
        self,
        result: DiscoveryResult,
    ) -> None:

        self._store_result(result)

        self.result_ready.emit(result)

        if result.is_cancelled:

            self._update_status(
                "Discovery cancelled."
            )

            self.cancelled.emit(result)

        elif result.is_failed:

            message = (
                result.session.error_message
                or "; ".join(result.errors)
                or "Discovery failed."
            )

            with self._state_lock:

                self._error_message = message

            self._update_status(message)

            self.failed.emit(message)

        elif result.success:

            self._update_progress(
                100,
                f"Discovery completed. "
                f"{result.total_devices} observations found.",
            )

            self.completed.emit(result)

        else:

            message = (
                "Discovery finished, but the results "
                "could not be saved."
            )

            with self._state_lock:

                self._error_message = message

            self._update_status(message)

            self.failed.emit(message)

    # ========================================================
    # WORKER EXECUTION
    # ========================================================

    @Slot()
    def run(self) -> None:
        """Execute discovery in the worker thread."""

        with self._state_lock:

            already_executed = (
                self._running or self._executed
            )

            if not already_executed:

                self._running = True

                self._executed = True

        if already_executed:

            self.failed.emit(
                "DiscoveryWorker instances are single-use."
            )

            return

        self.started.emit()

        try:

            if self.is_cancelled:

                self._update_status(
                    "Discovery cancelled before execution."
                )

                self.cancelled.emit(None)

                return

            self.validate_configuration()

            self._update_progress(
                0,
                "Initializing discovery...",
            )

            LOGGER.info(
                "Starting %s discovery worker.",
                self.discovery_type.value,
            )

            if self.is_cancelled:

                self._update_status(
                    "Discovery cancelled before execution."
                )

                self.cancelled.emit(None)

                return

            result = self.discovery_service.discover(
                discovery_type=self.discovery_type,
                interface_name=self.interface_name,
                progress_callback=self._on_progress,
                device_callback=self._on_device_discovered,
            )

            self._handle_result(result)

        except Exception as error:

            message = (
                str(error)
                or type(error).__name__
            )

            with self._state_lock:

                self._error_message = message

            LOGGER.exception(
                "Discovery worker execution failed."
            )

            self._update_status(message)

            self.failed.emit(message)

        finally:

            with self._state_lock:

                self._running = False

            LOGGER.info(
                "Discovery worker finished."
            )

            self.finished.emit()


# ============================================================
# DISCOVERY CONTROLLER
# ============================================================

class DiscoveryController(QObject):
    """
    Manage DiscoveryWorker and QThread lifecycle.

    This controller should be created and used from
    the GUI thread.
    """

    started = Signal()
    finished = Signal()

    progress_changed = Signal(int)
    status_changed = Signal(str)
    progress_updated = Signal(int, str)

    device_discovered = Signal(object)
    device_count_changed = Signal(int)

    result_ready = Signal(object)
    completed = Signal(object)
    cancelled = Signal(object)
    failed = Signal(str)

    cancellation_requested = Signal()

    running_changed = Signal(bool)

    def __init__(
        self,
        discovery_service: DiscoveryService,
        parent: Optional[QObject] = None,
    ):

        super().__init__(parent)

        self.discovery_service = discovery_service

        self._thread: Optional[QThread] = None

        self._worker: Optional[
            DiscoveryWorker
        ] = None

        self._last_result: Optional[
            DiscoveryResult
        ] = None

        self._progress = 0
        self._device_count = 0

        self._status_message = "Ready"

    # ========================================================
    # CONTROLLER STATE
    # ========================================================

    @property
    def is_running(self) -> bool:

        return self._thread is not None

    @property
    def progress(self) -> int:

        return self._progress

    @property
    def device_count(self) -> int:

        return self._device_count

    @property
    def status_message(self) -> str:

        return self._status_message

    def get_last_result(
        self,
    ) -> Optional[DiscoveryResult]:

        return self._last_result

    # ========================================================
    # THREAD CREATION
    # ========================================================

    def _create_thread(self) -> QThread:

        thread = QThread(self)

        thread.setObjectName(
            "CircuitVaultDiscoveryThread"
        )

        return thread

    def _create_worker(
        self,
        discovery_type: DiscoveryType,
        interface_name: str,
    ) -> DiscoveryWorker:

        return DiscoveryWorker(
            discovery_service=self.discovery_service,
            discovery_type=discovery_type,
            interface_name=interface_name,
        )

    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================

    def _connect_signals(self) -> None:

        if self._thread is None or self._worker is None:

            raise DiscoveryWorkerError(
                "Discovery thread has not been initialized."
            )

        thread = self._thread

        worker = self._worker

        # Thread execution
        thread.started.connect(worker.run)

        # Worker lifecycle
        worker.started.connect(self._on_started)

        worker.finished.connect(thread.quit)

        # Progress reporting
        worker.progress_changed.connect(
            self._on_progress_changed
        )

        worker.status_changed.connect(
            self._on_status_changed
        )

        worker.progress_updated.connect(
            self.progress_updated
        )

        # Device observations
        worker.device_discovered.connect(
            self.device_discovered
        )

        worker.device_count_changed.connect(
            self._on_device_count_changed
        )

        # Discovery results
        worker.result_ready.connect(
            self._on_result_ready
        )

        worker.completed.connect(
            self.completed
        )

        worker.cancelled.connect(
            self.cancelled
        )

        worker.failed.connect(
            self.failed
        )

        worker.cancellation_requested.connect(
            self.cancellation_requested
        )

        # Thread cleanup
        thread.finished.connect(
            worker.deleteLater
        )

        thread.finished.connect(
            self._on_thread_finished
        )

        thread.finished.connect(
            thread.deleteLater
        )

    # ========================================================
    # START DISCOVERY
    # ========================================================

    def start_discovery(
        self,
        discovery_type: Union[
            DiscoveryType, str
        ] = DiscoveryType.COMBINED,
        interface_name: str = "",
    ) -> None:

        if (
            self.is_running
            or self.discovery_service.is_running
        ):

            raise DiscoveryWorkerBusyError(
                "Discovery is already running."
            )

        discovery_type = normalize_enum(
            discovery_type,
            DiscoveryType,
        )

        interface_name = str(
            interface_name or ""
        ).strip()

        if discovery_type in (
            DiscoveryType.NETWORK,
            DiscoveryType.COMBINED,
        ) and not interface_name:

            raise DiscoveryWorkerError(
                "A network interface must be selected."
            )

        if discovery_type == DiscoveryType.USB:

            interface_name = ""

        self._progress = 0

        self._device_count = 0

        self._last_result = None

        self._status_message = "Preparing discovery..."

        self._thread = self._create_thread()

        self._worker = self._create_worker(
            discovery_type,
            interface_name,
        )

        self._worker.moveToThread(
            self._thread
        )

        self._connect_signals()

        self.running_changed.emit(True)

        self.progress_changed.emit(0)

        self.device_count_changed.emit(0)

        self.status_changed.emit(
            self._status_message
        )

        self._thread.start()

    # ========================================================
    # DISCOVERY CONVENIENCE METHODS
    # ========================================================

    def start_network_discovery(
        self,
        interface_name: str,
    ) -> None:

        self.start_discovery(
            discovery_type=DiscoveryType.NETWORK,
            interface_name=interface_name,
        )

    def start_usb_discovery(self) -> None:

        self.start_discovery(
            discovery_type=DiscoveryType.USB,
        )

    def start_combined_discovery(
        self,
        interface_name: str,
    ) -> None:

        self.start_discovery(
            discovery_type=DiscoveryType.COMBINED,
            interface_name=interface_name,
        )

    # ========================================================
    # CANCEL DISCOVERY
    # ========================================================

    @Slot()
    def cancel_discovery(self) -> None:

        if self._worker is None:
            return

        if not self.is_running:
            return

        # Call the thread-safe cancellation method directly.
        # A queued slot could remain blocked while run()
        # occupies the worker thread.

        self._worker.cancel()

    def cancel(self) -> None:

        self.cancel_discovery()

    # ========================================================
    # CONTROLLER CALLBACKS
    # ========================================================

    @Slot()
    def _on_started(self) -> None:

        self.started.emit()

    @Slot(int)
    def _on_progress_changed(
        self,
        progress: int,
    ) -> None:

        self._progress = progress

        self.progress_changed.emit(progress)

    @Slot(str)
    def _on_status_changed(
        self,
        message: str,
    ) -> None:

        self._status_message = message

        self.status_changed.emit(message)

    @Slot(int)
    def _on_device_count_changed(
        self,
        count: int,
    ) -> None:

        self._device_count = count

        self.device_count_changed.emit(count)

    @Slot(object)
    def _on_result_ready(
        self,
        result: DiscoveryResult,
    ) -> None:

        self._last_result = result

        self.result_ready.emit(result)

    # ========================================================
    # THREAD CLEANUP
    # ========================================================

    @Slot()
    def _on_thread_finished(self) -> None:

        self._worker = None

        self._thread = None

        self.running_changed.emit(False)

        self.finished.emit()

        LOGGER.info(
            "Discovery controller thread cleaned up."
        )

    # ========================================================
    # SHUTDOWN MANAGEMENT
    # ========================================================

    def shutdown(self) -> bool:
        """
        Request a safe asynchronous shutdown.

        Returns True if no discovery thread remains.
        Returns False if cancellation is still pending.

        The GUI should wait for finished before destroying
        this controller or closing the application.
        """

        if self._thread is None:

            return True

        self.cancel_discovery()

        return False