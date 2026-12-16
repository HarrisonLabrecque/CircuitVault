"""Read-only TCP telemetry client for one authorized, configured device.
No network scanning, commands, SSH authentication or remote control.
"""
import socket
from sensors.base_adapter import BaseAdapter, AdapterError


class TCPAdapter(BaseAdapter):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self._socket = None

    def open(self):
        self._socket = socket.create_connection((self.config.endpoint,self.config.port),
                                               timeout=self.config.timeout)
        self._socket.settimeout(min(self.config.timeout,.25))

    def _read_chunk(self):
        if self._socket is None:
            raise AdapterError('TCP connection is not open.')
        try:
            data = self._socket.recv(4096)
        except socket.timeout:
            return None
        if not data:
            raise EOFError('Telemetry server closed the connection.')
        return data

    def close(self):
        if self._socket is not None:
            try:
                self._socket.close()
            finally:
                self._socket = None
