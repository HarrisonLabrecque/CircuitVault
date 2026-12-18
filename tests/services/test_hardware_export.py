import csv, pytest
from database.database import DatabaseManager
from services.hardware_service import HardwareService
from models.monitoring_session import MonitoringSession
from models.hardware_snapshot import HardwareSnapshot
from models.hardware_metric import HardwareMetric


def test_export(tmp_path):
    db = DatabaseManager(tmp_path / "export.db")
    db.initialize_database()
    service = HardwareService(db)
    repo = service.repository
    sid = repo.start(MonitoringSession())
    repo.save(sid, HardwareSnapshot((HardwareMetric("cores", 4),), "test"))
    repo.finish(sid)
    path = tmp_path / "out.csv"
    assert service.exporter.export(sid, path) == 1
    with path.open(encoding="utf-8-sig") as f:
        assert next(csv.DictReader(f))["metric"] == "cores"
    with pytest.raises(FileExistsError):
        service.exporter.export(sid, path)
