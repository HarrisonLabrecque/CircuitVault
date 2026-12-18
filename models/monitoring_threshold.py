from dataclasses import dataclass
from models.hardware_metric import HardwareMetric


@dataclass(frozen=True)
class MonitoringThreshold:
    name: str
    upper_limit: float

    def __post_init__(self):
        HardwareMetric(self.name, self.upper_limit)

    def triggered(self, metric):
        return self.name == metric.name and metric.value >= self.upper_limit
