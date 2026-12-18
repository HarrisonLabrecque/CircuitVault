"""
CircuitVault v0.5.0 - Sensor Pipeline Regression Tests
File: tests/test_sensor_pipeline.py

Tests:
    - Database schema version 5
    - Migration from schema version 3 to 5
    - Legacy data preservation
    - Sensor definitions
    - Manual sensor readings
    - Sensor data validation
    - JSON and CSV parsing
    - Acquisition session consistency
    - Partial and oversized frames
    - Acquisition cancellation
    - Acquisition error handling
    - TCP loopback communication
    - Simulated serial communication
    - CSV export
    - Database backups
    - Reserved ROS 2 integration

Preserves existing v0.4.0 sensor pipeline regression coverage.
No physical hardware or Qt required.
Runtime verification pending.
"""

import csv
import socket
import sqlite3
import sys

from threading import Event, Thread
from types import SimpleNamespace

import pytest

from database.database import DatabaseManager

from database.migrations import (
    CURRENT_SCHEMA_VERSION,
    MigrationManager,
)

from models.sensor import Sensor

from models.sensor_reading import (
    SensorReading,
    ReadingSource,
)

from models.acquisition_session import (
    AcquisitionConfig,
    AcquisitionStatus,
)

from sensors.acquisition_manager import AcquisitionManager
from sensors.base_adapter import BaseAdapter, FrameError
from sensors.data_parser import parse_reading, DataParseError
from sensors.data_validator import ReadingValidationError
from sensors.serial_adapter import SerialAdapter
from sensors.tcp_adapter import TCPAdapter

from services.sensor_service import SensorService
from services.sensor_export_service import SensorExportService


# ============================================================
# DATABASE FIXTURE
# ============================================================

@pytest.fixture
def telemetry_db(tmp_path):
    """Create an isolated telemetry database."""

    db = DatabaseManager(
        tmp_path / "v050.db"
    )

    db.initialize_database()

    with db.get_connection() as conn:

        conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES ('Test board', 'ESP32')
        """)

    return db


# ============================================================
# SENSOR SERVICE FIXTURE
# ============================================================

@pytest.fixture
def sensor_service_v050(telemetry_db):
    """Create a sensor service with a configured sensor."""

    service = SensorService(telemetry_db)

    service.add_sensor(
        Sensor(
            1,
            "temperature",
            "temperature",
            "C",
            minimum_value=-50,
            maximum_value=100,
        )
    )

    return service


# ============================================================
# ACQUISITION CONFIGURATION
# ============================================================

def config(**kwargs):
    """Create a default acquisition configuration."""

    return AcquisitionConfig(
        1,
        "TCP",
        "127.0.0.1",
        port=8765,
        sampling_interval=0.05,
        **kwargs,
    )


# ============================================================
# DATABASE SCHEMA VERSION 5
# ============================================================

def test_schema_5_and_empty_statistics(telemetry_db):
    """Verify schema version 5 and empty sensor statistics."""

    assert CURRENT_SCHEMA_VERSION == 5

    assert (
        telemetry_db.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )

    telemetry_db.initialize_database()

    assert telemetry_db.get_sensor_count() == 0

    assert (
        telemetry_db.get_sensor_reading_count()
        == 0
    )

    assert (
        telemetry_db.get_acquisition_statistics()[
            "total_sessions"
        ]
        == 0
    )

    assert telemetry_db.check_database_integrity()

    assert (
        telemetry_db.check_foreign_key_integrity()
        == []
    )


# ============================================================
# LEGACY DATABASE MIGRATION
# ============================================================

def test_upgrade_3_to_5_preserves_legacy_data(tmp_path):
    """Verify historical schema 3 data survives migration."""

    db = DatabaseManager(
        tmp_path / "legacy.db"
    )

    with db.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        db.create_base_tables(conn)
        db.create_base_indexes(conn)

        manager = MigrationManager(conn)

        for version in (1, 2, 3):

            manager.migrations[version]()
            manager.set_schema_version(version)

        conn.execute("""
            INSERT INTO components (
                name,
                category,
                quantity
            )
            VALUES ('LED', 'Optics', 3)
        """)

        conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES ('Board', 'ESP32')
        """)

        conn.execute("""
            INSERT INTO sensor_readings (
                device_id,
                sensor_name,
                metric,
                value,
                unit
            )
            VALUES (
                1,
                'legacy',
                'temperature',
                23,
                'C'
            )
        """)

        conn.execute("""
            INSERT INTO discovery_sessions (
                discovery_type
            )
            VALUES ('USB')
        """)

    assert db.get_schema_version() == 3

    db.initialize_database()

    with db.get_connection() as conn:

        row = conn.execute("""
            SELECT *
            FROM sensor_readings
        """).fetchone()

        assert row is not None
        assert row["id"] == 1
        assert row["value"] == 23
        assert row["source"] == "Manual"
        assert row["sensor_id"] is None

        assert (
            row["received_at"]
            == row["timestamp"]
        )

        assert conn.execute("""
            SELECT quantity
            FROM components
        """).fetchone()[0] == 3

        assert conn.execute("""
            SELECT COUNT(*)
            FROM discovery_sessions
        """).fetchone()[0] == 1

    assert (
        db.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )

    assert db.check_database_integrity() is True
    assert db.check_foreign_key_integrity() == []


