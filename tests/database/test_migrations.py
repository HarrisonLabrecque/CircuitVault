"""
CircuitVault v0.5.0 - Database Migration Tests
File: tests/database/test_migrations.py

Tests:
    - Inventory schema preservation
    - Device discovery schema preservation
    - Sensor schema version 4
    - Migration from schema versions 3 and 4 to 5
    - Existing record preservation
    - Legacy sensor reading preservation
    - Reinitialization safety
    - Migration rollback
    - Newer schema rejection

Runtime verification pending.
"""

import pytest

from database.database import DatabaseManager

from database.migrations import (
    CURRENT_SCHEMA_VERSION,
    MigrationManager,
    MigrationError,
)


# ============================================================
# INVENTORY SCHEMA
# ============================================================

def test_required_columns(database):
    """Verify inventory migration columns remain available."""

    with database.get_connection() as conn:

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(components)"
            )
        }

        expected_columns = {
            "unit_cost",
            "minimum_quantity",
            "supplier",
            "updated_at",
        }

        assert expected_columns <= columns

        assert conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'stock_transactions'
        """).fetchone() is not None


# ============================================================
# DEVICE DISCOVERY SCHEMA
# ============================================================

def test_discovery_columns(database):
    """Verify schema version 3 columns remain available."""

    with database.get_connection() as conn:

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(devices)"
            )
        }

    expected_columns = {
        "manufacturer",
        "model",
        "connection_type",
        "discovery_method",
        "service_name",
        "service_type",
        "port",
        "serial_port",
        "serial_number",
        "vendor_id",
        "product_id",
        "discovery_status",
        "first_discovered",
        "last_discovered",
        "updated_at",
        "notes",
    }

    assert expected_columns <= columns


def test_discovery_tables(database):
    """Verify discovery history tables remain available."""

    information = database.get_database_information()

    expected_tables = {
        "discovery_sessions",
        "discovery_records",
    }

    assert expected_tables <= set(information["tables"])


# ============================================================
# SENSOR SCHEMA VERSION 4
# ============================================================

def test_sensor_tables(database):
    """Verify the new sensor tables exist."""

    information = database.get_database_information()

    expected_tables = {
        "sensors",
        "sensor_readings",
        "acquisition_sessions",
    }

    assert expected_tables <= set(information["tables"])


def test_sensor_columns(database):
    """Verify sensor definition columns."""

    with database.get_connection() as conn:

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(sensors)"
            )
        }

    expected_columns = {
        "id",
        "device_id",
        "name",
        "metric",
        "unit",
        "description",
        "minimum_value",
        "maximum_value",
        "enabled",
        "created_at",
        "updated_at",
    }

    assert expected_columns <= columns


def test_sensor_reading_columns(database):
    """Verify expanded sensor reading columns."""

    with database.get_connection() as conn:

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(sensor_readings)"
            )
        }

    expected_columns = {
        "id",
        "device_id",
        "sensor_name",
        "metric",
        "value",
        "unit",
        "timestamp",
        "sensor_id",
        "acquisition_session_id",
        "source",
        "received_at",
    }

    assert expected_columns <= columns


def test_acquisition_session_columns(database):
    """Verify acquisition session columns."""

    with database.get_connection() as conn:

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(acquisition_sessions)"
            )
        }

    expected_columns = {
        "id",
        "device_id",
        "adapter_type",
        "endpoint",
        "sampling_interval",
        "status",
        "started_at",
        "completed_at",
        "readings_received",
        "readings_saved",
        "readings_rejected",
        "error_message",
    }

    assert expected_columns <= columns


# ============================================================
# RECORD PRESERVATION
# ============================================================

def test_reinitialization_preserves_records(
    database,
    repository,
    component,
):
    """Verify inventory records survive reinitialization."""

    original_quantity = component.quantity

    component_id = repository.add_component(component)

    database.initialize_database()

    stored_component = repository.get_component(
        component_id
    )

    assert stored_component is not None
    assert stored_component.quantity == original_quantity

    assert (
        database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


# ============================================================
# HISTORICAL DATABASE FIXTURE
# ============================================================

@pytest.fixture
def version_3_database(tmp_path):
    """Create a temporary database using schema version 3."""

    database = DatabaseManager(
        tmp_path / "version_3.db"
    )

    with database.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        database.create_base_tables(conn)
        database.create_base_indexes(conn)

        manager = MigrationManager(conn)

        for version in (1, 2, 3):

            manager.migrations[version]()
            manager.set_schema_version(version)

    assert database.get_schema_version() == 3

    return database


# ============================================================
# SCHEMA MIGRATION 3 TO 5
# ============================================================

def test_migration_from_version_3(version_3_database):
    """Verify migration from schema version 3 to the latest schema."""

    version_3_database.initialize_database()

    assert version_3_database.get_schema_version() == 5

    assert (
        version_3_database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )

    information = (
        version_3_database.get_database_information()
    )

    assert "sensors" in information["tables"]
    assert "acquisition_sessions" in information["tables"]

    assert version_3_database.check_database_integrity()

    assert (
        version_3_database.check_foreign_key_integrity()
        == []
    )


# ============================================================
# LEGACY SENSOR READING PRESERVATION
# ============================================================

def test_migration_preserves_sensor_readings(
    version_3_database,
):
    """Verify existing manual readings survive migration."""

    with version_3_database.get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO devices (
                name,
                device_type
            )
            VALUES (?, ?)
        """, (
            "Test Raspberry Pi",
            "Raspberry Pi",
        ))

        device_id = cursor.lastrowid

        cursor = conn.execute("""
            INSERT INTO sensor_readings (
                device_id,
                sensor_name,
                metric,
                value,
                unit
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            device_id,
            "Temperature Sensor",
            "temperature",
            23.5,
            "C",
        ))

        reading_id = cursor.lastrowid

    version_3_database.initialize_database()

    with version_3_database.get_connection() as conn:

        reading = conn.execute("""
            SELECT *
            FROM sensor_readings
            WHERE id = ?
        """, (reading_id,)).fetchone()

    assert reading is not None
    assert reading["device_id"] == device_id
    assert reading["sensor_name"] == "Temperature Sensor"
    assert reading["metric"] == "temperature"
    assert reading["value"] == pytest.approx(23.5)
    assert reading["unit"] == "C"
    assert reading["source"] == "Manual"
    assert reading["sensor_id"] is None
    assert reading["acquisition_session_id"] is None
    assert reading["received_at"] == reading["timestamp"]


# ============================================================
# MIGRATION IDEMPOTENCE
# ============================================================

def test_migration_idempotence(database):
    """Verify repeated migrations do not change the schema."""

    original_tables = (
        database.get_database_information()["tables"]
    )

    database.initialize_database()
    database.initialize_database()

    updated_tables = (
        database.get_database_information()["tables"]
    )

    assert original_tables == updated_tables

    assert (
        database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


# ============================================================
# MIGRATION STATUS
# ============================================================

def test_migration_status(database):
    """Verify migration status reports the latest schema."""

    status = database.get_migration_status()

    assert status["current_version"] == CURRENT_SCHEMA_VERSION
    assert status["target_version"] == CURRENT_SCHEMA_VERSION
    assert status["up_to_date"] is True
    assert status["pending_migrations"] == []


def test_pending_migration_status(version_3_database):
    """Verify migrations 4 and 5 are pending on older databases."""

    status = version_3_database.get_migration_status()

    assert status["current_version"] == 3
    assert status["target_version"] == CURRENT_SCHEMA_VERSION
    assert status["up_to_date"] is False
    assert status["pending_migrations"] == [4, 5]


# ============================================================
# MIGRATION ROLLBACK
# ============================================================

def test_migration_rollback(version_3_database):
    """Verify failed migrations do not leave partial changes."""

    with version_3_database.get_connection() as conn:

        manager = MigrationManager(conn)

        original_migration = manager.migrations[4]

        def failing_migration():

            original_migration()

            raise RuntimeError(
                "Simulated migration failure"
            )

        manager.migrations[4] = failing_migration

        with pytest.raises(MigrationError):

            manager.run_migrations()

        assert manager.get_schema_version() == 3

        assert not manager.table_exists("sensors")

        assert not manager.table_exists(
            "acquisition_sessions"
        )

        assert not manager.column_exists(
            "sensor_readings",
            "sensor_id",
        )

    version_3_database.initialize_database()

    assert (
        version_3_database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


# ============================================================
# NEWER SCHEMA REJECTION
# ============================================================

def test_newer_schema_rejected(database):
    """Prevent opening an unsupported future database schema."""

    with database.get_connection() as conn:

        conn.execute("PRAGMA user_version = 999")

    try:

        with pytest.raises(MigrationError):

            database.initialize_database()

        assert database.get_schema_version() == 999

    finally:

        with database.get_connection() as conn:

            conn.execute(
                f"PRAGMA user_version = "
                f"{CURRENT_SCHEMA_VERSION}"
            )


# ============================================================
# INVALID SCHEMA VERSION
# ============================================================

@pytest.mark.parametrize(
    "version",
    [
        -1,
        999,
        "4",
        4.5,
        None,
        True,
    ],
)
def test_invalid_schema_version(database, version):
    """Verify invalid schema versions are rejected."""

    with database.get_connection() as conn:

        manager = MigrationManager(conn)

        with pytest.raises(ValueError):

            manager.set_schema_version(version)


# ============================================================
# DATABASE INTEGRITY AFTER MIGRATION
# ============================================================

def test_integrity_after_migration(database):
    """Verify the latest schema maintains database integrity."""

    database.initialize_database()

    assert database.check_database_integrity() is True
    assert database.check_foreign_key_integrity() == []

    assert (
        database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


# ============================================================
# SCHEMA MIGRATION 4 TO 5
# ============================================================

@pytest.fixture
def version_4_database(version_3_database):
    """Construct a historical schema 4 database."""

    with version_3_database.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        manager = MigrationManager(conn)

        manager.migrations[4]()
        manager.set_schema_version(4)

    assert version_3_database.get_schema_version() == 4

    return version_3_database


def test_pending_migration_from_version_4(
    version_4_database,
):
    """Verify schema version 5 is pending."""

    status = version_4_database.get_migration_status()

    assert status["current_version"] == 4
    assert status["target_version"] == 5
    assert status["pending_migrations"] == [5]
    assert status["up_to_date"] is False


def test_migration_from_version_4(version_4_database):
    """Verify migration to schema 5 preserves sensor data."""

    with version_4_database.get_connection() as conn:

        device_id = conn.execute(
            "INSERT INTO devices (name, device_type) VALUES (?, ?)",
            ("Test Device", "Raspberry Pi"),
        ).lastrowid

        reading_id = conn.execute(
            "INSERT INTO sensor_readings "
            "(device_id, sensor_name, metric, value, unit) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                device_id,
                "Temperature Sensor",
                "temperature",
                23.5,
                "C",
            ),
        ).lastrowid

        original = dict(conn.execute(
            "SELECT * FROM sensor_readings WHERE id = ?",
            (reading_id,),
        ).fetchone())

    version_4_database.initialize_database()

    assert version_4_database.get_schema_version() == 5

    with version_4_database.get_connection() as conn:

        updated = dict(conn.execute(
            "SELECT * FROM sensor_readings WHERE id = ?",
            (reading_id,),
        ).fetchone())

    assert all(
        updated[key] == value
        for key, value in original.items()
    )

    assert version_4_database.check_database_integrity() is True
    assert version_4_database.check_foreign_key_integrity() == []


# ============================================================
# SCHEMA VERSION 5 MIGRATION ROLLBACK
# ============================================================

def test_migration_5_rollback(version_4_database):
    """Verify failed hardware monitoring migrations roll back."""

    with version_4_database.get_connection() as conn:

        manager = MigrationManager(conn)

        original_schema = conn.execute(
            "SELECT type, name, sql "
            "FROM sqlite_master "
            "ORDER BY type, name"
        ).fetchall()

        original_migration = manager.migrations[5]

        def failing_migration():

            original_migration()

            raise RuntimeError(
                "Simulated schema 5 migration failure"
            )

        manager.migrations[5] = failing_migration

        with pytest.raises(MigrationError):

            manager.run_migrations()

        assert manager.get_schema_version() == 4

        assert conn.execute(
            "SELECT type, name, sql "
            "FROM sqlite_master "
            "ORDER BY type, name"
        ).fetchall() == original_schema

    version_4_database.initialize_database()

    assert version_4_database.get_schema_version() == 5
    assert version_4_database.check_database_integrity() is True


