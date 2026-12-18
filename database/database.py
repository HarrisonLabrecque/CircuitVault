"""
CircuitVault - Database Manager
Version: 0.5.0

Responsibilities:
    - Manage SQLite database connections
    - Initialize database tables
    - Execute schema migrations
    - Preserve existing inventory functionality
    - Provide inventory statistics
    - Provide device discovery statistics
    - Provide discovery session information
    - Perform database integrity checks
    - Support database backups
    - Support PyInstaller deployments
    - Provide live sensor and acquisition session statistics

Integration: requires the v0.5.0 migrations.py (schema 5).
Existing database APIs are preserved. Back up real databases before
upgrading. Full GUI and acquisition integration testing is pending.
"""

import os
import sys
import sqlite3
import logging

from pathlib import Path
from contextlib import contextmanager

from database.migrations import (
    MigrationManager,
    MigrationError,
    CURRENT_SCHEMA_VERSION,
)


LOGGER = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_FILENAME = "circuitvault.db"

DATABASE_TIMEOUT = 10

BUSY_TIMEOUT = 10000


# ============================================================
# DATABASE PATH
# ============================================================

def get_database_path() -> Path:
    """Return the persistent database path."""

    if getattr(sys, "frozen", False):

        local_app_data = os.environ.get("LOCALAPPDATA")

        directory = (
            Path(local_app_data) / "CircuitVault"
            if local_app_data
            else Path.home() / "CircuitVault"
        )

    else:

        directory = BASE_DIR / "data"

    return directory / DATABASE_FILENAME


DATABASE_PATH = get_database_path()


# ============================================================
# DATABASE MANAGER
# ============================================================

