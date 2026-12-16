"""
CircuitVault v0.4.0 - Database Manager Tests
File: tests/database/test_database.py

Tests:
    - Database initialization
    - Schema version 4
    - Required database tables
    - Idempotent initialization
    - Database integrity
    - Foreign key integrity
    - Inventory statistics
    - Device statistics
    - Sensor statistics
    - Acquisition statistics
    - Database backups

Reconstructed using the existing DatabaseManager API.
Original test file unavailable. Runtime verification pending.
"""

import sqlite3

from database.database import DatabaseManager
from database.migrations import CURRENT_SCHEMA_VERSION


def test_schema(database):
    """Verify the current database schema version."""

    assert CURRENT_SCHEMA_VERSION == 4
    assert database.get_schema_version() == CURRENT_SCHEMA_VERSION


def test_database_exists(database):
    """Verify the database file exists."""

    assert database.database_path.exists()
    assert database.database_path.is_file()


def test_required_tables(database):
    """Verify all required application tables exist."""

    expected_tables = {
        "components",
        "devices",
        "projects",
        "project_components",
        "sensor_readings",
        "stock_transactions",
        "discovery_sessions",
        "discovery_records",
        "sensors",
        "acquisition_sessions",
    }

    information = database.get_database_information()

    assert expected_tables.issubset(
        set(information["tables"])
    )


def test_initialization_idempotent(database):
    """Verify repeated initialization is safe."""

    original_information = (
        database.get_database_information()
    )

    database.initialize_database()
    database.initialize_database()

    updated_information = (
        database.get_database_information()
    )

    assert database.get_schema_version() == CURRENT_SCHEMA_VERSION

    assert (
        original_information["tables"]
        == updated_information["tables"]
    )


def test_database_integrity(database):
    """Verify SQLite structural integrity."""

    assert database.check_database_integrity() is True


def test_foreign_key_integrity(database):
    """Verify there are no foreign key violations."""

    assert database.check_foreign_key_integrity() == []


def test_foreign_keys_enabled(database):
    """Verify foreign key enforcement."""

    with database.get_connection() as connection:

        result = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        assert result[0] == 1


def test_migration_status(database):
    """Verify all migrations have been applied."""

    status = database.get_migration_status()

    assert status["current_version"] == CURRENT_SCHEMA_VERSION
    assert status["target_version"] == CURRENT_SCHEMA_VERSION
    assert status["up_to_date"] is True
    assert status["pending_migrations"] == []


def test_inventory_statistics(database):
    """Verify inventory statistics remain available."""

    statistics = database.get_inventory_statistics()

    expected_keys = {
        "total_components",
        "total_quantity",
        "out_of_stock",
        "low_stock_components",
        "total_categories",
        "inventory_value",
    }

    assert expected_keys.issubset(statistics)
    assert statistics["total_components"] >= 0
    assert statistics["total_quantity"] >= 0
    assert statistics["inventory_value"] >= 0


def test_device_statistics(database):
    """Verify device discovery statistics remain available."""

    statistics = database.get_device_statistics()

    expected_keys = {
        "total_devices",
        "online_devices",
        "offline_devices",
        "unknown_devices",
        "network_devices",
        "usb_devices",
        "manual_devices",
        "discovered_devices",
    }

    assert expected_keys.issubset(statistics)

    assert statistics["total_devices"] == (
        statistics["online_devices"]
        + statistics["offline_devices"]
        + statistics["unknown_devices"]
    )


def test_discovery_statistics(database):
    """Verify discovery history statistics remain available."""

    statistics = database.get_discovery_statistics()

    expected_keys = {
        "total_sessions",
        "completed_sessions",
        "failed_sessions",
        "cancelled_sessions",
        "running_sessions",
        "total_devices_found",
        "total_discovery_records",
        "registered_discovery_records",
        "last_discovery_time",
    }

    assert expected_keys.issubset(statistics)


def test_sensor_statistics(database):
    """Verify sensor statistics introduced in v0.4.0."""

    statistics = database.get_sensor_statistics()

    expected_keys = {
        "total_sensors",
        "enabled_sensors",
        "disabled_sensors",
        "sensor_devices",
        "total_readings",
        "manual_readings",
        "serial_readings",
        "network_readings",
        "ros2_readings",
        "last_reading_time",
    }

    assert expected_keys.issubset(statistics)

    assert statistics["total_sensors"] == (
        statistics["enabled_sensors"]
        + statistics["disabled_sensors"]
    )

    assert statistics["total_readings"] >= 0


def test_acquisition_statistics(database):
    """Verify acquisition session statistics."""

    statistics = database.get_acquisition_statistics()

    expected_keys = {
        "total_sessions",
        "running_sessions",
        "completed_sessions",
        "cancelled_sessions",
        "failed_sessions",
        "total_readings_received",
        "total_readings_saved",
        "total_readings_rejected",
        "last_acquisition_time",
    }

    assert expected_keys.issubset(statistics)

    assert statistics["total_sessions"] == (
        statistics["running_sessions"]
        + statistics["completed_sessions"]
        + statistics["cancelled_sessions"]
        + statistics["failed_sessions"]
    )


def test_sensor_dashboard_data(database):
    """Verify sensor dashboard information."""

    data = database.get_sensor_dashboard_data()

    expected_keys = {
        "sensor_statistics",
        "acquisition_statistics",
        "metric_statistics",
        "source_statistics",
        "adapter_statistics",
        "recent_readings",
        "recent_sessions",
        "latest_session",
        "running_sessions",
    }

    assert expected_keys.issubset(data)


def test_database_information(database):
    """Verify database metadata."""

    information = database.get_database_information()

    assert information["database_exists"] is True
    assert information["schema_version"] == CURRENT_SCHEMA_VERSION

    assert (
        information["target_schema_version"]
        == CURRENT_SCHEMA_VERSION
    )

    assert information["foreign_keys_enabled"] is True
    assert information["database_size_bytes"] > 0
    assert information["table_count"] >= 10


def test_sensor_reading_columns(database):
    """Verify schema version 4 sensor reading columns."""

    with database.get_connection() as connection:

        rows = connection.execute(
            "PRAGMA table_info(sensor_readings)"
        ).fetchall()

        columns = {row["name"] for row in rows}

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

    assert expected_columns.issubset(columns)


def test_database_backup(database, tmp_path):
    """Verify database backup creation and integrity."""

    destination = tmp_path / "backup.db"

    result = database.backup_database(destination)

    assert result == destination
    assert destination.exists()
    assert destination.stat().st_size > 0

    connection = sqlite3.connect(destination)

    try:

        schema = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        assert schema == CURRENT_SCHEMA_VERSION
        assert integrity == "ok"

    finally:

        connection.close()


def test_fresh_database(tmp_path):
    """Verify initialization of a completely new database."""

    manager = DatabaseManager(
        tmp_path / "fresh_circuitvault.db"
    )

    manager.initialize_database()

    assert manager.get_schema_version() == CURRENT_SCHEMA_VERSION
    assert manager.check_database_integrity() is True
    assert manager.check_foreign_key_integrity() == []

    assert manager.get_sensor_count() == 0
    assert manager.get_sensor_reading_count() == 0
    assert manager.get_acquisition_session_count() == 0


# ============================================================
# NEXT SCRIPT: tests/database/test_migrations.py
# ============================================================