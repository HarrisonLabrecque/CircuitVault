"""Read newline-delimited telemetry from a user-selected serial port."""
from sensors.base_adapter import BaseAdapter, AdapterError


class SerialAdapter(BaseAdapter):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self._serial = None

    def open(self):
        try:
            import serial
        except ImportError as error:
            raise AdapterError('Install pyserial to use serial acquisition.') from error
        self._serial = serial.Serial(port=self.config.endpoint, baudrate=self.config.baudrate,
                                     timeout=min(self.config.timeout, .25))

    def _read_chunk(self):
        if self._serial is None:
            raise AdapterError('Serial port is not open.')
        return self._serial.read(min(4096,max(1,self._serial.in_waiting))) or None

    def close(self):
        if self._serial is not None:
            try:
                self._serial.close()
            finally:
                self._serial = None
