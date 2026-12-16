"""CircuitVault v0.4.0: registered sensor definitions."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from math import isfinite


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def timestamp(value=None) -> str:
    if value is None:
        return utc_timestamp()
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Timestamp must be an ISO-8601 string.')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec='microseconds')


def positive_id(value, name='ID') -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f'{name} must be a positive integer.')
    return value


def finite_number(value, name='Value') -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f'{name} must be numeric.')
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError(f'{name} must be numeric.') from error
    if not isfinite(result):
        raise ValueError(f'{name} must be finite.')
    return result


def clean_text(value, name, required=False, maximum=256):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise ValueError(f'{name} must be text.')
    value = value.strip()
    if (required and not value) or len(value) > maximum or '\x00' in value:
        raise ValueError(f'Invalid {name}.')
    return value


@dataclass
class Sensor:
    device_id: int
    name: str
    metric: str
    unit: str = ''
    description: str = ''
    minimum_value: float | None = None
    maximum_value: float | None = None
    enabled: bool = True
    id: int | None = None
    created_at: str | None = None
    updated_at: str | None = None

    def __post_init__(self):
        positive_id(self.device_id, 'Device ID')
        if self.id is not None:
            positive_id(self.id)
        self.name = clean_text(self.name, 'sensor name', True)
        self.metric = clean_text(self.metric, 'metric', True)
        self.unit = clean_text(self.unit, 'unit')
        self.description = clean_text(self.description, 'description', maximum=4096)
        if self.minimum_value is not None:
            self.minimum_value = finite_number(self.minimum_value, 'Minimum')
        if self.maximum_value is not None:
            self.maximum_value = finite_number(self.maximum_value, 'Maximum')
        if (self.minimum_value is not None and self.maximum_value is not None
                and self.minimum_value > self.maximum_value):
            raise ValueError('Minimum must not exceed maximum.')
        if type(self.enabled) not in (bool, int) or self.enabled not in (0, 1):
            raise ValueError('Enabled must be a boolean.')
        self.enabled = bool(self.enabled)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        data = dict(data)
        return cls(**{key: data[key] for key in cls.__dataclass_fields__ if key in data})
