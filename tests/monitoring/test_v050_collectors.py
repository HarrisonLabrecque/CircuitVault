import subprocess
import pytest
from monitoring.local_monitor import LocalMonitor
from monitoring.remote_monitor import RemoteMonitor
from monitoring.base_monitor import RateMonitor
from models.hardware_metric import HardwareMetric
from models.monitoring_session import MonitoringSession


def test_real_local():
    monitor = LocalMonitor()
    sample = monitor.sample()
    assert {"cpu_percent", "memory_percent", "uptime"} <= {
        m.name for m in sample.metrics
    }


@pytest.mark.parametrize("value", [True, -1, 101, float("inf"), float("nan")])
def test_invalid(value):
    with pytest.raises(ValueError):
        HardwareMetric("cpu_percent", value)


@pytest.mark.parametrize("host", ["-oProxyCommand=x", "abc;xyz", "user@server", "a b"])
def test_invalid_host(host):
    with pytest.raises(ValueError):
        MonitoringSession(host)


def test_rates(monkeypatch):
    times = iter([1, 3, 4])
    monkeypatch.setattr("monitoring.base_monitor.time.monotonic", lambda: next(times))
    monitor = RateMonitor()
    assert monitor.rates({"upload": 0}) == {}
    assert monitor.rates({"upload": 2097152}) == {"upload": 1}
    assert monitor.rates({"upload": 1}) == {}


def test_agent(monkeypatch):
    def run(args, **kw):
        assert "StrictHostKeyChecking=yes" in args and args[-2] == "my-pi"
        return subprocess.CompletedProcess(
            args, 0, b'{"system":"Pi","metrics":{"cpu_percent":20}}'
        )

    monkeypatch.setattr(subprocess, "run", run)
    assert RemoteMonitor("my-pi").sample().metrics[0].value == 20


def test_bad_agent(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            [], 0, b'{"metrics":{"unknown":5},"system":"Pi"}'
        ),
    )
    with pytest.raises(ValueError):
        RemoteMonitor("pi").sample()
