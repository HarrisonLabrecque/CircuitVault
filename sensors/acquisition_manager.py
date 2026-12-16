"""Blocking acquisition engine; run in a worker, never the GUI thread."""
import logging
from threading import Event, Lock
from models.acquisition_session import AdapterType, AcquisitionStatus
from sensors.base_adapter import FrameError
from sensors.data_parser import parse_reading, DataParseError
from sensors.data_validator import ReadingValidationError
from sensors.serial_adapter import SerialAdapter
from sensors.tcp_adapter import TCPAdapter
from sensors.ros2_adapter import ROS2Adapter

LOGGER = logging.getLogger(__name__)


class AcquisitionManager:
    def __init__(self, sensor_repository, acquisition_repository, adapter_factory=None):
        self.sensors = sensor_repository
        self.sessions = acquisition_repository
        self._factory = adapter_factory or self.create_adapter
        self._lock = Lock()

    @staticmethod
    def create_adapter(config):
        return {AdapterType.SERIAL:SerialAdapter, AdapterType.TCP:TCPAdapter,
                AdapterType.ROS2:ROS2Adapter}[config.adapter_type](config)

    @property
    def is_running(self):
        return self._lock.locked()

    @staticmethod
    def _notify(callback, value):
        if callback:
            try:
                callback(value)
            except Exception:
                LOGGER.exception('Acquisition callback failed.')

    def run(self, config, stop_event=None, reading_callback=None, status_callback=None):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('An acquisition is already running.')
        stop = stop_event if stop_event is not None else Event()
        session = adapter = None
        status = AcquisitionStatus.COMPLETED
        error_message = None
        try:
            session = self.sessions.create_session(config)
            if stop.is_set():
                status = AcquisitionStatus.CANCELLED
            else:
                adapter = self._factory(config)
                self._notify(status_callback,'Connecting...')
                adapter.open()
                self._notify(status_callback,'Receiving telemetry...')
                while not stop.is_set():
                    try:
                        line = adapter.read_line()
                        if line is None:
                            continue
                        if stop.is_set():
                            break
                        reading = parse_reading(line,device_id=config.device_id,source=config.adapter_type.value,
                                                session_id=session.id,data_format=config.data_format)
                        reading_id = self.sensors.add_reading(reading)
                    except EOFError:
                        break
                    except (FrameError, DataParseError, ReadingValidationError) as error:
                        self.sessions.reject_reading(session.id)
                        self._notify(status_callback,f'Rejected frame: {error}')
                    else:
                        self._notify(reading_callback,self.sensors.get_reading(reading_id))
                    stop.wait(config.sampling_interval)
                if stop.is_set():
                    status = AcquisitionStatus.CANCELLED
        except Exception as error:
            status = AcquisitionStatus.CANCELLED if stop.is_set() else AcquisitionStatus.FAILED
            error_message = str(error)
            LOGGER.exception('Acquisition stopped with an error.')
            if session is None:
                raise
        finally:
            try:
                if adapter is not None:
                    try:
                        adapter.close()
                    except Exception as error:
                        LOGGER.exception('Could not close adapter.')
                        if status != AcquisitionStatus.FAILED:
                            status, error_message = AcquisitionStatus.FAILED, str(error)
                if session is not None:
                    session = self.sessions.finish_session(session.id,status,error_message)
            finally:
                self._lock.release()
        return session