# ============================================================
# MANUAL READINGS AND SENSOR DEFINITIONS
# ============================================================

def test_manual_readings_and_sensor_definition(
    sensor_service_v050,
):
    """Verify sensor definitions and manual readings."""

    service = sensor_service_v050

    reading = SensorReading(
        1,
        "temperature",
        "temperature",
        25,
        "C",
    )

    key = service.add_manual_reading(reading)

    stored = service.repository.get_reading(key)

    assert stored.sensor_id == 1
    assert stored.source == ReadingSource.MANUAL
    assert stored.value == 25

    legacy_reading = SensorReading(
        1,
        "legacy",
        "voltage",
        3.3,
        "V",
    )

    assert service.add_manual_reading(
        legacy_reading
    ) > 0

    assert (
        service.database.get_sensor_reading_count()
        == 2
    )

    sensor = service.repository.get_sensor(1)

    sensor.unit = "F"

    with pytest.raises(ValueError):

        service.update_sensor(1, sensor)

    assert service.delete_sensor(1)

    assert (
        service.repository.get_reading(key).sensor_id
        is None
    )


# ============================================================
# SENSOR VALUE VALIDATION
# ============================================================

@pytest.mark.parametrize(
    "bad",
    [
        True,
        float("nan"),
        float("inf"),
        "NaN",
        "abc",
    ],
)
def test_nonfinite_and_boolean_rejected(bad):
    """Verify invalid sensor values are rejected."""

    with pytest.raises(ValueError):

        SensorReading(
            1,
            "t",
            "temp",
            bad,
            "C",
        )


# ============================================================
# JSON AND CSV PARSERS
# ============================================================

def test_json_and_csv_parsers():
    """Verify supported sensor data formats."""

    reading = parse_reading(
        b'{"sensor_name":"t","metric":"temp",'
        b'"value":21,"unit":"C"}',
        device_id=1,
        source="Manual",
    )

    assert reading.value == 21

    csv_reading = parse_reading(
        "t,temp,22,C",
        device_id=1,
        source="Manual",
        data_format="CSV",
    )

    assert csv_reading.value == 22

    with pytest.raises(DataParseError):

        parse_reading(
            '{"sensor_name":"t","metric":"temp",'
            '"value":3,"device_id":2}',
            device_id=1,
            source="Manual",
        )

    with pytest.raises(DataParseError):

        parse_reading(
            b"bad",
            device_id=1,
            source="Manual",
        )


# ============================================================
# SENSOR LIMITS AND UNIT VALIDATION
# ============================================================

def test_limits_and_unit_checks(sensor_service_v050):
    """Verify sensor limits and units are enforced."""

    service = sensor_service_v050

    for value, unit in (
        (110, "C"),
        (21, "F"),
    ):

        with pytest.raises(ReadingValidationError):

            service.add_manual_reading(
                SensorReading(
                    1,
                    "temperature",
                    "temperature",
                    value,
                    unit,
                )
            )

    assert (
        service.database.get_sensor_reading_count()
        == 0
    )


# ============================================================
# ACQUISITION SESSION CONSISTENCY
# ============================================================

