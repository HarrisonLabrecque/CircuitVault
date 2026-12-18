from threading import Event
import pytest
from database.database import DatabaseManager
from services.hardware_service import HardwareService
from models.monitoring_session import MonitoringSession
from models.hardware_snapshot import HardwareSnapshot
from models.hardware_metric import HardwareMetric


def test_stop_failure_restart(tmp_path):
    db = DatabaseManager(tmp_path / "run.db")
    db.initialize_database()
    service = HardwareService(db)
    stop = Event()

    class Fake:
        def sample(self):
            return HardwareSnapshot((HardwareMetric("cores", 4),), "test")

    class Broken:
        def sample(self):
            raise OSError("offline")

    with pytest.raises(OSError):
        service.manager.run(MonitoringSession(), stop, None, Broken())
    assert service.repository.sessions()[0]["status"] == "Failed"

    def notify(*args):
        with pytest.raises(RuntimeError):
            service.manager.run(MonitoringSession(), stop, None, Fake())
        stop.set()

    sid = service.manager.run(MonitoringSession(), stop, notify, Fake())
    assert service.repository.sessions()[0]["status"] == "Stopped"
    assert service.repository.history(sid)[0]["value"] == 4
