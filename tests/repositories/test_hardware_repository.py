import pytest
from database.database import DatabaseManager
from database.migrations import MigrationManager, MigrationError
from database.hardware_repository import HardwareRepository
from models.monitoring_session import MonitoringSession
from models.hardware_metric import HardwareMetric
from models.hardware_snapshot import HardwareSnapshot


def test_legacy(tmp_path):
    db = DatabaseManager(tmp_path / "upgrade.db")
    with db.get_connection() as c:
        db.create_base_tables(c)
        db.create_base_indexes(c)
        m = MigrationManager(c)
        for version in range(1, 5):
            m.migrations[version]()
            m.set_schema_version(version)
        c.execute("INSERT INTO devices(name,device_type) VALUES('pi','Pi')")
        c.execute("INSERT INTO sensors(device_id,name,metric) VALUES(1,'x','y')")
        c.execute(
            "INSERT INTO sensor_readings(device_id,sensor_id,sensor_name,metric,value) VALUES(1,1,'x','y',123)"
        )
    db.initialize_database()
    db.initialize_database()
    assert db.get_schema_version() == 5
    with db.get_connection() as c:
        assert (
            c.execute("SELECT value FROM sensor_readings WHERE sensor_id=1").fetchone()[
                0
            ]
            == 123
        )
    assert db.check_foreign_key_integrity() == []


def test_rollback(tmp_path):
    db = DatabaseManager(tmp_path / "rollback.db")
    with db.get_connection() as c:
        c.execute("PRAGMA user_version=4")
        c.execute("CREATE TABLE hardware_snapshots(id INTEGER)")
        with pytest.raises(MigrationError):
            MigrationManager(c).run_migrations()
        assert c.execute("PRAGMA user_version").fetchone()[0] == 4
        assert not MigrationManager(c).table_exists("monitoring_sessions")


def test_history(tmp_path):
    db = DatabaseManager(tmp_path / "history.db")
    db.initialize_database()
    repo = HardwareRepository(db)
    repo.configure("local", {"cpu_percent": 80})
    assert repo.thresholds("ssh:pi") == {}
    sid = repo.start(MonitoringSession())
    sample = HardwareSnapshot((HardwareMetric("cpu_percent", 80),), "test")
    assert repo.save(sid, sample) == {"cpu_percent"}
    assert repo.history(sid)[0]["warning"] == 1
    repo.finish(sid)
    with pytest.raises(ValueError):
        repo.save(sid, sample)
    assert db.get_hardware_statistics()["snapshots"] == 1
