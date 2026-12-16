"""CircuitVault v0.4.0: acquisition configuration and recorded sessions."""
from dataclasses import dataclass, asdict, field
from enum import Enum
from models.sensor import positive_id, finite_number, clean_text, utc_timestamp


class AdapterType(str, Enum):
    SERIAL = 'Serial'
    TCP = 'TCP'
    ROS2 = 'ROS2'


class AcquisitionStatus(str, Enum):
    RUNNING = 'Running'
    COMPLETED = 'Completed'
    CANCELLED = 'Cancelled'
    FAILED = 'Failed'


@dataclass(frozen=True)
class AcquisitionConfig:
    device_id: int
    adapter_type: AdapterType
    endpoint: str
    sampling_interval: float = 1.0
    baudrate: int = 115200
    port: int | None = None
    data_format: str = 'JSON'
    timeout: float = 2.0

    def __post_init__(self):
        positive_id(self.device_id, 'Device ID')
        object.__setattr__(self, 'adapter_type', AdapterType(self.adapter_type))
        object.__setattr__(self, 'endpoint', clean_text(self.endpoint, 'endpoint', True))
        for name, low, high in [('sampling_interval', .05, 3600), ('timeout', .1, 10)]:
            value = finite_number(getattr(self, name), name)
            if not low <= value <= high:
                raise ValueError(f'{name} must be between {low} and {high}.')
            object.__setattr__(self, name, value)
        if type(self.baudrate) is not int or not 1 <= self.baudrate <= 4000000:
            raise ValueError('Invalid baud rate.')
        if self.adapter_type == AdapterType.TCP and (
            type(self.port) is not int or not 1 <= self.port <= 65535
        ):
            raise ValueError('Specify a valid TCP telemetry port.')
        if self.data_format not in ('JSON', 'CSV'):
            raise ValueError('Unsupported data format.')

    @property
    def display_endpoint(self):
        if self.adapter_type == AdapterType.TCP:
            host = f'[{self.endpoint}]' if ':' in self.endpoint else self.endpoint
            return f'{host}:{self.port}'
        return self.endpoint


@dataclass
class AcquisitionSession:
    device_id: int
    adapter_type: AdapterType
    endpoint: str
    sampling_interval: float = 1.0
    id: int | None = None
    status: AcquisitionStatus = AcquisitionStatus.RUNNING
    started_at: str = field(default_factory=utc_timestamp)
    completed_at: str | None = None
    readings_received: int = 0
    readings_saved: int = 0
    readings_rejected: int = 0
    error_message: str | None = None

    def __post_init__(self):
        positive_id(self.device_id)
        if self.id is not None:
            positive_id(self.id)
        self.adapter_type = AdapterType(self.adapter_type)
        self.status = AcquisitionStatus(self.status)
        self.endpoint = clean_text(self.endpoint, 'endpoint', True, maximum=512)
        self.sampling_interval = finite_number(self.sampling_interval)
        if self.sampling_interval <= 0:
            raise ValueError('Sampling interval must be positive.')
        for count in (self.readings_received, self.readings_saved, self.readings_rejected):
            if type(count) is not int or count < 0:
                raise ValueError('Invalid reading count.')
        if self.readings_saved + self.readings_rejected != self.readings_received:
            raise ValueError('Inconsistent reading counts.')

    @classmethod
    def from_dict(cls, data):
        data = dict(data)
        return cls(**{key: data[key] for key in cls.__dataclass_fields__ if key in data})

    def to_dict(self):
        data = asdict(self)
        data.update(adapter_type=self.adapter_type.value, status=self.status.value)
        return data
