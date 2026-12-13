"""
CircuitVault - Database Schema Migrations
Version: 0.3.0
"""

import logging
import sqlite3


LOGGER = logging.getLogger(__name__)

CURRENT_SCHEMA_VERSION = 3


class MigrationError(RuntimeError):
    """Raised when a database migration fails."""


class MigrationManager:
    """Manage incremental SQLite schema migrations."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

        self.migrations = {
            1: self.migrate_to_version_1,
            2: self.migrate_to_version_2,
            3: self.migrate_to_version_3,
        }

    def get_schema_version(self) -> int:
        """Return the current database schema version."""

        row = self.connection.execute(
            "PRAGMA user_version"
        ).fetchone()

        return int(row[0])

    def set_schema_version(self, version: int) -> None:
        """Update the database schema version."""

        if type(version) is not int:
            raise ValueError("Schema version must be an integer.")

        if not 0 <= version <= CURRENT_SCHEMA_VERSION:
            raise ValueError("Invalid schema version.")

        self.connection.execute(
            f"PRAGMA user_version = {version}"
        )

    def table_exists(self, table_name: str) -> bool:
        """Determine whether a database table exists."""

        row = self.connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = ?
            """,
            (table_name,)
        ).fetchone()

        return row is not None

    def column_exists(
        self,
        table_name: str,
        column_name: str
    ) -> bool:
        """Determine whether a table contains a column."""

        row = self.connection.execute(
            """
            SELECT name
            FROM pragma_table_info(?)
            WHERE name = ?
            """,
            (table_name, column_name)
        ).fetchone()

        return row is not None

    def run_migrations(self) -> None:
        """Apply all pending database migrations."""

        current_version = self.get_schema_version()

        if current_version > CURRENT_SCHEMA_VERSION:
            raise MigrationError(
                "Database schema is newer than this "
                "version of CircuitVault."
            )

        if current_version == CURRENT_SCHEMA_VERSION:
            LOGGER.info("Database schema is up to date.")
            return

        self.connection.execute(
            "SAVEPOINT schema_migration"
        )

        try:
            for version in range(
                current_version + 1,
                CURRENT_SCHEMA_VERSION + 1
            ):
                LOGGER.info(
                    "Applying schema migration %s",
                    version
                )

                migration = self.migrations.get(version)

                if migration is None:
                    raise MigrationError(
                        f"Missing migration: {version}"
                    )

                migration()

                self.set_schema_version(version)

            self.connection.execute(
                "RELEASE SAVEPOINT schema_migration"
            )

            LOGGER.info(
                "Database upgraded to schema version %s",
                CURRENT_SCHEMA_VERSION
            )

        except Exception as error:

            self.connection.execute(
                "ROLLBACK TO SAVEPOINT schema_migration"
            )

            self.connection.execute(
                "RELEASE SAVEPOINT schema_migration"
            )

            LOGGER.exception("Database migration failed.")

            raise MigrationError(
                f"Unable to migrate database: {error}"
            ) from error

    # ========================================================
    # SCHEMA VERSION 1
    # ========================================================

    def migrate_to_version_1(self) -> None:
        """Validate the original CircuitVault database."""

        required_tables = (
            "components",
            "devices",
            "projects",
            "project_components",
            "sensor_readings",
        )

        for table_name in required_tables:

            if not self.table_exists(table_name):

                raise MigrationError(
                    f"Required table missing: {table_name}"
                )

    # ========================================================
    # SCHEMA VERSION 2
    # ========================================================

    def migrate_to_version_2(self) -> None:
        """Introduce advanced inventory management."""

        columns = {
            "unit_cost": (
                "REAL NOT NULL DEFAULT 0.0 "
                "CHECK(unit_cost >= 0)"
            ),

            "minimum_quantity": (
                "INTEGER NOT NULL DEFAULT 0 "
                "CHECK(minimum_quantity >= 0)"
            ),

            "supplier": "TEXT",

            "updated_at": "TEXT",
        }

        for column_name, definition in columns.items():

            if not self.column_exists(
                "components",
                column_name
            ):
                self.connection.execute(
                    f"""
                    ALTER TABLE components
                    ADD COLUMN {column_name} {definition}
                    """
                )

        if self.column_exists("components", "created_at"):
            self.connection.execute(
                """
                UPDATE components
                SET updated_at = COALESCE(
                    created_at,
                    CURRENT_TIMESTAMP
                )
                WHERE updated_at IS NULL
                """
            )
        else:
            self.connection.execute(
                """
                UPDATE components
                SET updated_at = CURRENT_TIMESTAMP
                WHERE updated_at IS NULL
                """
            )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS stock_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                component_id INTEGER NOT NULL,

                transaction_type TEXT NOT NULL
                    CHECK (
                        transaction_type IN (
                            'IN',
                            'OUT',
                            'ADJUSTMENT'
                        )
                    ),

                quantity_change INTEGER NOT NULL
                    CHECK(quantity_change != 0),

                previous_quantity INTEGER NOT NULL
                    CHECK(previous_quantity >= 0),

                new_quantity INTEGER NOT NULL
                    CHECK(new_quantity >= 0),

                reason TEXT,
                notes TEXT,

                timestamp TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(component_id)
                    REFERENCES components(id)
                    ON DELETE CASCADE,

                CHECK (
                    new_quantity =
                    previous_quantity + quantity_change
                ),

                CHECK (
                    (
                        transaction_type = 'IN'
                        AND quantity_change > 0
                    )
                    OR
                    (
                        transaction_type = 'OUT'
                        AND quantity_change < 0
                    )
                    OR transaction_type = 'ADJUSTMENT'
                )
            )
            """
        )

        indexes = (
            """
            CREATE INDEX IF NOT EXISTS
            idx_components_quantity
            ON components(quantity)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_components_supplier
            ON components(supplier)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_components_part_number
            ON components(part_number)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_stock_transactions_component
            ON stock_transactions(component_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_stock_transactions_timestamp
            ON stock_transactions(timestamp)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_stock_transactions_type
            ON stock_transactions(transaction_type)
            """,
        )

        for statement in indexes:
            self.connection.execute(statement)

    # ========================================================
    # SCHEMA VERSION 3
    # ========================================================

    def migrate_to_version_3(self) -> None:
        """Introduce device discovery and discovery history."""

        self.expand_devices_table()
        self.create_discovery_sessions_table()
        self.create_discovery_records_table()
        self.create_discovery_indexes()

    def expand_devices_table(self) -> None:
        """Add discovery-related device properties."""

        columns = {
            "manufacturer": "TEXT",

            "model": "TEXT",

            "connection_type": (
                "TEXT NOT NULL DEFAULT 'Manual' "
                "CHECK(connection_type IN "
                "('Manual', 'Network', 'USB'))"
            ),

            "discovery_method": (
                "TEXT NOT NULL DEFAULT 'Manual' "
                "CHECK(discovery_method IN "
                "('Manual', 'mDNS', 'Serial'))"
            ),

            "service_name": "TEXT",

            "service_type": "TEXT",

            "port": (
                "INTEGER CHECK(port BETWEEN 1 AND 65535)"
            ),

            "serial_port": "TEXT",

            "serial_number": "TEXT",

            "vendor_id": (
                "INTEGER CHECK(vendor_id BETWEEN 0 AND 65535)"
            ),

            "product_id": (
                "INTEGER CHECK(product_id BETWEEN 0 AND 65535)"
            ),

            "discovery_status": (
                "TEXT NOT NULL DEFAULT 'Unknown' "
                "CHECK(discovery_status IN "
                "('Online', 'Offline', 'Unknown'))"
            ),

            "first_discovered": "TEXT",

            "last_discovered": "TEXT",

            "updated_at": "TEXT",

            "notes": "TEXT",
        }

        for column_name, definition in columns.items():

            if not self.column_exists(
                "devices",
                column_name
            ):
                self.connection.execute(
                    f"""
                    ALTER TABLE devices
                    ADD COLUMN {column_name} {definition}
                    """
                )

        self.connection.execute(
            """
            UPDATE devices
            SET updated_at = CURRENT_TIMESTAMP
            WHERE updated_at IS NULL
            """
        )

    def create_discovery_sessions_table(self) -> None:
        """Store individual discovery sessions."""

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS discovery_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                discovery_type TEXT NOT NULL
                    CHECK (
                        discovery_type IN (
                            'Network',
                            'USB',
                            'Combined'
                        )
                    ),

                interface_name TEXT,

                started_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                completed_at TEXT,

                status TEXT NOT NULL DEFAULT 'Running'
                    CHECK (
                        status IN (
                            'Running',
                            'Completed',
                            'Cancelled',
                            'Failed'
                        )
                    ),

                devices_found INTEGER NOT NULL DEFAULT 0
                    CHECK(devices_found >= 0),

                error_message TEXT
            )
            """
        )

    def create_discovery_records_table(self) -> None:
        """Store devices observed during discovery sessions."""

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS discovery_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                session_id INTEGER NOT NULL,

                registered_device_id INTEGER,

                device_name TEXT NOT NULL,

                device_type TEXT NOT NULL DEFAULT 'Unknown',

                manufacturer TEXT,

                model TEXT,

                hostname TEXT,

                ip_address TEXT,

                mac_address TEXT,

                connection_type TEXT NOT NULL
                    CHECK (
                        connection_type IN (
                            'Network',
                            'USB'
                        )
                    ),

                discovery_method TEXT NOT NULL
                    CHECK (
                        discovery_method IN (
                            'mDNS',
                            'Serial'
                        )
                    ),

                service_name TEXT,

                service_type TEXT,

                port INTEGER
                    CHECK(port BETWEEN 1 AND 65535),

                serial_port TEXT,

                serial_number TEXT,

                vendor_id INTEGER
                    CHECK(vendor_id BETWEEN 0 AND 65535),

                product_id INTEGER
                    CHECK(product_id BETWEEN 0 AND 65535),

                classification_confidence REAL
                    NOT NULL DEFAULT 0.0
                    CHECK (
                        classification_confidence
                        BETWEEN 0.0 AND 1.0
                    ),

                discovered_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                metadata TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY(session_id)
                    REFERENCES discovery_sessions(id)
                    ON DELETE CASCADE,

                FOREIGN KEY(registered_device_id)
                    REFERENCES devices(id)
                    ON DELETE SET NULL
            )
            """
        )

    def create_discovery_indexes(self) -> None:
        """Create indexes for device discovery queries."""

        indexes = (
            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_hostname
            ON devices(hostname)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_ip_address
            ON devices(ip_address)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_connection_type
            ON devices(connection_type)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_discovery_status
            ON devices(discovery_status)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_serial_number
            ON devices(serial_number)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_devices_last_discovered
            ON devices(last_discovered)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_sessions_started
            ON discovery_sessions(started_at)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_sessions_status
            ON discovery_sessions(status)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_records_session
            ON discovery_records(session_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_records_device
            ON discovery_records(registered_device_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_records_timestamp
            ON discovery_records(discovered_at)
            """,

            """
            CREATE INDEX IF NOT EXISTS
            idx_discovery_records_ip
            ON discovery_records(ip_address)
            """,
        )

        for statement in indexes:
            self.connection.execute(statement)

    # ========================================================
    # MIGRATION STATUS
    # ========================================================

    def get_migration_status(self) -> dict:
        """Return information about database migrations."""

        current_version = self.get_schema_version()

        return {
            "current_version": current_version,

            "target_version": CURRENT_SCHEMA_VERSION,

            "up_to_date": (
                current_version == CURRENT_SCHEMA_VERSION
            ),

            "pending_migrations": list(
                range(
                    current_version + 1,
                    CURRENT_SCHEMA_VERSION + 1
                )
            ),
        }