def test_session_device_and_source_consistency(
    sensor_service_v050,
):
    """Verify acquisition readings match session configuration."""

    service = sensor_service_v050

    session = (
        service.acquisition_repository.create_session(
            config()
        )
    )

    with pytest.raises(ReadingValidationError):

        service.repository.add_reading(
            SensorReading(
                1,
                "temperature",
                "temperature",
                20,
                "C",
                source="Serial",
                acquisition_session_id=session.id,
            )
        )

    with pytest.raises(ReadingValidationError):

        service.repository.add_reading(
            SensorReading(
                1,
                "unknown",
                "temperature",
                20,
                "C",
                source="TCP",
                acquisition_session_id=session.id,
            )
        )

    stored_session = (
        service.acquisition_repository.get_session(
            session.id
        )
    )

    assert stored_session.readings_saved == 0

    service.acquisition_repository.finish_session(
        session.id,
        "Cancelled",
    )


# ============================================================
# SIMULATED ACQUISITION ADAPTER
# ============================================================

class FakeAdapter(BaseAdapter):
    """Simulated adapter for hardware-independent testing."""

    def __init__(self, chunks):

        super().__init__()

        self.chunks = iter(chunks)
        self.closed = False

    def open(self):
        """Simulate opening a connection."""

        pass

    def _read_chunk(self):
        """Return the next simulated data chunk."""

        try:

            return next(self.chunks)

        except StopIteration:

            raise EOFError() from None

    def close(self):
        """Simulate closing the connection."""

        self.closed = True


# ============================================================
# PARTIAL AND MULTIPLE FRAMES
# ============================================================

def test_partial_frames_and_multiple_frames():
    """Verify partial and combined frames are processed."""

    adapter = FakeAdapter(
        [
            b"a",
            b"b\r\nc\n",
            b"d\n",
        ]
    )

    assert adapter.read_line() is None
    assert adapter.read_line() == b"ab"
    assert adapter.read_line() == b"c"
    assert adapter.read_line() == b"d"


# ============================================================
# OVERSIZED FRAME RECOVERY
# ============================================================

def test_oversize_frame_recovery():
    """Verify recovery after an oversized frame."""

    adapter = FakeAdapter(
        [
            b"x" * 8193,
            b"ignored\nok\n",
        ]
    )

    with pytest.raises(FrameError):

        adapter.read_line()

    assert adapter.read_line() is None
    assert adapter.read_line() == b"ok"


# ============================================================
# ACQUISITION PROCESSING
# ============================================================

def test_acquisition_saves_and_rejects(
    sensor_service_v050,
):
    """Verify valid readings are saved and invalid ones rejected."""

    service = sensor_service_v050

    adapter = FakeAdapter(
        [
            b'{"sensor_name":"temperature",'
            b'"metric":"temperature",'
            b'"value":21,"unit":"C"}\ninvalid\n'
        ]
    )

    manager = AcquisitionManager(
        service.repository,
        service.acquisition_repository,
        lambda c: adapter,
    )

    readings = []

    result = manager.run(
        config(),
        reading_callback=readings.append,
    )

    assert result.status == AcquisitionStatus.COMPLETED

    assert (
        result.readings_received,
        result.readings_saved,
        result.readings_rejected,
    ) == (2, 1, 1)

    assert len(readings) == 1
    assert readings[0].value == 21
    assert adapter.closed
    assert not manager.is_running

    assert (
        service.database.get_acquisition_statistics()[
            "total_readings_saved"
        ]
        == 1
    )


# ============================================================
# ACQUISITION CANCELLATION
# ============================================================

def test_prestart_cancellation(sensor_service_v050):
    """Verify cancellation before an adapter is opened."""

    service = sensor_service_v050

    stop = Event()
    stop.set()

    def no_adapter(_):

        raise AssertionError(
            "Should not open adapter"
        )

    manager = AcquisitionManager(
        service.repository,
        service.acquisition_repository,
        no_adapter,
    )

    result = manager.run(
        config(),
        stop_event=stop,
    )

    assert result.status == AcquisitionStatus.CANCELLED

    assert not manager.is_running


# ============================================================
# ACQUISITION ERROR HANDLING
# ============================================================

