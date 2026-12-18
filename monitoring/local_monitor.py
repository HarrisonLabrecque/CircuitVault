import logging, psutil
from monitoring.cpu_monitor import CpuMonitor
from monitoring.disk_monitor import DiskMonitor
from monitoring.memory_monitor import MemoryMonitor
from monitoring.network_monitor import NetworkMonitor
from monitoring.temperature_monitor import TemperatureMonitor
from monitoring.gpu_monitor import GpuMonitor
from monitoring.system_monitor import SystemMonitor
from models.hardware_snapshot import HardwareSnapshot
from models.hardware_metric import HardwareMetric


class LocalMonitor:
    def __init__(self):
        self.system = SystemMonitor()
        self.sources = [
            self.system,
            CpuMonitor(),
            MemoryMonitor(),
            DiskMonitor(),
            NetworkMonitor(),
            TemperatureMonitor(),
            GpuMonitor(),
        ]

    def sample(self):
        metrics = []
        for source in self.sources:
            try:
                for k, v in source.collect().items():
                    metrics.append(HardwareMetric(k, v))
            except (
                ValueError,
                OSError,
                NotImplementedError,
                psutil.Error,
                AttributeError,
                RuntimeError,
            ) as exc:
                logging.debug("Unavailable %s: %s", type(source).__name__, exc)
        return HardwareSnapshot(tuple(metrics), self.system.description())
