"""
CircuitVault - Stock Transaction Data Model
Version: 0.2.0

Responsibilities:
    - Represent inventory stock transactions
    - Track stock additions and removals
    - Support manual quantity adjustments
    - Validate transaction information
    - Calculate inventory quantity changes
    - Convert database records into transaction objects
"""

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Mapping, Any


# ============================================================
# TRANSACTION TYPES
# ============================================================

class TransactionType(str, Enum):
    """Supported inventory transaction types."""

    IN = "IN"
    OUT = "OUT"
    ADJUSTMENT = "ADJUSTMENT"


# ============================================================
# STOCK TRANSACTION MODEL
# ============================================================

@dataclass
class StockTransaction:
    """Represent an inventory stock transaction."""

    component_id: int
    transaction_type: TransactionType
    quantity_change: int
    previous_quantity: int
    new_quantity: int

    id: Optional[int] = None
    reason: str = ""
    notes: str = ""
    timestamp: Optional[str] = None

    # --------------------------------------------------------
    # Initialization
    # --------------------------------------------------------

    def __post_init__(self):
        """Normalize and validate transaction information."""

        self.normalize()
        self.validate()

        if self.timestamp is None:

            self.timestamp = datetime.now(
                timezone.utc
            ).strftime("%Y-%m-%d %H:%M:%S")

    # --------------------------------------------------------
    # Normalization
    # --------------------------------------------------------

    def normalize(self) -> None:
        """Normalize transaction fields."""

        if isinstance(self.transaction_type, str):

            try:

                self.transaction_type = TransactionType(
                    self.transaction_type.strip().upper()
                )

            except ValueError as error:

                raise ValueError(
                    "Invalid transaction type."
                ) from error

        for field_name in ("reason", "notes"):

            value = getattr(self, field_name)

            if value is None:
                value = ""

            if not isinstance(value, str):

                raise ValueError(
                    f"{field_name} must be a string."
                )

            setattr(
                self,
                field_name,
                value.strip()
            )

    # --------------------------------------------------------
    # Validation
    # --------------------------------------------------------

    def validate(self) -> None:
        """Validate all stock transaction fields."""

        if self.id is not None:

            if type(self.id) is not int or self.id <= 0:

                raise ValueError(
                    "Transaction ID must be a positive integer."
                )

        if (
            type(self.component_id) is not int
            or self.component_id <= 0
        ):

            raise ValueError(
                "Component ID must be a positive integer."
            )

        if not isinstance(
            self.transaction_type,
            TransactionType
        ):

            raise ValueError(
                "Invalid transaction type."
            )

        quantity_fields = (
            "quantity_change",
            "previous_quantity",
            "new_quantity",
        )

        for field_name in quantity_fields:

            value = getattr(self, field_name)

            if type(value) is not int:

                raise ValueError(
                    f"{field_name} must be an integer."
                )

        if self.quantity_change == 0:

            raise ValueError(
                "Quantity change cannot be zero."
            )

        if self.previous_quantity < 0:

            raise ValueError(
                "Previous quantity cannot be negative."
            )

        if self.new_quantity < 0:

            raise ValueError(
                "New quantity cannot be negative."
            )

        expected_quantity = (
            self.previous_quantity
            + self.quantity_change
        )

        if self.new_quantity != expected_quantity:

            raise ValueError(
                "New quantity does not match the "
                "calculated stock adjustment."
            )

        if (
            self.transaction_type == TransactionType.IN
            and self.quantity_change <= 0
        ):

            raise ValueError(
                "Incoming stock must have a positive "
                "quantity change."
            )

        if (
            self.transaction_type == TransactionType.OUT
            and self.quantity_change >= 0
        ):

            raise ValueError(
                "Outgoing stock must have a negative "
                "quantity change."
            )

        if self.timestamp is not None:

            if not isinstance(self.timestamp, str):

                raise ValueError(
                    "Timestamp must be a string."
                )

            try:

                datetime.fromisoformat(
                    self.timestamp.replace("Z", "+00:00")
                )

            except ValueError as error:

                raise ValueError(
                    "Invalid transaction timestamp."
                ) from error

    # --------------------------------------------------------
    # Transaction Properties
    # --------------------------------------------------------

    @property
    def is_incoming(self) -> bool:
        """Return whether the transaction increases stock."""

        return self.quantity_change > 0

    @property
    def is_outgoing(self) -> bool:
        """Return whether the transaction decreases stock."""

        return self.quantity_change < 0

    @property
    def is_adjustment(self) -> bool:
        """Return whether this is a manual adjustment."""

        return (
            self.transaction_type
            == TransactionType.ADJUSTMENT
        )

    @property
    def absolute_quantity(self) -> int:
        """Return the absolute quantity change."""

        return abs(self.quantity_change)

    @property
    def transaction_label(self) -> str:
        """Return a human-readable transaction type."""

        labels = {
            TransactionType.IN: "Stock Added",
            TransactionType.OUT: "Stock Removed",
            TransactionType.ADJUSTMENT: "Stock Adjustment",
        }

        return labels[self.transaction_type]

    @property
    def formatted_quantity_change(self) -> str:
        """Return a signed quantity change."""

        return f"{self.quantity_change:+d}"

    # --------------------------------------------------------
    # Incoming Stock Factory
    # --------------------------------------------------------

    @classmethod
    def create_incoming(
        cls,
        component_id: int,
        previous_quantity: int,
        quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> "StockTransaction":
        """Create an incoming stock transaction."""

        if type(quantity) is not int or quantity <= 0:

            raise ValueError(
                "Incoming quantity must be a positive integer."
            )

        if (
            type(previous_quantity) is not int
            or previous_quantity < 0
        ):

            raise ValueError(
                "Previous quantity must be a "
                "non-negative integer."
            )

        return cls(
            component_id=component_id,
            transaction_type=TransactionType.IN,
            quantity_change=quantity,
            previous_quantity=previous_quantity,
            new_quantity=previous_quantity + quantity,
            reason=reason,
            notes=notes,
        )

    # --------------------------------------------------------
    # Outgoing Stock Factory
    # --------------------------------------------------------

    @classmethod
    def create_outgoing(
        cls,
        component_id: int,
        previous_quantity: int,
        quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> "StockTransaction":
        """Create an outgoing stock transaction."""

        if type(quantity) is not int or quantity <= 0:

            raise ValueError(
                "Outgoing quantity must be a positive integer."
            )

        if (
            type(previous_quantity) is not int
            or previous_quantity < 0
        ):

            raise ValueError(
                "Previous quantity must be a "
                "non-negative integer."
            )

        if quantity > previous_quantity:

            raise ValueError(
                "Insufficient stock for this transaction."
            )

        return cls(
            component_id=component_id,
            transaction_type=TransactionType.OUT,
            quantity_change=-quantity,
            previous_quantity=previous_quantity,
            new_quantity=previous_quantity - quantity,
            reason=reason,
            notes=notes,
        )

    # --------------------------------------------------------
    # Manual Adjustment Factory
    # --------------------------------------------------------

    @classmethod
    def create_adjustment(
        cls,
        component_id: int,
        previous_quantity: int,
        new_quantity: int,
        reason: str = "",
        notes: str = ""
    ) -> "StockTransaction":
        """Create a manual inventory adjustment."""

        if (
            type(previous_quantity) is not int
            or previous_quantity < 0
        ):

            raise ValueError(
                "Previous quantity must be a "
                "non-negative integer."
            )

        if (
            type(new_quantity) is not int
            or new_quantity < 0
        ):

            raise ValueError(
                "New quantity must be a non-negative integer."
            )

        quantity_change = (
            new_quantity - previous_quantity
        )

        if quantity_change == 0:

            raise ValueError(
                "The stock quantity has not changed."
            )

        return cls(
            component_id=component_id,
            transaction_type=TransactionType.ADJUSTMENT,
            quantity_change=quantity_change,
            previous_quantity=previous_quantity,
            new_quantity=new_quantity,
            reason=reason,
            notes=notes,
        )

    # --------------------------------------------------------
    # Dictionary Conversion
    # --------------------------------------------------------

    def to_dict(self) -> dict:
        """Convert the transaction into a dictionary."""

        data = asdict(self)

        data["transaction_type"] = (
            self.transaction_type.value
        )

        return data

    # --------------------------------------------------------
    # Database Record Conversion
    # --------------------------------------------------------

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "StockTransaction":
        """Create a transaction from a dictionary or SQLite row."""

        data = dict(data)

        return cls(
            id=data.get("id"),

            component_id=data["component_id"],

            transaction_type=data["transaction_type"],

            quantity_change=data["quantity_change"],

            previous_quantity=data["previous_quantity"],

            new_quantity=data["new_quantity"],

            reason=data.get("reason", ""),

            notes=data.get("notes", ""),

            timestamp=data.get("timestamp"),
        )

    # --------------------------------------------------------
    # Database Parameters
    # --------------------------------------------------------

    def to_database_dict(self) -> dict:
        """Return fields used by database repositories."""

        return {
            "component_id": self.component_id,

            "transaction_type": self.transaction_type.value,

            "quantity_change": self.quantity_change,

            "previous_quantity": self.previous_quantity,

            "new_quantity": self.new_quantity,

            "reason": self.reason,

            "notes": self.notes,

            "timestamp": self.timestamp,
        }

    # --------------------------------------------------------
    # String Representation
    # --------------------------------------------------------

    def __str__(self) -> str:
        """Return a readable transaction description."""

        return (
            f"{self.transaction_label} | "
            f"Component: {self.component_id} | "
            f"Change: {self.formatted_quantity_change} | "
            f"Stock: {self.previous_quantity} "
            f"-> {self.new_quantity}"
        )