"""CircuitVault v0.4.0: numeric sensor readings, including legacy manual rows."""
from dataclasses import dataclass, asdict, field
from enum import Enum
from models.sensor import clean_text, finite_number, positive_id, timestamp, utc_timestamp


class ReadingSource(str, Enum):
    MANUAL = 'Manual'
    SERIAL = 'Serial'
    TCP = 'TCP'
    ROS2 = 'ROS2'


@dataclass
class SensorReading:
    device_id: int
    sensor_name: str
    metric: str
    value: float
    unit: str = ''
    timestamp: str = field(default_factory=utc_timestamp)
    id: int | None = None
    sensor_id: int | None = None
    acquisition_session_id: int | None = None
    source: ReadingSource = ReadingSource.MANUAL
    received_at: str | None = None

    def __post_init__(self):
        positive_id(self.device_id, 'Device ID')
        for name in ('id', 'sensor_id', 'acquisition_session_id'):
            if getattr(self, name) is not None:
                positive_id(getattr(self, name), name)
        self.sensor_name = clean_text(self.sensor_name, 'sensor name', True)
        self.metric = clean_text(self.metric, 'metric', True)
        self.value = finite_number(self.value)
        self.unit = clean_text(self.unit, 'unit')
        self.timestamp = timestamp(self.timestamp)
        self.received_at = timestamp(self.received_at or self.timestamp)
        self.source = ReadingSource(self.source)

    def to_dict(self):
        result = asdict(self)
        result['source'] = self.source.value
        return result

    @classmethod
    def from_dict(cls, data):
        data = dict(data)
        return cls(**{key: data[key] for key in cls.__dataclass_fields__ if key in data})
