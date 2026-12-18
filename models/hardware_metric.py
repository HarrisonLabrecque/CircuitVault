from dataclasses import dataclass
from math import isfinite

UNITS = {
    "cpu_percent": "%",
    "frequency": "MHz",
    "memory_percent": "%",
    "swap_percent": "%",
    "memory_used": "GiB",
    "memory_total": "GiB",
    "disk_percent": "%",
    "disk_free": "GiB",
    "disk_read": "MiB/s",
    "disk_write": "MiB/s",
    "download": "MiB/s",
    "upload": "MiB/s",
    "temperature": "°C",
    "gpu_percent": "%",
    "gpu_temperature": "°C",
    "gpu_memory": "MiB",
    "uptime": "h",
    "cores": "count",
}


@dataclass(frozen=True)
class HardwareMetric:
    name: str
    value: float

    def __post_init__(self):
        if (
            self.name not in UNITS
            or type(self.value) not in (int, float)
            or not isfinite(self.value)
        ):
            raise ValueError("Unknown metric or invalid number")
        if self.unit == "%" and not 0 <= self.value <= 100:
            raise ValueError("Percentage outside 0–100")
        if self.unit != "°C" and self.value < 0:
            raise ValueError("Negative hardware counter")

    @property
    def unit(self):
        return UNITS[self.name]
