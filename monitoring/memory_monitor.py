import psutil


class MemoryMonitor:
    def collect(self):
        mem = psutil.virtual_memory()
        return dict(
            memory_percent=mem.percent,
            memory_used=(mem.total - mem.available) / 2**30,
            memory_total=mem.total / 2**30,
            swap_percent=psutil.swap_memory().percent,
        )
