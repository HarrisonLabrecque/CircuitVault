"""
CircuitVault - Database Migration Manager
Version: 0.2.0

Responsibilities:
    - Track database schema versions
    - Apply incremental schema migrations
    - Preserve existing database records
    - Add inventory management fields
    - Create stock transaction history
    - Prevent duplicate migrations
"""

import sqlite3
import logging


# ============================================================
# CONFIGURATION
# ============================================================

LOGGER = logging.getLogger(__name__)

CURRENT_SCHEMA_VERSION = 2


# ============================================================
# MIGRATION EXCEPTION
# ============================================================

class MigrationError(RuntimeError):
    """Raised when a database migration fails."""


# ============================================================
# MIGRATION MANAGER
# ============================================================

class MigrationManager:
    """Manage incremental SQLite database migrations."""

    def __init__(self, connection: sqlite3.Connection):

        self.connection = connection

        self.migrations = {
            1: self.migrate_to_version_1,
            2: self.migrate_to_version_2,
        }

    # --------------------------------------------------------
    # Schema Version
    # --------------------------------------------------------

    def get_schema_version(self) -> int:
        """Return the current database schema version."""

        result = self.connection.execute(
            "PRAGMA user_version"
        ).fetchone()

        return int(result[0])

    def set_schema_version(self, version: int) -> None:
        """Update the database schema version."""

        if type(version) is not int:
            raise ValueError(
                "Schema version must be an integer."
            )

        if not 0 <= version <= CURRENT_SCHEMA_VERSION:
            raise ValueError(
                f"Invalid schema version: {version}"
            )

        self.connection.execute(
            f"PRAGMA user_version = {version}"
        )

    # --------------------------------------------------------
    # Schema Inspection
    # --------------------------------------------------------

    def table_exists(self, table_name: str) -> bool:
        """Check whether a database table exists."""

        result = self.connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = ?
            """,
            (table_name,)
        ).fetchone()

        return result is not None

    def column_exists(
        self,
        table_name: str,
        column_name: str
    ) -> bool:
        """Check whether a column exists in a table."""

        columns = self.connection.execute(
            """
            SELECT name
            FROM pragma_table_info(?)
            """,
            (table_name,)
        ).fetchall()

        return any(
            column[0] == column_name
            for column in columns
        )

    # --------------------------------------------------------
    # Migration Execution
    # --------------------------------------------------------

    def run_migrations(self) -> int:
        """Apply all pending database migrations atomically."""

        current_version = self.get_schema_version()

        if current_version > CURRENT_SCHEMA_VERSION:

            raise MigrationError(
                "The database was created by a newer "
                "version of CircuitVault."
            )

        if current_version == CURRENT_SCHEMA_VERSION:

            LOGGER.info(
                "Database schema is already up to date."
            )

            return current_version

        LOGGER.info(
            "Migrating database from schema %s to %s.",
            current_version,
            CURRENT_SCHEMA_VERSION
        )

        try:

            self.connection.execute(
                "SAVEPOINT circuitvault_migration"
            )

            try:

                for version in range(
                    current_version + 1,
                    CURRENT_SCHEMA_VERSION + 1
                ):

                    migration = self.migrations.get(version)

                    if migration is None:

                        raise MigrationError(
                            f"Missing migration for schema {version}."
                        )

                    LOGGER.info(
                        "Applying migration %s.",
                        version
                    )

                    migration()

                    self.set_schema_version(version)

                self.connection.execute(
                    "RELEASE SAVEPOINT circuitvault_migration"
                )

            except Exception:

                self.connection.execute(
                    "ROLLBACK TO SAVEPOINT circuitvault_migration"
                )

                self.connection.execute(
                    "RELEASE SAVEPOINT circuitvault_migration"
                )

                raise

        except Exception as error:

            LOGGER.exception(
                "Database migration failed."
            )

            raise MigrationError(
                f"Unable to migrate database: {error}"
            ) from error

        LOGGER.info(
            "Database migration completed successfully."
        )

        return self.get_schema_version()

    # --------------------------------------------------------
    # Schema Version 1
    # CircuitVault v0.1.0
    # --------------------------------------------------------

    def migrate_to_version_1(self) -> None:
        """
        Recognize the existing v0.1.0 database schema.

        The DatabaseManager must initialize the original
        tables before this migration is executed.
        """

        required_tables = (
            "components",
            "devices",
            "projects",
            "project_components",
            "sensor_readings",
        )

        missing_tables = [
            table
            for table in required_tables
            if not self.table_exists(table)
        ]

        if missing_tables:

            raise MigrationError(
                "Missing required v0.1.0 tables: "
                + ", ".join(missing_tables)
            )

        LOGGER.info(
            "Existing v0.1.0 database schema verified."
        )

    # --------------------------------------------------------
    # Schema Version 2
    # CircuitVault v0.2.0
    # --------------------------------------------------------

    def migrate_to_version_2(self) -> None:
        """Add advanced inventory management functionality."""

        self.add_component_columns()

        self.create_stock_transactions_table()

        self.create_inventory_indexes()

        LOGGER.info(
            "Inventory schema migration completed."
        )

    # --------------------------------------------------------
    # Component Table Expansion
    # --------------------------------------------------------

    def add_component_columns(self) -> None:
        """Add new inventory fields to the components table."""

        if not self.table_exists("components"):

            raise MigrationError(
                "Components table does not exist."
            )

        columns = {

            "unit_cost": """
                REAL NOT NULL DEFAULT 0.0
                CHECK(unit_cost >= 0)
            """,

            "minimum_quantity": """
                INTEGER NOT NULL DEFAULT 0
                CHECK(minimum_quantity >= 0)
            """,

            "supplier": """
                TEXT
            """,

            "updated_at": """
                TEXT
            """,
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

                LOGGER.info(
                    "Added component column: %s",
                    column_name
                )

        # Initialize timestamps for existing records.

        self.connection.execute("""
            UPDATE components
            SET updated_at = COALESCE(
                created_at,
                CURRENT_TIMESTAMP
            )
            WHERE updated_at IS NULL
        """)

    # --------------------------------------------------------
    # Stock Transactions
    # --------------------------------------------------------

    def create_stock_transactions_table(self) -> None:
        """Create the inventory stock adjustment history."""

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS stock_transactions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                component_id INTEGER NOT NULL,

                transaction_type TEXT NOT NULL
                    CHECK(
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

                CHECK(
                    new_quantity =
                    previous_quantity + quantity_change
                ),

                CHECK(
                    (
                        transaction_type = 'IN'
                        AND quantity_change > 0
                    )
                    OR
                    (
                        transaction_type = 'OUT'
                        AND quantity_change < 0
                    )
                    OR
                    transaction_type = 'ADJUSTMENT'
                ),

                FOREIGN KEY (component_id)
                    REFERENCES components(id)
                    ON DELETE CASCADE

            )
        """)

    # --------------------------------------------------------
    # Inventory Indexes
    # --------------------------------------------------------

    def create_inventory_indexes(self) -> None:
        """Create indexes for inventory queries."""

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_components_quantity
            ON components(quantity)
        """)

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_components_supplier
            ON components(supplier)
        """)

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_components_part_number
            ON components(part_number)
        """)

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_stock_transactions_component
            ON stock_transactions(component_id)
        """)

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_stock_transactions_timestamp
            ON stock_transactions(timestamp)
        """)

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_stock_transactions_type
            ON stock_transactions(transaction_type)
        """)

    # --------------------------------------------------------
    # Migration Status
    # --------------------------------------------------------

    def get_migration_status(self) -> dict:
        """Return database migration information."""

        current_version = self.get_schema_version()

        return {
            "current_version": current_version,
            "target_version": CURRENT_SCHEMA_VERSION,
            "up_to_date": (
                current_version == CURRENT_SCHEMA_VERSION
            ),
            "pending_migrations": max(
                0,
                CURRENT_SCHEMA_VERSION - current_version
            ),
        }