from dataclasses import dataclass
import re


@dataclass(frozen=True)
class MonitoringSession:
    host: str = ""
    interval: int = 5

    def __post_init__(self):
        if type(self.interval) != int or not 1 <= self.interval <= 3600:
            raise ValueError("Interval must be 1–3600 seconds")
        if self.host and not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,252}", self.host
        ):
            raise ValueError("Enter a configured SSH host alias or IPv4 address")

    @property
    def target(self):
        return "ssh:" + self.host.lower() if self.host else "local"