class DatabaseManager:
    """Manage CircuitVault database operations."""

    def __init__(self, database_path=None):

        self.database_path = (
            Path(database_path)
            if database_path is not None
            else DATABASE_PATH
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    # --------------------------------------------------------
    # Database Connection
    # --------------------------------------------------------

    @contextmanager
    def get_connection(self):
        """Open and manage a SQLite database connection."""

        connection = sqlite3.connect(
            str(self.database_path),
            timeout=DATABASE_TIMEOUT
        )

        try:

            connection.row_factory = sqlite3.Row

            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            connection.execute(
                f"PRAGMA busy_timeout = {BUSY_TIMEOUT}"
            )

            yield connection

            connection.commit()

        except Exception:

            connection.rollback()

            LOGGER.exception(
                "Database operation failed."
            )

            raise

        finally:

            connection.close()

    # --------------------------------------------------------
    # Database Initialization
    # --------------------------------------------------------

    def initialize_database(self) -> None:
        """Initialize tables and apply pending migrations."""

        LOGGER.info(
            "Initializing database: %s",
            self.database_path
        )

        with self.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            migration_manager = MigrationManager(
                connection
            )

            current_version = (
                migration_manager.get_schema_version()
            )

            if current_version > CURRENT_SCHEMA_VERSION:

                raise MigrationError(
                    "The database was created by a newer "
                    "version of CircuitVault."
                )

            self.create_base_tables(connection)

            self.create_base_indexes(connection)

            migration_manager.run_migrations()

        LOGGER.info(
            "Database initialized successfully. Schema: %s",
            self.get_schema_version()
        )

    # ========================================================
    # BASE TABLES
    # ========================================================

    def create_base_tables(
        self,
        connection: sqlite3.Connection
    ) -> None:
        """Create the original CircuitVault database tables."""

        self.create_components_table(connection)
        self.create_devices_table(connection)
        self.create_projects_table(connection)
        self.create_project_components_table(connection)
        self.create_sensor_readings_table(connection)

    # --------------------------------------------------------
    # Components Table
    # --------------------------------------------------------

    @staticmethod
    def create_components_table(
        connection: sqlite3.Connection
    ) -> None:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS components (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                category TEXT NOT NULL,

                manufacturer TEXT,

                part_number TEXT,

                quantity INTEGER NOT NULL DEFAULT 0
                    CHECK(quantity >= 0),

                storage_location TEXT,

                datasheet TEXT,

                notes TEXT,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    # --------------------------------------------------------
    # Devices Table
    # --------------------------------------------------------

    @staticmethod
    def create_devices_table(
        connection: sqlite3.Connection
    ) -> None:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                device_type TEXT NOT NULL,

                hostname TEXT,

                ip_address TEXT,

                mac_address TEXT,

                status TEXT NOT NULL DEFAULT 'Offline'
                    CHECK (
                        status IN (
                            'Online',
                            'Offline'
                        )
                    ),

                last_seen TEXT,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    # --------------------------------------------------------
    # Projects Table
    # --------------------------------------------------------

    @staticmethod
    def create_projects_table(
        connection: sqlite3.Connection
    ) -> None:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                description TEXT,

                status TEXT NOT NULL DEFAULT 'Active',

                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    # --------------------------------------------------------
    # Project Components Table
    # --------------------------------------------------------

    @staticmethod
    def create_project_components_table(
        connection: sqlite3.Connection
    ) -> None:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS project_components (
                project_id INTEGER NOT NULL,

                component_id INTEGER NOT NULL,

                quantity_used INTEGER NOT NULL DEFAULT 1
                    CHECK(quantity_used > 0),

                PRIMARY KEY (
                    project_id,
                    component_id
                ),

                FOREIGN KEY(project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE,

                FOREIGN KEY(component_id)
                    REFERENCES components(id)
                    ON DELETE CASCADE
            )
            """
        )

    # --------------------------------------------------------
    # Sensor Readings Table
    # --------------------------------------------------------

    @staticmethod
    def create_sensor_readings_table(
        connection: sqlite3.Connection
    ) -> None:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sensor_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                device_id INTEGER NOT NULL,

                sensor_name TEXT NOT NULL,

                metric TEXT NOT NULL,

                value REAL NOT NULL,

                unit TEXT,

                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(device_id)
                    REFERENCES devices(id)
                    ON DELETE CASCADE
            )
            """
        )

    # --------------------------------------------------------
    # Base Indexes
    # --------------------------------------------------------

    @staticmethod
    def create_base_indexes(
        connection: sqlite3.Connection
    ) -> None:

        indexes = (
            """
            CREATE INDEX IF NOT EXISTS
            idx_components_category
            ON components(category)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_status
            ON devices(status)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_sensor_readings_device
            ON sensor_readings(device_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_sensor_readings_timestamp
            ON sensor_readings(timestamp)
            """,
        )

        for statement in indexes:

            connection.execute(statement)

    # ========================================================
    # SCHEMA INFORMATION
    # ========================================================

    def get_schema_version(self) -> int:
        """Return the current database schema version."""

        with self.get_connection() as connection:

            row = connection.execute(
                "PRAGMA user_version"
            ).fetchone()

            return int(row[0])

    def get_migration_status(self) -> dict:
        """Return the current migration status."""

        with self.get_connection() as connection:

            manager = MigrationManager(connection)

            return manager.get_migration_status()

    # ========================================================
    # DASHBOARD STATISTICS
    # ========================================================

    def get_dashboard_statistics(self) -> dict:
        """Return application-wide dashboard statistics."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT

                    (
                        SELECT COUNT(*)
                        FROM components
                    ) AS total_components,

                    (
                        SELECT COUNT(*)
                        FROM devices
                    ) AS known_devices,

                    (
                        SELECT COUNT(*)
                        FROM devices
                        WHERE status = 'Online'
                    ) AS online_devices,

                    (
                        SELECT COUNT(*)
                        FROM sensor_readings
                    ) AS sensor_readings,

                    (
                        SELECT COUNT(*)
                        FROM projects
                    ) AS total_projects
                """
            ).fetchone()

            return dict(row)

    # ========================================================
    # INVENTORY STATISTICS
    # ========================================================

    def get_inventory_statistics(self) -> dict:
        """Return advanced inventory statistics."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT

                    COUNT(*) AS total_components,

                    COALESCE(
                        SUM(quantity),
                        0
                    ) AS total_quantity,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN quantity = 0
                                THEN 1
                                ELSE 0
                            END
                        ),
                        0
                    ) AS out_of_stock,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN minimum_quantity > 0
                                AND quantity <= minimum_quantity
                                THEN 1
                                ELSE 0
                            END
                        ),
                        0
                    ) AS low_stock_components,

                    COUNT(
                        DISTINCT category COLLATE NOCASE
                    ) AS total_categories,

                    ROUND(
                        COALESCE(
                            SUM(quantity * unit_cost),
                            0.0
                        ),
                        2
                    ) AS inventory_value

                FROM components
                """
            ).fetchone()

            return dict(row)

    def get_inventory_value(self) -> float:
        """Return the estimated total inventory value."""

        statistics = self.get_inventory_statistics()

        return float(
            statistics["inventory_value"]
        )

    def get_low_stock_components(self) -> list[dict]:
        """Return components at or below their threshold."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM components

                WHERE minimum_quantity > 0
                AND quantity <= minimum_quantity

                ORDER BY
                    quantity ASC,
                    name COLLATE NOCASE ASC
                """
            ).fetchall()

            return [dict(row) for row in rows]

    def get_out_of_stock_components(self) -> list[dict]:
        """Return components with zero available stock."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM components

                WHERE quantity = 0

                ORDER BY name COLLATE NOCASE ASC
                """
            ).fetchall()

            return [dict(row) for row in rows]

    def get_stock_transaction_count(self) -> int:
        """Return the total number of stock transactions."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT COUNT(*)
                FROM stock_transactions
                """
            ).fetchone()

            return int(row[0])

    # ========================================================
    # DEVICE STATISTICS - VERSION 0.3.0
    # ========================================================

    def get_device_statistics(self) -> dict:
        """Return registered device and discovery statistics."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT

                    COUNT(*) AS total_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN discovery_status = 'Online'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS online_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN discovery_status = 'Offline'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS offline_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN discovery_status = 'Unknown'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS unknown_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN connection_type = 'Network'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS network_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN connection_type = 'USB'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS usb_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN connection_type = 'Manual'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS manual_devices,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN first_discovered IS NOT NULL
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS discovered_devices

                FROM devices
                """
            ).fetchone()

            return dict(row)

    # --------------------------------------------------------
    # Device Type Statistics
    # --------------------------------------------------------

    def get_device_type_statistics(self) -> list[dict]:
        """Group registered devices by device type."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT

                    device_type,

                    COUNT(*) AS device_count,

                    SUM(
                        CASE
                            WHEN discovery_status = 'Online'
                            THEN 1 ELSE 0
                        END
                    ) AS online_count,

                    SUM(
                        CASE
                            WHEN discovery_status = 'Offline'
                            THEN 1 ELSE 0
                        END
                    ) AS offline_count,

                    SUM(
                        CASE
                            WHEN discovery_status = 'Unknown'
                            THEN 1 ELSE 0
                        END
                    ) AS unknown_count

                FROM devices

                GROUP BY device_type COLLATE NOCASE

                ORDER BY
                    device_count DESC,
                    device_type COLLATE NOCASE ASC
                """
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Connection Type Statistics
    # --------------------------------------------------------

    def get_connection_type_statistics(self) -> list[dict]:
        """Group devices by connection type."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT
                    connection_type,
                    COUNT(*) AS device_count

                FROM devices

                GROUP BY connection_type

                ORDER BY connection_type
                """
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Discovery Method Statistics
    # --------------------------------------------------------

    def get_discovery_method_statistics(self) -> list[dict]:
        """Group registered devices by discovery method."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT
                    discovery_method,
                    COUNT(*) AS device_count

                FROM devices

                GROUP BY discovery_method

                ORDER BY discovery_method
                """
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Devices by Discovery Status
    # --------------------------------------------------------

    def get_devices_by_status(
        self,
        status: str
    ) -> list[dict]:
        """Return devices matching a stored discovery status."""

        if not isinstance(status, str):

            raise ValueError(
                "Device status must be a string."
            )

        status = status.strip().title()

        if status not in (
            "Online",
            "Offline",
            "Unknown"
        ):

            raise ValueError(
                "Invalid device discovery status."
            )

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM devices

                WHERE discovery_status = ?

                ORDER BY name COLLATE NOCASE ASC
                """,
                (status,)
            ).fetchall()

            return [dict(row) for row in rows]

    def get_online_devices(self) -> list[dict]:
        """Return devices recorded as online."""

        return self.get_devices_by_status("Online")

    def get_offline_devices(self) -> list[dict]:
        """Return devices recorded as offline."""

        return self.get_devices_by_status("Offline")

    def get_unknown_devices(self) -> list[dict]:
        """Return devices with unknown discovery status."""

        return self.get_devices_by_status("Unknown")

    # ========================================================
    # DISCOVERY SESSION STATISTICS
    # ========================================================

    def get_discovery_statistics(self) -> dict:
        """Return historical discovery session statistics."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT

                    COUNT(*) AS total_sessions,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN status = 'Completed'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS completed_sessions,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN status = 'Failed'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS failed_sessions,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN status = 'Cancelled'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS cancelled_sessions,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN status = 'Running'
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ) AS running_sessions,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN status = 'Completed'
                                THEN devices_found
                                ELSE 0
                            END
                        ),
                        0
                    ) AS total_devices_found,

                    (
                        SELECT COUNT(*)
                        FROM discovery_records
                    ) AS total_discovery_records,

                    (
                        SELECT COUNT(*)
                        FROM discovery_records
                        WHERE registered_device_id IS NOT NULL
                    ) AS registered_discovery_records,

                    MAX(
                        CASE
                            WHEN status = 'Completed'
                            THEN completed_at
                        END
                    ) AS last_discovery_time

                FROM discovery_sessions
                """
            ).fetchone()

            return dict(row)

    # --------------------------------------------------------
    # Latest Discovery Session
    # --------------------------------------------------------

    def get_latest_discovery_session(self) -> dict | None:
        """Return the most recently started discovery session."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM discovery_sessions

                ORDER BY
                    started_at DESC,
                    id DESC

                LIMIT 1
                """
            ).fetchone()

            return dict(row) if row is not None else None

    # --------------------------------------------------------
    # Recent Discovery Sessions
    # --------------------------------------------------------

    def get_recent_discovery_sessions(
        self,
        limit: int = 10
    ) -> list[dict]:
        """Return recent discovery sessions."""

        self.validate_limit(limit)

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM discovery_sessions

                ORDER BY
                    started_at DESC,
                    id DESC

                LIMIT ?
                """,
                (limit,)
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Recent Discovery Records
    # --------------------------------------------------------

    def get_recent_discovery_records(
        self,
        limit: int = 25
    ) -> list[dict]:
        """Return recent device discovery observations."""

        self.validate_limit(limit)

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT

                    discovery_records.*,

                    discovery_sessions.discovery_type,

                    discovery_sessions.status
                        AS session_status

                FROM discovery_records

                INNER JOIN discovery_sessions

                    ON discovery_records.session_id =
                       discovery_sessions.id

                ORDER BY
                    discovery_records.discovered_at DESC,
                    discovery_records.id DESC

                LIMIT ?
                """,
                (limit,)
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Discovery Record Count
    # --------------------------------------------------------

    def get_discovery_record_count(self) -> int:
        """Return the number of discovery observations."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT COUNT(*)
                FROM discovery_records
                """
            ).fetchone()

            return int(row[0])

    # --------------------------------------------------------
    # Discovery Session Count
    # --------------------------------------------------------

    def get_discovery_session_count(self) -> int:
        """Return the number of discovery sessions."""

        with self.get_connection() as connection:

            row = connection.execute(
                """
                SELECT COUNT(*)
                FROM discovery_sessions
                """
            ).fetchone()

            return int(row[0])

    # --------------------------------------------------------
    # Recently Discovered Registered Devices
    # --------------------------------------------------------

    def get_recently_discovered_devices(
        self,
        limit: int = 10
    ) -> list[dict]:
        """Return recently observed registered devices."""

        self.validate_limit(limit)

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM devices

                WHERE last_discovered IS NOT NULL

                ORDER BY
                    last_discovered DESC,
                    id DESC

                LIMIT ?
                """,
                (limit,)
            ).fetchall()

            return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Network Dashboard Data
    # --------------------------------------------------------

    def get_network_dashboard_data(self) -> dict:
        """Collect discovery-related dashboard information."""

        return {
            "device_statistics":
                self.get_device_statistics(),

            "discovery_statistics":
                self.get_discovery_statistics(),

            "device_types":
                self.get_device_type_statistics(),

            "connection_types":
                self.get_connection_type_statistics(),

            "discovery_methods":
                self.get_discovery_method_statistics(),

            "latest_session":
                self.get_latest_discovery_session(),

            "recent_sessions":
                self.get_recent_discovery_sessions(10),

            "recent_records":
                self.get_recent_discovery_records(10),

            "recent_devices":
                self.get_recently_discovered_devices(10),
        }

    # ========================================================
    # DATABASE VALIDATION
    # ========================================================

    @staticmethod
    def validate_limit(limit: int) -> None:
        """Validate a positive query result limit."""

        if type(limit) is not int or limit <= 0:

            raise ValueError(
                "Query limit must be a positive integer."
            )

    def check_database_integrity(self) -> bool:
        """Check the structural integrity of the database."""

        with self.get_connection() as connection:

            rows = connection.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            results = [row[0] for row in rows]

            valid = results == ["ok"]

            if not valid:

                LOGGER.error(
                    "Database integrity check failed: %s",
                    results
                )

            return valid

    def check_foreign_key_integrity(self) -> list[dict]:
        """Return foreign key violations, if any."""

        with self.get_connection() as connection:

            rows = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            return [dict(row) for row in rows]

    # ========================================================
    # DATABASE BACKUP
    # ========================================================

    def backup_database(
        self,
        destination,
        overwrite: bool = False
    ) -> Path:
        """Create a consistent SQLite database backup."""

        destination = Path(destination)

        if not self.database_path.is_file():

            raise FileNotFoundError(
                "Source database does not exist."
            )

        if (
            destination.resolve()
            == self.database_path.resolve()
        ):

            raise ValueError(
                "Backup destination cannot be "
                "the source database."
            )

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if destination.exists() and not overwrite:

            raise FileExistsError(
                f"Backup already exists: {destination}"
            )

        import tempfile

        temporary_path = None

        try:

            with tempfile.NamedTemporaryFile(
                dir=destination.parent,
                suffix=".db",
                delete=False
            ) as temporary_file:

                temporary_path = Path(
                    temporary_file.name
                )

            with self.get_connection() as source:

                target = sqlite3.connect(
                    str(temporary_path)
                )

                try:

                    source.backup(target)

                    result = target.execute(
                        "PRAGMA integrity_check"
                    ).fetchall()

                    if result != [("ok",)]:

                        raise sqlite3.DatabaseError(
                            "Backup integrity check failed."
                        )

                finally:

                    target.close()

            if overwrite:

                temporary_path.replace(destination)

            else:

                # Publish without replacing an existing file.
                os.link(temporary_path, destination)

                temporary_path.unlink()

            LOGGER.info(
                "Database backup created: %s",
                destination
            )

            return destination

        finally:

            if temporary_path is not None:

                temporary_path.unlink(
                    missing_ok=True
                )

    # ========================================================
    # DATABASE INFORMATION
    # ========================================================

    def get_database_information(self) -> dict:
        """Return database metadata and schema information."""

        with self.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master

                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'

                ORDER BY name
                """
            ).fetchall()

            tables = [row["name"] for row in rows]

            schema_version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            journal_mode = connection.execute(
                "PRAGMA journal_mode"
            ).fetchone()[0]

            foreign_keys = connection.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]

        database_size = (
            self.database_path.stat().st_size
            if self.database_path.exists()
            else 0
        )

        return {
            "database_path":
                str(self.database_path),

            "database_exists":
                self.database_path.exists(),

            "database_size_bytes":
                database_size,

            "sqlite_version":
                sqlite3.sqlite_version,

            "schema_version":
                int(schema_version),

            "target_schema_version":
                CURRENT_SCHEMA_VERSION,

            "journal_mode":
                journal_mode,

            "foreign_keys_enabled":
                bool(foreign_keys),

            "table_count":
                len(tables),

            "tables":
                tables,
        }


    # ========================================================
    # LIVE SENSOR STATISTICS - VERSION 0.4.0
    # ========================================================

    def get_sensor_statistics(self) -> dict:
        """Return overall sensor and reading statistics."""
        with self.get_connection() as connection:
            sensors = connection.execute("""
                SELECT COUNT(*) AS total_sensors,
                       COALESCE(SUM(CASE WHEN enabled = 1 THEN 1 ELSE 0 END), 0)
                           AS enabled_sensors,
                       COALESCE(SUM(CASE WHEN enabled = 0 THEN 1 ELSE 0 END), 0)
                           AS disabled_sensors,
                       COUNT(DISTINCT device_id) AS sensor_devices
                FROM sensors
            """).fetchone()
            readings = connection.execute("""
                SELECT COUNT(*) AS total_readings,
                       COALESCE(SUM(CASE WHEN source = 'Manual' THEN 1 ELSE 0 END), 0)
                           AS manual_readings,
                       COALESCE(SUM(CASE WHEN source = 'Serial' THEN 1 ELSE 0 END), 0)
                           AS serial_readings,
                       COALESCE(SUM(CASE WHEN source = 'TCP' THEN 1 ELSE 0 END), 0)
                           AS network_readings,
                       COALESCE(SUM(CASE WHEN source = 'ROS2' THEN 1 ELSE 0 END), 0)
                           AS ros2_readings,
                       MAX(timestamp) AS last_reading_time
                FROM sensor_readings
            """).fetchone()
            return {**dict(sensors), **dict(readings)}

    def get_sensor_count(self) -> int:
        """Return the number of configured sensors."""
        with self.get_connection() as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM sensors"
            ).fetchone()[0])

    def get_enabled_sensor_count(self) -> int:
        """Return the number of enabled sensors."""
        with self.get_connection() as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM sensors WHERE enabled = 1"
            ).fetchone()[0])

    def get_sensor_reading_count(self) -> int:
        """Return the number of stored readings, including legacy readings."""
        with self.get_connection() as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM sensor_readings"
            ).fetchone()[0])

    def get_sensor_metric_statistics(self) -> list[dict]:
        """Summarize recorded measurements by metric and unit."""
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT metric, COALESCE(unit, '') AS unit,
                       COUNT(*) AS reading_count,
                       MIN(value) AS minimum_value,
                       MAX(value) AS maximum_value,
                       AVG(value) AS average_value
                FROM sensor_readings
                GROUP BY metric, COALESCE(unit, '')
                ORDER BY metric COLLATE NOCASE, unit
            """).fetchall()
            return [dict(row) for row in rows]

    def get_sensor_source_statistics(self) -> list[dict]:
        """Summarize readings by acquisition source."""
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT source, COUNT(*) AS reading_count,
                       COUNT(DISTINCT device_id) AS device_count
                FROM sensor_readings
                GROUP BY source
                ORDER BY source
            """).fetchall()
            return [dict(row) for row in rows]

    def get_recent_sensor_readings(self, limit: int = 100) -> list[dict]:
        """Return recent readings together with their registered device names."""
        self.validate_limit(limit)
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT readings.*, devices.name AS device_name
                FROM sensor_readings AS readings
                INNER JOIN devices ON devices.id = readings.device_id
                ORDER BY julianday(readings.timestamp) DESC, readings.id DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [dict(row) for row in rows]

    def get_device_sensors(self, device_id: int,
                           enabled_only: bool = False) -> list[dict]:
        """Return configured sensors belonging to a registered device."""
        if type(device_id) is not int or device_id <= 0:
            raise ValueError("Invalid device ID.")
        query = "SELECT * FROM sensors WHERE device_id = ?"
        if enabled_only:
            query += " AND enabled = 1"
        query += " ORDER BY name COLLATE NOCASE, metric, id"
        with self.get_connection() as connection:
            rows = connection.execute(query, (device_id,)).fetchall()
            return [dict(row) for row in rows]

    # ========================================================
    # ACQUISITION SESSION STATISTICS
    # ========================================================

    def get_acquisition_statistics(self) -> dict:
        """Return statistics for persisted acquisition sessions."""
        with self.get_connection() as connection:
            row = connection.execute("""
                SELECT COUNT(*) AS total_sessions,
                       COALESCE(SUM(CASE WHEN status = 'Running' THEN 1 ELSE 0 END), 0)
                           AS running_sessions,
                       COALESCE(SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END), 0)
                           AS completed_sessions,
                       COALESCE(SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END), 0)
                           AS cancelled_sessions,
                       COALESCE(SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 0)
                           AS failed_sessions,
                       COALESCE(SUM(readings_received), 0) AS total_readings_received,
                       COALESCE(SUM(readings_saved), 0) AS total_readings_saved,
                       COALESCE(SUM(readings_rejected), 0) AS total_readings_rejected,
                       MAX(started_at) AS last_acquisition_time
                FROM acquisition_sessions
            """).fetchone()
            return dict(row)

    def get_acquisition_session_count(self) -> int:
        """Return the number of persisted acquisition sessions."""
        with self.get_connection() as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM acquisition_sessions"
            ).fetchone()[0])

    def get_acquisition_adapter_statistics(self) -> list[dict]:
        """Summarize acquisition sessions by adapter type."""
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT adapter_type, COUNT(*) AS session_count,
                       COALESCE(SUM(readings_received), 0) AS readings_received,
                       COALESCE(SUM(readings_saved), 0) AS readings_saved,
                       COALESCE(SUM(readings_rejected), 0) AS readings_rejected
                FROM acquisition_sessions
                GROUP BY adapter_type
                ORDER BY adapter_type
            """).fetchall()
            return [dict(row) for row in rows]

    def get_recent_acquisition_sessions(self, limit: int = 10) -> list[dict]:
        """Return recent acquisition sessions and device names."""
        self.validate_limit(limit)
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT sessions.*, devices.name AS device_name
                FROM acquisition_sessions AS sessions
                INNER JOIN devices ON devices.id = sessions.device_id
                ORDER BY julianday(sessions.started_at) DESC, sessions.id DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [dict(row) for row in rows]

    def get_latest_acquisition_session(self) -> dict | None:
        """Return the most recent acquisition session, if any."""
        sessions = self.get_recent_acquisition_sessions(limit=1)
        return sessions[0] if sessions else None

    def get_running_acquisition_sessions(self) -> list[dict]:
        """Return sessions marked Running; this does not verify worker liveness."""
        with self.get_connection() as connection:
            rows = connection.execute("""
                SELECT sessions.*, devices.name AS device_name
                FROM acquisition_sessions AS sessions
                INNER JOIN devices ON devices.id = sessions.device_id
                WHERE sessions.status = 'Running'
                ORDER BY julianday(sessions.started_at) DESC, sessions.id DESC
            """).fetchall()
            return [dict(row) for row in rows]

    def get_sensor_dashboard_data(self) -> dict:
        """Collect sensor dashboard data for the UI."""
        return {
            "sensor_statistics": self.get_sensor_statistics(),
            "acquisition_statistics": self.get_acquisition_statistics(),
            "metric_statistics": self.get_sensor_metric_statistics(),
            "source_statistics": self.get_sensor_source_statistics(),
            "adapter_statistics": self.get_acquisition_adapter_statistics(),
            "recent_readings": self.get_recent_sensor_readings(limit=100),
            "recent_sessions": self.get_recent_acquisition_sessions(limit=10),
            "latest_session": self.get_latest_acquisition_session(),
            "running_sessions": self.get_running_acquisition_sessions(),
        }


