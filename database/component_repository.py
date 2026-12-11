"""
CircuitVault - Component Repository
Version: 0.2.0

Responsibilities:
    - Component CRUD operations
    - Advanced searching and filtering
    - Component sorting
    - Duplicate component detection
    - Low-stock detection
    - Inventory valuation
    - Stock additions and removals
    - Manual stock adjustments
    - Stock transaction history
    - Atomic inventory transactions
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Union

from database.database import DatabaseManager
from models.component import Component
from models.stock_transaction import (
    StockTransaction,
    TransactionType,
)


# ============================================================
# REPOSITORY EXCEPTIONS
# ============================================================

class ComponentNotFoundError(LookupError):
    """Raised when a component cannot be found."""


class DuplicateComponentError(ValueError):
    """Raised when a duplicate component is detected."""


# ============================================================
# COMPONENT REPOSITORY
# ============================================================

class ComponentRepository:
    """Manage component inventory database operations."""

    SORT_COLUMNS = {
        "id": "id",
        "name": "name COLLATE NOCASE",
        "category": "category COLLATE NOCASE",
        "manufacturer": "manufacturer COLLATE NOCASE",
        "part_number": "part_number COLLATE NOCASE",
        "quantity": "quantity",
        "minimum_quantity": "minimum_quantity",
        "unit_cost": "unit_cost",
        "supplier": "supplier COLLATE NOCASE",
        "storage_location": "storage_location COLLATE NOCASE",
        "total_value": "(quantity * unit_cost)",
        "created_at": "created_at",
        "updated_at": "updated_at",
    }

    def __init__(self, database: DatabaseManager):
        self.database = database

    # --------------------------------------------------------
    # Internal Helpers
    # --------------------------------------------------------

    @staticmethod
    def _normalize_component(
        component: Union[Component, dict]
    ) -> Component:
        """Convert component data into a validated model."""

        if isinstance(component, dict):
            component = Component.from_dict(component)

        if not isinstance(component, Component):
            raise TypeError(
                "Expected a Component object or dictionary."
            )

        component.normalize()
        component.validate()

        return component

    @staticmethod
    def _validate_component_id(component_id: int) -> None:
        """Validate a component identifier."""

        if type(component_id) is not int or component_id <= 0:
            raise ValueError(
                "Component ID must be a positive integer."
            )

    @staticmethod
    def _get_component_row(connection, component_id: int):
        """Retrieve a component using an existing connection."""

        row = connection.execute(
            """
            SELECT *
            FROM components
            WHERE id = ?
            """,
            (component_id,)
        ).fetchone()

        if row is None:
            raise ComponentNotFoundError(
                f"Component {component_id} was not found."
            )

        return row

    # --------------------------------------------------------
    # Create Component
    # --------------------------------------------------------

    def add_component(
        self,
        component: Union[Component, dict],
        allow_duplicate: bool = False
    ) -> int:
        """Insert a new component and return its ID."""

        component = self._normalize_component(component)

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            if not allow_duplicate:

                duplicate = self._find_duplicate(
                    connection,
                    component
                )

                if duplicate is not None:
                    raise DuplicateComponentError(
                        f"Duplicate component: {component.name}"
                    )

            cursor = connection.execute(
                """
                INSERT INTO components (
                    name,
                    category,
                    manufacturer,
                    part_number,
                    quantity,
                    storage_location,
                    datasheet,
                    notes,
                    unit_cost,
                    minimum_quantity,
                    supplier,
                    created_at,
                    updated_at
                )
                VALUES (
                    :name,
                    :category,
                    :manufacturer,
                    :part_number,
                    :quantity,
                    :storage_location,
                    :datasheet,
                    :notes,
                    :unit_cost,
                    :minimum_quantity,
                    :supplier,
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                )
                """,
                component.to_database_dict()
            )

            component_id = cursor.lastrowid

            # Record the initial stock quantity.

            if component.quantity > 0:

                transaction = StockTransaction.create_incoming(
                    component_id=component_id,
                    previous_quantity=0,
                    quantity=component.quantity,
                    reason="Initial inventory"
                )

                self._insert_transaction(
                    connection,
                    transaction
                )

        return component_id

    # --------------------------------------------------------
    # Retrieve Component
    # --------------------------------------------------------

    def get_component(
        self,
        component_id: int
    ) -> Optional[Component]:
        """Retrieve a component by its ID."""

        self._validate_component_id(component_id)

        with self.database.get_connection() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM components
                WHERE id = ?
                """,
                (component_id,)
            ).fetchone()

        if row is None:
            return None

        return Component.from_dict(row)

    def get_component_by_id(
        self,
        component_id: int
    ) -> Optional[Component]:
        """Alias for retrieving a component by ID."""

        return self.get_component(component_id)

    # --------------------------------------------------------
    # Retrieve All Components
    # --------------------------------------------------------

    def get_all_components(
        self,
        sort_by: str = "name",
        descending: bool = False
    ) -> list[Component]:
        """Retrieve all inventory components."""

        return self.filter_components(
            sort_by=sort_by,
            descending=descending
        )

    # --------------------------------------------------------
    # Update Component
    # --------------------------------------------------------

    def update_component(
        self,
        component_id: int,
        component: Union[Component, dict],
        allow_duplicate: bool = False
    ) -> bool:
        """Update an existing component."""

        self._validate_component_id(component_id)

        component = self._normalize_component(component)

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            existing = self._get_component_row(
                connection,
                component_id
            )

            if not allow_duplicate:

                duplicate = self._find_duplicate(
                    connection,
                    component,
                    exclude_id=component_id
                )

                if duplicate is not None:
                    raise DuplicateComponentError(
                        f"Duplicate component: {component.name}"
                    )

            parameters = component.to_database_dict()

            parameters["id"] = component_id

            connection.execute(
                """
                UPDATE components
                SET
                    name = :name,
                    category = :category,
                    manufacturer = :manufacturer,
                    part_number = :part_number,
                    quantity = :quantity,
                    storage_location = :storage_location,
                    datasheet = :datasheet,
                    notes = :notes,
                    unit_cost = :unit_cost,
                    minimum_quantity = :minimum_quantity,
                    supplier = :supplier,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
                """,
                parameters
            )

            previous_quantity = existing["quantity"]

            if previous_quantity != component.quantity:

                transaction = (
                    StockTransaction.create_adjustment(
                        component_id=component_id,
                        previous_quantity=previous_quantity,
                        new_quantity=component.quantity,
                        reason="Component information updated"
                    )
                )

                self._insert_transaction(
                    connection,
                    transaction
                )

        return True

    # --------------------------------------------------------
    # Delete Component
    # --------------------------------------------------------

    def delete_component(self, component_id: int) -> bool:
        """Delete a component from the inventory."""

        self._validate_component_id(component_id)

        with self.database.get_connection() as connection:

            cursor = connection.execute(
                """
                DELETE FROM components
                WHERE id = ?
                """,
                (component_id,)
            )

            deleted = cursor.rowcount > 0

        return deleted

    # --------------------------------------------------------
    # Search Components
    # --------------------------------------------------------

    def search_components(
        self,
        search_text: str
    ) -> list[Component]:
        """Search component information."""

        return self.filter_components(
            search_text=search_text
        )

    # --------------------------------------------------------
    # Advanced Filtering
    # --------------------------------------------------------

    def filter_components(
        self,
        search_text: str = "",
        category: Optional[str] = None,
        manufacturer: Optional[str] = None,
        supplier: Optional[str] = None,
        storage_location: Optional[str] = None,
        stock_status: Optional[str] = None,
        minimum_cost: Optional[float] = None,
        maximum_cost: Optional[float] = None,
        sort_by: str = "name",
        descending: bool = False
    ) -> list[Component]:
        """Retrieve components using advanced inventory filters."""

        query = """
            SELECT *
            FROM components
            WHERE 1 = 1
        """

        parameters = []

        # Search across component fields.

        if search_text.strip():

            search_value = search_text.strip()

            # Treat wildcard characters as literal text.

            search_value = (
                search_value
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )

            search_value = f"%{search_value}%"

            query += """
                AND (
                    name LIKE ? ESCAPE '\\'
                    OR category LIKE ? ESCAPE '\\'
                    OR manufacturer LIKE ? ESCAPE '\\'
                    OR part_number LIKE ? ESCAPE '\\'
                    OR supplier LIKE ? ESCAPE '\\'
                    OR storage_location LIKE ? ESCAPE '\\'
                    OR notes LIKE ? ESCAPE '\\'
                )
            """

            parameters.extend([search_value] * 7)

        # Exact text filters.

        text_filters = {
            "category": category,
            "manufacturer": manufacturer,
            "supplier": supplier,
            "storage_location": storage_location,
        }

        for column, value in text_filters.items():

            if value is not None and value.strip():

                query += f"""
                    AND {column} COLLATE NOCASE = ?
                """

                parameters.append(value.strip())

        # Stock status filtering.

        if stock_status:

            status = stock_status.strip().lower()

            if status == "in stock":

                query += """
                    AND quantity > 0
                    AND (
                        minimum_quantity = 0
                        OR quantity > minimum_quantity
                    )
                """

            elif status == "low stock":

                query += """
                    AND quantity > 0
                    AND minimum_quantity > 0
                    AND quantity <= minimum_quantity
                """

            elif status == "out of stock":

                query += """
                    AND quantity = 0
                """

            elif status != "all":

                raise ValueError(
                    f"Invalid stock status: {stock_status}"
                )

        # Cost filtering.

        minimum_cost = self._validate_cost_filter(
            minimum_cost
        )

        maximum_cost = self._validate_cost_filter(
            maximum_cost
        )

        if (
            minimum_cost is not None
            and maximum_cost is not None
            and minimum_cost > maximum_cost
        ):
            raise ValueError(
                "Minimum cost cannot exceed maximum cost."
            )

        if minimum_cost is not None:

            query += " AND unit_cost >= ?"

            parameters.append(minimum_cost)

        if maximum_cost is not None:

            query += " AND unit_cost <= ?"

            parameters.append(maximum_cost)

        # Sorting using approved column names only.

        if sort_by not in self.SORT_COLUMNS:

            raise ValueError(
                f"Invalid sorting column: {sort_by}"
            )

        sort_column = self.SORT_COLUMNS[sort_by]

        direction = "DESC" if descending else "ASC"

        query += f"""
            ORDER BY {sort_column} {direction}, id ASC
        """

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters
            ).fetchall()

        return [
            Component.from_dict(row)
            for row in rows
        ]

    @staticmethod
    def _validate_cost_filter(value):
        """Validate an optional inventory cost filter."""

        import math

        if value is None:
            return None

        if isinstance(value, bool):
            raise ValueError("Cost must be numeric.")

        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("Cost must be numeric.") from error

        if not math.isfinite(value) or value < 0:
            raise ValueError(
                "Cost must be finite and non-negative."
            )

        return value

    # --------------------------------------------------------
    # Duplicate Detection
    # --------------------------------------------------------

    @staticmethod
    def _find_duplicate(
        connection,
        component: Component,
        exclude_id: Optional[int] = None
    ):
        """Find a duplicate using an existing connection."""

        if component.part_number:

            query = """
                SELECT *
                FROM components
                WHERE part_number COLLATE NOCASE = ?
                AND COALESCE(manufacturer, '')
                    COLLATE NOCASE = ?
            """

            parameters = [
                component.part_number,
                component.manufacturer,
            ]

        else:

            query = """
                SELECT *
                FROM components
                WHERE name COLLATE NOCASE = ?
                AND category COLLATE NOCASE = ?
                AND COALESCE(manufacturer, '')
                    COLLATE NOCASE = ?
                AND COALESCE(part_number, '') = ''
            """

            parameters = [
                component.name,
                component.category,
                component.manufacturer,
            ]

        if exclude_id is not None:

            query += " AND id != ?"

            parameters.append(exclude_id)

        query += " ORDER BY id LIMIT 1"

        return connection.execute(
            query,
            parameters
        ).fetchone()

    def find_duplicate(
        self,
        component: Union[Component, dict],
        exclude_id: Optional[int] = None
    ) -> Optional[Component]:
        """Find an existing duplicate component."""

        component = self._normalize_component(component)

        with self.database.get_connection() as connection:

            row = self._find_duplicate(
                connection,
                component,
                exclude_id
            )

        if row is None:
            return None

        return Component.from_dict(row)

    def component_exists(
        self,
        component_id: int
    ) -> bool:
        """Check whether a component exists."""

        return self.get_component(component_id) is not None

    # --------------------------------------------------------
    # Low-Stock Components
    # --------------------------------------------------------

    def get_low_stock_components(self) -> list[Component]:
        """Retrieve components at or below their threshold."""

        with self.database.get_connection() as connection:

            rows = connection.execute("""
                SELECT *
                FROM components
                WHERE minimum_quantity > 0
                AND quantity <= minimum_quantity
                ORDER BY quantity ASC, name COLLATE NOCASE
            """).fetchall()

        return [
            Component.from_dict(row)
            for row in rows
        ]

    # --------------------------------------------------------
    # Out-of-Stock Components
    # --------------------------------------------------------

    def get_out_of_stock_components(self) -> list[Component]:
        """Retrieve components with zero inventory."""

        return self.filter_components(
            stock_status="Out of Stock"
        )

    # --------------------------------------------------------
    # Unique Inventory Values
    # --------------------------------------------------------

    def _get_unique_values(self, column: str) -> list[str]:
        """Retrieve unique values from an approved column."""

        allowed_columns = {
            "category",
            "manufacturer",
            "supplier",
            "storage_location",
        }

        if column not in allowed_columns:
            raise ValueError("Invalid inventory column.")

        with self.database.get_connection() as connection:

            rows = connection.execute(
                f"""
                SELECT DISTINCT
                    {column} COLLATE NOCASE AS value
                FROM components
                WHERE {column} IS NOT NULL
                AND TRIM({column}) != ''
                ORDER BY value COLLATE NOCASE
                """
            ).fetchall()

        return [row["value"] for row in rows]

    def get_categories(self) -> list[str]:
        """Retrieve all component categories."""

        return self._get_unique_values("category")

    def get_manufacturers(self) -> list[str]:
        """Retrieve all manufacturers."""

        return self._get_unique_values("manufacturer")

    def get_suppliers(self) -> list[str]:
        """Retrieve all suppliers."""

        return self._get_unique_values("supplier")

    def get_storage_locations(self) -> list[str]:
        """Retrieve all storage locations."""

        return self._get_unique_values("storage_location")

    # --------------------------------------------------------
    # Insert Stock Transaction
    # --------------------------------------------------------

    @staticmethod
    def _insert_transaction(
        connection,
        transaction: StockTransaction
    ) -> int:
        """Insert a transaction using an existing connection."""

        transaction.validate()

        cursor = connection.execute(
            """
            INSERT INTO stock_transactions (
                component_id,
                transaction_type,
                quantity_change,
                previous_quantity,
                new_quantity,
                reason,
                notes,
                timestamp
            )
            VALUES (
                :component_id,
                :transaction_type,
                :quantity_change,
                :previous_quantity,
                :new_quantity,
                :reason,
                :notes,
                :timestamp
            )
            """,
            transaction.to_database_dict()
        )

        return cursor.lastrowid

    # --------------------------------------------------------
    # Atomic Stock Modification
    # --------------------------------------------------------

    def _modify_stock(
        self,
        component_id: int,
        transaction_type: TransactionType,
        quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> StockTransaction:
        """Update stock and record its transaction atomically."""

        self._validate_component_id(component_id)

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            row = self._get_component_row(
                connection,
                component_id
            )

            previous_quantity = row["quantity"]

            if transaction_type == TransactionType.IN:

                transaction = StockTransaction.create_incoming(
                    component_id=component_id,
                    previous_quantity=previous_quantity,
                    quantity=quantity,
                    reason=reason,
                    notes=notes
                )

            elif transaction_type == TransactionType.OUT:

                transaction = StockTransaction.create_outgoing(
                    component_id=component_id,
                    previous_quantity=previous_quantity,
                    quantity=quantity,
                    reason=reason,
                    notes=notes
                )

            elif transaction_type == TransactionType.ADJUSTMENT:

                transaction = (
                    StockTransaction.create_adjustment(
                        component_id=component_id,
                        previous_quantity=previous_quantity,
                        new_quantity=quantity,
                        reason=reason,
                        notes=notes
                    )
                )

            else:

                raise ValueError(
                    "Invalid stock transaction type."
                )

            connection.execute(
                """
                UPDATE components
                SET
                    quantity = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    transaction.new_quantity,
                    component_id
                )
            )

            transaction.id = self._insert_transaction(
                connection,
                transaction
            )

        return transaction

    # --------------------------------------------------------
    # Add Stock
    # --------------------------------------------------------

    def add_stock(
        self,
        component_id: int,
        quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> StockTransaction:
        """Increase a component's inventory quantity."""

        return self._modify_stock(
            component_id=component_id,
            transaction_type=TransactionType.IN,
            quantity=quantity,
            reason=reason,
            notes=notes
        )

    # --------------------------------------------------------
    # Remove Stock
    # --------------------------------------------------------

    def remove_stock(
        self,
        component_id: int,
        quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> StockTransaction:
        """Decrease a component's inventory quantity."""

        return self._modify_stock(
            component_id=component_id,
            transaction_type=TransactionType.OUT,
            quantity=quantity,
            reason=reason,
            notes=notes
        )

    # --------------------------------------------------------
    # Adjust Stock
    # --------------------------------------------------------

    def adjust_stock(
        self,
        component_id: int,
        new_quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> StockTransaction:
        """Set a component's inventory to a specific quantity."""

        return self._modify_stock(
            component_id=component_id,
            transaction_type=TransactionType.ADJUSTMENT,
            quantity=new_quantity,
            reason=reason,
            notes=notes
        )

    # --------------------------------------------------------
    # Stock Transaction History
    # --------------------------------------------------------

    def get_stock_transactions(
        self,
        component_id: Optional[int] = None,
        transaction_type: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[StockTransaction]:
        """Retrieve inventory transaction history."""

        query = """
            SELECT *
            FROM stock_transactions
            WHERE 1 = 1
        """

        parameters = []

        if component_id is not None:

            self._validate_component_id(component_id)

            query += " AND component_id = ?"

            parameters.append(component_id)

        if transaction_type is not None:

            transaction_type = TransactionType(
                transaction_type.strip().upper()
            )

            query += " AND transaction_type = ?"

            parameters.append(transaction_type.value)

        query += """
            ORDER BY timestamp DESC, id DESC
        """

        if limit is not None:

            if type(limit) is not int or limit <= 0:

                raise ValueError(
                    "Limit must be a positive integer."
                )

            query += " LIMIT ?"

            parameters.append(limit)

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters
            ).fetchall()

        return [
            StockTransaction.from_dict(row)
            for row in rows
        ]

    # --------------------------------------------------------
    # Component Count
    # --------------------------------------------------------

    def get_component_count(self) -> int:
        """Return the number of component records."""

        with self.database.get_connection() as connection:

            result = connection.execute("""
                SELECT COUNT(*)
                FROM components
            """).fetchone()[0]

        return int(result)

    # --------------------------------------------------------
    # Total Inventory Quantity
    # --------------------------------------------------------

    def get_total_quantity(self) -> int:
        """Return the total quantity of all components."""

        with self.database.get_connection() as connection:

            result = connection.execute("""
                SELECT COALESCE(SUM(quantity), 0)
                FROM components
            """).fetchone()[0]

        return int(result)

    # --------------------------------------------------------
    # Inventory Valuation
    # --------------------------------------------------------

    def get_inventory_value(self) -> Decimal:
        """Calculate the estimated total inventory value."""

        with self.database.get_connection() as connection:

            rows = connection.execute("""
                SELECT quantity, unit_cost
                FROM components
            """).fetchall()

        total = sum(
            (
                Decimal(str(row["unit_cost"]))
                * Decimal(row["quantity"])
                for row in rows
            ),
            Decimal("0.00")
        )

        return total.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    # --------------------------------------------------------
    # Inventory Statistics
    # --------------------------------------------------------

    def get_inventory_statistics(self) -> dict:
        """Return advanced inventory statistics."""

        return self.database.get_inventory_statistics()