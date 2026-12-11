"""
CircuitVault - Database Manager
Version: 0.2.0

Responsibilities:
    - SQLite database connections
    - Database initialization
    - Automatic schema migrations
    - Transaction management
    - Component inventory storage
    - Registered device storage
    - Project storage
    - Sensor reading storage
    - Stock transaction storage
    - Dashboard statistics
    - Inventory valuation

Supports:
    - Development database storage
    - Persistent packaged application storage
    - Isolated test databases
    - Backward-compatible database upgrades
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


# ============================================================
# CONFIGURATION
# ============================================================

LOGGER = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent


# ============================================================
# DATABASE PATH
# ============================================================

def get_database_path() -> Path:
    """
    Return the appropriate SQLite database path.

    Development:
        CircuitVault/data/circuitvault.db

    Packaged application:
        %LOCALAPPDATA%/CircuitVault/circuitvault.db
    """

    if getattr(sys, "frozen", False):

        local_app_data = os.environ.get("LOCALAPPDATA")

        if local_app_data:
            database_dir = (
                Path(local_app_data) / "CircuitVault"
            )
        else:
            database_dir = Path.home() / "CircuitVault"

    else:
        database_dir = BASE_DIR / "data"

    return database_dir / "circuitvault.db"


DATABASE_PATH = get_database_path()


# ============================================================
# DATABASE MANAGER
# ============================================================

class DatabaseManager:
    """Manage the CircuitVault SQLite database."""

    def __init__(self, database_path=None):

        self.database_path = (
            Path(database_path)
            if database_path is not None
            else get_database_path()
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
        """Provide a SQLite connection with transaction handling."""

        connection = sqlite3.connect(
            self.database_path,
            timeout=10.0
        )

        try:

            connection.row_factory = sqlite3.Row

            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            connection.execute(
                "PRAGMA busy_timeout = 10000"
            )

            yield connection

            connection.commit()

        except Exception:

            connection.rollback()

            raise

        finally:

            connection.close()

    # --------------------------------------------------------
    # Database Initialization
    # --------------------------------------------------------

    def initialize_database(self) -> None:
        """
        Initialize the database and apply pending migrations.

        Existing database records are preserved.
        """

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

            self.create_components_table(connection)

            self.create_devices_table(connection)

            self.create_projects_table(connection)

            self.create_project_components_table(
                connection
            )

            self.create_sensor_readings_table(
                connection
            )

            self.create_database_indexes(connection)

            schema_version = (
                migration_manager.run_migrations()
            )

        LOGGER.info(
            "Database initialized successfully. "
            "Schema version: %s",
            schema_version
        )

    # --------------------------------------------------------
    # Components Table
    # --------------------------------------------------------

    @staticmethod
    def create_components_table(connection) -> None:
        """Create the original components table."""

        connection.execute("""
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
        """)

    # --------------------------------------------------------
    # Devices Table
    # --------------------------------------------------------

    @staticmethod
    def create_devices_table(connection) -> None:
        """Create the registered devices table."""

        connection.execute("""
            CREATE TABLE IF NOT EXISTS devices (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                device_type TEXT NOT NULL,

                hostname TEXT,

                ip_address TEXT,

                mac_address TEXT,

                status TEXT NOT NULL DEFAULT 'Offline'
                    CHECK(status IN ('Online', 'Offline')),

                last_seen TEXT,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            )
        """)

    # --------------------------------------------------------
    # Projects Table
    # --------------------------------------------------------

    @staticmethod
    def create_projects_table(connection) -> None:
        """Create the engineering projects table."""

        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                description TEXT,

                status TEXT DEFAULT 'Active',

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            )
        """)

    # --------------------------------------------------------
    # Project Components Table
    # --------------------------------------------------------

    @staticmethod
    def create_project_components_table(connection) -> None:
        """Create the project component assignment table."""

        connection.execute("""
            CREATE TABLE IF NOT EXISTS project_components (

                project_id INTEGER NOT NULL,

                component_id INTEGER NOT NULL,

                quantity_used INTEGER NOT NULL DEFAULT 1
                    CHECK(quantity_used > 0),

                PRIMARY KEY (project_id, component_id),

                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (component_id)
                    REFERENCES components(id)
                    ON DELETE CASCADE

            )
        """)

    # --------------------------------------------------------
    # Sensor Readings Table
    # --------------------------------------------------------

    @staticmethod
    def create_sensor_readings_table(connection) -> None:
        """Create the sensor readings table."""

        connection.execute("""
            CREATE TABLE IF NOT EXISTS sensor_readings (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                device_id INTEGER NOT NULL,

                sensor_name TEXT NOT NULL,

                metric TEXT NOT NULL,

                value REAL NOT NULL,

                unit TEXT,

                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (device_id)
                    REFERENCES devices(id)
                    ON DELETE CASCADE

            )
        """)

    # --------------------------------------------------------
    # Database Indexes
    # --------------------------------------------------------

    @staticmethod
    def create_database_indexes(connection) -> None:
        """Create indexes for the original database schema."""

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_components_category
            ON components(category)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_devices_status
            ON devices(status)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_sensor_readings_device_time
            ON sensor_readings(device_id, timestamp)
        """)

    # --------------------------------------------------------
    # Schema Version
    # --------------------------------------------------------

    def get_schema_version(self) -> int:
        """Return the current database schema version."""

        with self.get_connection() as connection:

            migration_manager = MigrationManager(
                connection
            )

            return migration_manager.get_schema_version()

    # --------------------------------------------------------
    # Migration Status
    # --------------------------------------------------------

    def get_migration_status(self) -> dict:
        """Return database migration information."""

        with self.get_connection() as connection:

            migration_manager = MigrationManager(
                connection
            )

            return migration_manager.get_migration_status()

    # --------------------------------------------------------
    # Dashboard Statistics
    # --------------------------------------------------------

    def get_dashboard_statistics(self) -> dict:
        """
        Return statistics for the dashboard.

        Preserves the original v0.1.0 dictionary structure.
        """

        with self.get_connection() as connection:

            total_components = connection.execute("""
                SELECT COUNT(*)
                FROM components
            """).fetchone()[0]

            known_devices = connection.execute("""
                SELECT COUNT(*)
                FROM devices
            """).fetchone()[0]

            online_devices = connection.execute("""
                SELECT COUNT(*)
                FROM devices
                WHERE status = ?
            """, ("Online",)).fetchone()[0]

            sensor_readings = connection.execute("""
                SELECT COUNT(*)
                FROM sensor_readings
            """).fetchone()[0]

        return {
            "total_components": total_components,
            "known_devices": known_devices,
            "online_devices": online_devices,
            "sensor_readings": sensor_readings,
        }

    # --------------------------------------------------------
    # Inventory Statistics
    # --------------------------------------------------------

    def get_inventory_statistics(self) -> dict:
        """Return advanced inventory statistics for v0.2.0."""

        with self.get_connection() as connection:

            statistics = connection.execute("""
                SELECT

                    COUNT(*) AS total_components,

                    COALESCE(
                        SUM(quantity), 0
                    ) AS total_quantity,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN quantity = 0
                                THEN 1
                                ELSE 0
                            END
                        ), 0
                    ) AS out_of_stock,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN minimum_quantity > 0
                                AND quantity <= minimum_quantity
                                THEN 1
                                ELSE 0
                            END
                        ), 0
                    ) AS low_stock_components,

                    COUNT(
                        DISTINCT category
                    ) AS total_categories,

                    COALESCE(
                        SUM(quantity * unit_cost), 0.0
                    ) AS inventory_value

                FROM components

            """).fetchone()

        return {
            "total_components": statistics[
                "total_components"
            ],

            "total_quantity": statistics[
                "total_quantity"
            ],

            "out_of_stock": statistics[
                "out_of_stock"
            ],

            "low_stock_components": statistics[
                "low_stock_components"
            ],

            "total_categories": statistics[
                "total_categories"
            ],

            "inventory_value": round(
                float(statistics["inventory_value"]),
                2
            ),
        }

    # --------------------------------------------------------
    # Inventory Valuation
    # --------------------------------------------------------

    def get_inventory_value(self) -> float:
        """Return the estimated total inventory value."""

        with self.get_connection() as connection:

            result = connection.execute("""
                SELECT COALESCE(
                    SUM(quantity * unit_cost),
                    0.0
                )
                FROM components
            """).fetchone()[0]

        return round(float(result), 2)

    # --------------------------------------------------------
    # Low Stock Components
    # --------------------------------------------------------

    def get_low_stock_components(self) -> list:
        """Return components at or below their stock threshold."""

        with self.get_connection() as connection:

            rows = connection.execute("""
                SELECT *
                FROM components

                WHERE minimum_quantity > 0
                AND quantity <= minimum_quantity

                ORDER BY
                    quantity ASC,
                    name COLLATE NOCASE ASC

            """).fetchall()

        return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Out-of-Stock Components
    # --------------------------------------------------------

    def get_out_of_stock_components(self) -> list:
        """Return components with no available stock."""

        with self.get_connection() as connection:

            rows = connection.execute("""
                SELECT *
                FROM components

                WHERE quantity = 0

                ORDER BY name COLLATE NOCASE ASC

            """).fetchall()

        return [dict(row) for row in rows]

    # --------------------------------------------------------
    # Stock Transaction Count
    # --------------------------------------------------------

    def get_stock_transaction_count(self) -> int:
        """Return the total number of stock transactions."""

        with self.get_connection() as connection:

            result = connection.execute("""
                SELECT COUNT(*)
                FROM stock_transactions
            """).fetchone()[0]

        return int(result)

    # --------------------------------------------------------
    # Database Integrity
    # --------------------------------------------------------

    def check_database_integrity(self) -> bool:
        """Check SQLite database integrity."""

        with self.get_connection() as connection:

            results = connection.execute(
                "PRAGMA integrity_check"
            ).fetchall()

        return (
            len(results) == 1
            and results[0][0] == "ok"
        )

    # --------------------------------------------------------
    # Foreign Key Integrity
    # --------------------------------------------------------

    def check_foreign_key_integrity(self) -> list:
        """Return any foreign key constraint violations."""

        with self.get_connection() as connection:

            violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        return [
            dict(violation)
            for violation in violations
        ]

    # --------------------------------------------------------
    # Database Information
    # --------------------------------------------------------

    def get_database_information(self) -> dict:
        """Return general database information."""

        with self.get_connection() as connection:

            tables = connection.execute("""
                SELECT name
                FROM sqlite_master

                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'

                ORDER BY name

            """).fetchall()

            sqlite_version = connection.execute(
                "SELECT sqlite_version()"
            ).fetchone()[0]

        database_size = (
            self.database_path.stat().st_size
            if self.database_path.exists()
            else 0
        )

        return {
            "database_path": str(self.database_path),

            "database_exists": self.database_path.exists(),

            "database_size_bytes": database_size,

            "sqlite_version": sqlite_version,

            "schema_version": self.get_schema_version(),

            "target_schema_version": CURRENT_SCHEMA_VERSION,

            "table_count": len(tables),

            "tables": [
                table["name"]
                for table in tables
            ],
        }


# ============================================================
# DIRECT EXECUTION
# ============================================================

if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s"
    )

    try:

        database = DatabaseManager()

        database.initialize_database()

        print(
            "\nCircuitVault database initialized successfully."
        )

        print("\nDatabase Information")
        print("-" * 50)

        for key, value in (
            database.get_database_information().items()
        ):
            print(f"{key}: {value}")

        print("\nDashboard Statistics")
        print("-" * 50)

        for key, value in (
            database.get_dashboard_statistics().items()
        ):
            print(f"{key}: {value}")

        print("\nInventory Statistics")
        print("-" * 50)

        for key, value in (
            database.get_inventory_statistics().items()
        ):
            print(f"{key}: {value}")

        print("\nMigration Status")
        print("-" * 50)

        for key, value in (
            database.get_migration_status().items()
        ):
            print(f"{key}: {value}")

        print("\nDatabase Integrity")
        print("-" * 50)

        print(
            "Integrity check:",
            database.check_database_integrity()
        )

        print(
            "Foreign key violations:",
            database.check_foreign_key_integrity()
        )

    except Exception as error:

        LOGGER.exception(
            "Database initialization failed: %s",
            error
        )

        sys.exit(1)