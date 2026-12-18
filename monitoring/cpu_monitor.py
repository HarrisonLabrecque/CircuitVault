import psutil


class CpuMonitor:
    def collect(self):
        data = {"cpu_percent": psutil.cpu_percent(interval=0.15)}
        try:
            freq = psutil.cpu_freq()
            if freq and freq.current > 0:
                data["frequency"] = freq.current
        except (OSError, NotImplementedError, AttributeError, psutil.Error):
            pass
        return data
