import psutil


class TemperatureMonitor:
    def collect(self):
        sensors = getattr(psutil, "sensors_temperatures", lambda: {})()
        values = [
            item.current
            for group in sensors.values()
            for item in group
            if item.current is not None and -100 < item.current < 250
        ]
        return {"temperature": max(values)} if values else {}
