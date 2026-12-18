import psutil
from monitoring.base_monitor import RateMonitor


class NetworkMonitor(RateMonitor):
    def collect(self):
        net = psutil.net_io_counters()
        return (
            self.rates(dict(download=net.bytes_recv, upload=net.bytes_sent))
            if net
            else {}
        )
