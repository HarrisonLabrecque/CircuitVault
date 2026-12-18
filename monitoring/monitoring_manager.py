from threading import Lock
from monitoring.local_monitor import LocalMonitor
from monitoring.remote_monitor import RemoteMonitor


class MonitoringManager:
    def __init__(self, repo):
        self.repo = repo
        self.lock = Lock()

    def run(self, config, stop, notify, source=None):
        if not self.lock.acquire(False):
            raise RuntimeError("Monitoring is already running")
        try:
            source = source or (
                RemoteMonitor(config.host) if config.host else LocalMonitor()
            )
            sid = self.repo.start(config)
            error = None
            try:
                while not stop.is_set():
                    sample = source.sample()
                    if stop.is_set():
                        break
                    warnings = self.repo.save(sid, sample)
                    notify(sid, sample, warnings)
                    stop.wait(config.interval)
            except Exception as exc:
                error = str(exc) or type(exc).__name__
                raise
            finally:
                self.repo.finish(sid, error)
            return sid
        finally:
            self.lock.release()
