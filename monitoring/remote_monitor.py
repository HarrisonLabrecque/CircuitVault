"""One sample from an explicitly configured SSH host using the user's existing keys."""

import json, subprocess
from models.monitoring_session import MonitoringSession
from models.hardware_metric import HardwareMetric
from models.hardware_snapshot import HardwareSnapshot


class RemoteMonitor:
    def __init__(self, host):
        if not host:
            raise ValueError("Missing SSH host")
        self.host = MonitoringSession(host).host

    def sample(self):
        args = [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ConnectTimeout=5",
            "-o",
            "ClearAllForwardings=yes",
            "-o",
            "ForwardAgent=no",
            self.host,
            "python3 ~/circuitvault/agent/circuitvault_agent.py",
        ]
        result = subprocess.run(
            args,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            raise RuntimeError(
                "SSH telemetry failed. " + result.stderr[:300].decode("utf8", "replace")
            )
        if len(result.stdout) > 16384:
            raise ValueError("Oversized agent response")
        data = json.loads(result.stdout)
        if not isinstance(data, dict) or not isinstance(data.get("metrics"), dict):
            raise ValueError("Invalid remote sample")
        return HardwareSnapshot(
            tuple(HardwareMetric(k, v) for k, v in data["metrics"].items()),
            data["system"],
        )
