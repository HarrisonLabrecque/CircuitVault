class GpuMonitor:
    def collect(self):
        try:
            import pynvml as nv
        except ImportError:
            return {}
        try:
            nv.nvmlInit()
            try:
                card = nv.nvmlDeviceGetHandleByIndex(0)
                result = {}
                for name, getter in [
                    ("gpu_percent", lambda: nv.nvmlDeviceGetUtilizationRates(card).gpu),
                    (
                        "gpu_memory",
                        lambda: nv.nvmlDeviceGetMemoryInfo(card).used / 2**20,
                    ),
                    (
                        "gpu_temperature",
                        lambda: nv.nvmlDeviceGetTemperature(
                            card, nv.NVML_TEMPERATURE_GPU
                        ),
                    ),
                ]:
                    try:
                        result[name] = getter()
                    except nv.NVMLError:
                        pass
                return result
            finally:
                nv.nvmlShutdown()
        except nv.NVMLError:
            return {}
