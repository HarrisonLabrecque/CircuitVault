from pathlib import Path
import psutil
from monitoring.base_monitor import RateMonitor


class DiskMonitor(RateMonitor):
    def collect(self):
        usage = psutil.disk_usage(Path.home().anchor)
        data = dict(disk_percent=usage.percent, disk_free=usage.free / 2**30)
        try:
            io = psutil.disk_io_counters()
            if io:
                data.update(
                    self.rates(dict(disk_read=io.read_bytes, disk_write=io.write_bytes))
                )
        except (OSError, psutil.Error, NotImplementedError):
            pass
        return data