def test_failed_open_releases_manager(
    sensor_service_v050,
):
    """Verify failed connections release acquisition resources."""

    service = sensor_service_v050

    class FailedAdapter(FakeAdapter):

        def open(self):

            raise OSError(
                "simulated port error"
            )

    adapter = FailedAdapter([])

    manager = AcquisitionManager(
        service.repository,
        service.acquisition_repository,
        lambda c: adapter,
    )

    result = manager.run(config())

    assert result.status == AcquisitionStatus.FAILED
    assert adapter.closed
    assert not manager.is_running

    assert (
        result.error_message
        == "simulated port error"
    )


# ============================================================
# TCP LOOPBACK COMMUNICATION
# ============================================================

def test_tcp_loopback_adapter():
    """Verify TCP communication using a local test connection."""

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as listener:

        listener.bind(
            ("127.0.0.1", 0)
        )

        listener.listen(1)
        listener.settimeout(2)

        port = listener.getsockname()[1]

        def serve():

            conn, _ = listener.accept()

            with conn:

                conn.sendall(
                    b"first\nsecond\n"
                )

        worker = Thread(
            target=serve,
            daemon=True,
        )

        worker.start()

        adapter = TCPAdapter(
            AcquisitionConfig(
                1,
                "TCP",
                "127.0.0.1",
                port=port,
            )
        )

        try:

            adapter.open()

            lines = []

            for _ in range(20):

                line = adapter.read_line()

                if line is not None:

                    lines.append(line)

                if len(lines) == 2:

                    break

            assert lines == [
                b"first",
                b"second",
            ]

            with pytest.raises(EOFError):

                adapter.read_line()

        finally:

            adapter.close()
            worker.join(3)


# ============================================================
# SIMULATED SERIAL COMMUNICATION
# ============================================================

def test_mock_serial(monkeypatch):
    """Verify serial communication without physical hardware."""

    class FakeSerial:

        def __init__(self, **kwargs):

            self.in_waiting = 2
            self.closed = False

        def read(self, n):

            return b"x\n"

        def close(self):

            self.closed = True

    monkeypatch.setitem(
        sys.modules,
        "serial",
        SimpleNamespace(
            Serial=FakeSerial
        ),
    )

    adapter = SerialAdapter(
        AcquisitionConfig(
            1,
            "Serial",
            "COM1",
        )
    )

    adapter.open()

    serial_obj = adapter._serial

    assert adapter.read_line() == b"x"

    adapter.close()

    assert serial_obj.closed


# ============================================================
# CSV EXPORT AND DATABASE BACKUP
# ============================================================

def test_export_and_backup(
    sensor_service_v050,
    tmp_path,
):
    """Verify CSV export and schema version 5 backups."""

    service = sensor_service_v050

    service.add_manual_reading(
        SensorReading(
            1,
            "=formula",
            "voltage",
            3.3,
            "V",
        )
    )

    path = tmp_path / "readings.csv"

    exporter = SensorExportService(service)

    assert exporter.export_readings(path) == 1

    assert path.exists()

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:

        row = next(
            csv.DictReader(handle)
        )

        assert row["sensor_name"] == "'=formula"

    with pytest.raises(FileExistsError):

        exporter.export_readings(path)

    backup = service.database.backup_database(
        tmp_path / "backup.db"
    )

    assert backup.exists()
    assert backup.stat().st_size > 0

    conn = sqlite3.connect(backup)

    try:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        schema_version = conn.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        foreign_key_violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        assert integrity == "ok"

        assert (
            schema_version
            == CURRENT_SCHEMA_VERSION
        )

        assert foreign_key_violations == []

        assert conn.execute("""
            SELECT COUNT(*)
            FROM sensor_readings
        """).fetchone()[0] == 1

    finally:

        conn.close()


# ============================================================
# RESERVED ROS 2 INTEGRATION
# ============================================================

def test_ros2_reserved(sensor_service_v050):
    """Verify ROS 2 remains reserved for future integration."""

    result = sensor_service_v050.acquire(
        AcquisitionConfig(
            1,
            "ROS2",
            "test_topic",
        )
    )

    assert result.status == AcquisitionStatus.FAILED

    assert "future version" in result.error_message


