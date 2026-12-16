"""Future TerraCore / ROS 2 telemetry interface (not a working ROS 2 bridge).
A later implementation may subscribe to approved telemetry topics and provide
UTF-8 JSON lines through the same BaseAdapter contract. No rclpy dependency,
ROS command publication, remote execution or actuator control in v0.4.0.
"""
from sensors.base_adapter import BaseAdapter, AdapterError


class ROS2Adapter(BaseAdapter):
    def __init__(self, config):
        super().__init__()
        self.config = config

    def open(self):
        raise AdapterError('ROS 2 integration is reserved for a future version; use serial or TCP telemetry.')

    def _read_chunk(self):
        raise AdapterError('ROS 2 adapter is not implemented.')

    def close(self):
        pass
