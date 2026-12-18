import time


class RateMonitor:
    def __init__(self):
        self.previous = None

    def rates(self, counters):
        current = time.monotonic()
        old = self.previous
        self.previous = (current, counters)
        if not old or current <= old[0]:
            return {}
        elapsed = current - old[0]
        return {
            name: (value - old[1][name]) / elapsed / 1048576
            for name, value in counters.items()
            if name in old[1] and value >= old[1][name]
        }
