from dataclasses import dataclass, field
from datetime import datetime, timezone
from models.hardware_metric import HardwareMetric


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass(frozen=True)
class HardwareSnapshot:
    metrics: tuple[HardwareMetric, ...]
    system_info: str
    captured: str = field(default_factory=now)

    def __post_init__(self):
        if not self.metrics or len(set(m.name for m in self.metrics)) != len(
            self.metrics
        ):
            raise ValueError("Empty sample or duplicate metric")
        if (
            not isinstance(self.system_info, str)
            or len(self.system_info) > 256
            or not self.system_info.isprintable()
        ):
            raise ValueError("Invalid system description")
