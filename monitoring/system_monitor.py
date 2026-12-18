import platform, time, psutil


class SystemMonitor:
    def collect(self):
        data = {"uptime": max(0, time.time() - psutil.boot_time()) / 3600}
        cores = psutil.cpu_count()
        if cores:
            data["cores"] = cores
        return data

    def description(self):
        return f"{platform.node()} • {platform.system()} {platform.release()} • {platform.machine()}"[
            :256
        ]
