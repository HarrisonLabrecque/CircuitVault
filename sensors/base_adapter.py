"""Read-only line-framed telemetry adapter contract and bounded frame buffer."""
from abc import ABC, abstractmethod


class AdapterError(RuntimeError):
    pass


class FrameError(ValueError):
    pass


class BaseAdapter(ABC):
    MAX_FRAME = 8192

    def __init__(self):
        self._buffer = bytearray()
        self._discarding = False

    @abstractmethod
    def open(self): ...

    @abstractmethod
    def _read_chunk(self) -> bytes | None:
        """Return bytes, None on timeout; raise on disconnection."""

    @abstractmethod
    def close(self): ...

    def read_line(self) -> bytes | None:
        # Read at most one transport chunk per call to bound cancellation latency.
        if b'\n' not in self._buffer:
            chunk = self._read_chunk()
            if chunk is None:
                return None
            self._buffer.extend(chunk)
        if self._discarding:
            boundary = self._buffer.find(b'\n')
            if boundary < 0:
                self._buffer.clear()
                return None
            del self._buffer[:boundary+1]
            self._discarding = False
            return None
        boundary = self._buffer.find(b'\n')
        if boundary < 0:
            if len(self._buffer) > self.MAX_FRAME:
                self._buffer.clear()
                self._discarding = True
                raise FrameError('Telemetry frame exceeds size limit.')
            return None
        line = bytes(self._buffer[:boundary])
        del self._buffer[:boundary+1]
        if len(line) > self.MAX_FRAME:
            raise FrameError('Telemetry frame exceeds size limit.')
        return line.rstrip(b'\r')