# ============================================================
# DEVELOPMENT ENTRY POINT
# ============================================================

    def get_hardware_statistics(self):
        with self.get_connection() as conn:
            return dict(conn.execute("""
                SELECT (SELECT count(*) FROM monitoring_sessions) AS sessions,
                       (SELECT count(*) FROM hardware_snapshots) AS snapshots,
                       (SELECT captured FROM hardware_snapshots ORDER BY id DESC LIMIT 1) AS latest
            """).fetchone())


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s"
    )

    # Use a temporary database for standalone diagnostics.

    from tempfile import TemporaryDirectory
    from pprint import pprint

    with TemporaryDirectory() as directory:

        database = DatabaseManager(
            Path(directory) / "diagnostics.db"
        )

        database.initialize_database()

        print("\nDATABASE INFORMATION")
        pprint(database.get_database_information())

        print("\nINVENTORY STATISTICS")
        pprint(database.get_inventory_statistics())

        print("\nDEVICE STATISTICS")
        pprint(database.get_device_statistics())

        print("\nDISCOVERY STATISTICS")
        pprint(database.get_discovery_statistics())

        print("\nSENSOR STATISTICS")
        pprint(database.get_sensor_statistics())

        print("\nACQUISITION STATISTICS")
        pprint(database.get_acquisition_statistics())

        print("\nMIGRATION STATUS")
        pprint(database.get_migration_status())

        print("\nDATABASE INTEGRITY")
        print(database.check_database_integrity())

        print("\nFOREIGN KEY VIOLATIONS")
        pprint(database.check_foreign_key_integrity())