"""
CircuitVault - Component Data Model
Version: 0.2.0

Responsibilities:
    - Represent electronic components
    - Validate component information
    - Calculate inventory valuation
    - Determine stock availability
    - Detect low-stock conditions
    - Convert database records into component objects
"""

from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional, Mapping, Any


# ============================================================
# COMPONENT MODEL
# ============================================================

@dataclass
class Component:
    """Represent an electronic inventory component."""

    # Required fields

    name: str
    category: str

    # Original inventory fields

    id: Optional[int] = None
    manufacturer: str = ""
    part_number: str = ""
    quantity: int = 0
    storage_location: str = ""
    datasheet: str = ""
    notes: str = ""
    created_at: Optional[str] = None

    # Version 0.2.0 inventory fields

    unit_cost: float = 0.0
    minimum_quantity: int = 0
    supplier: str = ""
    updated_at: Optional[str] = None

    # --------------------------------------------------------
    # Initialization
    # --------------------------------------------------------

    def __post_init__(self):
        """Normalize and validate component information."""

        self.normalize()
        self.validate()

    # --------------------------------------------------------
    # Normalization
    # --------------------------------------------------------

    def normalize(self) -> None:
        """Normalize component text fields."""

        text_fields = (
            "name",
            "category",
            "manufacturer",
            "part_number",
            "storage_location",
            "datasheet",
            "notes",
            "supplier",
        )

        for field_name in text_fields:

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
        """Validate all component fields."""

        if not self.name:
            raise ValueError(
                "Component name is required."
            )

        if not self.category:
            raise ValueError(
                "Component category is required."
            )

        if self.id is not None:

            if type(self.id) is not int or self.id <= 0:
                raise ValueError(
                    "Component ID must be a positive integer."
                )

        if type(self.quantity) is not int:
            raise ValueError(
                "Quantity must be an integer."
            )

        if self.quantity < 0:
            raise ValueError(
                "Quantity cannot be negative."
            )

        if type(self.minimum_quantity) is not int:
            raise ValueError(
                "Minimum quantity must be an integer."
            )

        if self.minimum_quantity < 0:
            raise ValueError(
                "Minimum quantity cannot be negative."
            )

        if isinstance(self.unit_cost, bool):
            raise ValueError(
                "Unit cost must be numeric."
            )

        try:

            cost = Decimal(str(self.unit_cost))

        except (InvalidOperation, ValueError, TypeError):

            raise ValueError(
                "Unit cost must be numeric."
            )

        if not cost.is_finite():
            raise ValueError(
                "Unit cost must be finite."
            )

        if cost < 0:
            raise ValueError(
                "Unit cost cannot be negative."
            )

        # SQLite REAL compatibility.

        try:
            normalized_cost = float(cost)
        except (OverflowError, ValueError):
            raise ValueError(
                "Unit cost is outside the supported range."
            )

        if normalized_cost == float("inf"):
            raise ValueError(
                "Unit cost is outside the supported range."
            )

        self.unit_cost = normalized_cost

    # --------------------------------------------------------
    # Inventory Valuation
    # --------------------------------------------------------

    @property
    def total_value(self) -> Decimal:
        """Calculate the total estimated component value."""

        cost = Decimal(str(self.unit_cost))

        quantity = Decimal(self.quantity)

        return (cost * quantity).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    # --------------------------------------------------------
    # Stock Availability
    # --------------------------------------------------------

    @property
    def is_in_stock(self) -> bool:
        """Return whether the component is available."""

        return self.quantity > 0

    @property
    def is_out_of_stock(self) -> bool:
        """Return whether the component is unavailable."""

        return self.quantity == 0

    @property
    def is_low_stock(self) -> bool:
        """Return whether the stock threshold has been reached."""

        return (
            self.minimum_quantity > 0
            and self.quantity <= self.minimum_quantity
        )

    # --------------------------------------------------------
    # Stock Status
    # --------------------------------------------------------

    @property
    def stock_status(self) -> str:
        """Return a human-readable inventory status."""

        if self.is_out_of_stock:
            return "Out of Stock"

        if self.is_low_stock:
            return "Low Stock"

        return "In Stock"

    # --------------------------------------------------------
    # Stock Shortage
    # --------------------------------------------------------

    @property
    def stock_shortage(self) -> int:
        """Return the quantity needed to reach minimum stock."""

        return max(
            0,
            self.minimum_quantity - self.quantity
        )

    # --------------------------------------------------------
    # Display Name
    # --------------------------------------------------------

    @property
    def display_name(self) -> str:
        """Return the component name with its part number."""

        if self.part_number:

            return (
                f"{self.name} ({self.part_number})"
            )

        return self.name

    # --------------------------------------------------------
    # Dictionary Conversion
    # --------------------------------------------------------

    def to_dict(self) -> dict:
        """Convert the component into a dictionary."""

        return asdict(self)

    # --------------------------------------------------------
    # Database Record Conversion
    # --------------------------------------------------------

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any]
    ) -> "Component":
        """Create a component from a dictionary or SQLite row."""

        data = dict(data)

        return cls(

            id=data.get("id"),

            name=data.get("name", ""),

            category=data.get("category", ""),

            manufacturer=data.get("manufacturer", ""),

            part_number=data.get("part_number", ""),

            quantity=data.get("quantity", 0),

            storage_location=data.get(
                "storage_location", ""
            ),

            datasheet=data.get("datasheet", ""),

            notes=data.get("notes", ""),

            created_at=data.get("created_at"),

            unit_cost=data.get("unit_cost", 0.0),

            minimum_quantity=data.get(
                "minimum_quantity", 0
            ),

            supplier=data.get("supplier", ""),

            updated_at=data.get("updated_at"),
        )

    # --------------------------------------------------------
    # Database Parameters
    # --------------------------------------------------------

    def to_database_dict(self) -> dict:
        """Return fields used by repository insert/update methods."""

        return {
            "name": self.name,
            "category": self.category,
            "manufacturer": self.manufacturer,
            "part_number": self.part_number,
            "quantity": self.quantity,
            "storage_location": self.storage_location,
            "datasheet": self.datasheet,
            "notes": self.notes,
            "unit_cost": self.unit_cost,
            "minimum_quantity": self.minimum_quantity,
            "supplier": self.supplier,
        }

    # --------------------------------------------------------
    # String Representation
    # --------------------------------------------------------

    def __str__(self) -> str:
        """Return a readable component description."""

        return (
            f"{self.display_name} | "
            f"Quantity: {self.quantity} | "
            f"Status: {self.stock_status}"
        )