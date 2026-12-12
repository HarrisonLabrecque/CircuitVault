"""
CircuitVault - Inventory Service
Version: 0.2.0

Responsibilities:
    - Component inventory management
    - Component validation
    - Advanced searching and filtering
    - Duplicate component detection
    - Stock additions and removals
    - Manual stock adjustments
    - Low-stock notifications
    - Inventory valuation
    - Inventory summaries
    - Category and supplier statistics
    - Stock transaction history
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Union

from database.component_repository import (
    ComponentRepository,
    ComponentNotFoundError,
    DuplicateComponentError,
)

from models.component import Component
from models.stock_transaction import StockTransaction


# ============================================================
# SERVICE EXCEPTIONS
# ============================================================

class InventoryServiceError(RuntimeError):
    """Base exception for inventory service errors."""


class InsufficientStockError(InventoryServiceError):
    """Raised when insufficient inventory is available."""


# ============================================================
# INVENTORY SERVICE
# ============================================================

class InventoryService:
    """Provide business logic for component inventory management."""

    def __init__(self, repository: ComponentRepository):
        self.repository = repository

    # --------------------------------------------------------
    # Component Validation
    # --------------------------------------------------------

    @staticmethod
    def validate_component(
        component: Union[Component, dict]
    ) -> Component:
        """Normalize and validate component information."""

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
    def validate_quantity(
        quantity: int,
        allow_zero: bool = False
    ) -> None:
        """Validate an inventory quantity."""

        if type(quantity) is not int:
            raise ValueError(
                "Quantity must be an integer."
            )

        minimum = 0 if allow_zero else 1

        if quantity < minimum:

            if allow_zero:
                raise ValueError(
                    "Quantity cannot be negative."
                )

            raise ValueError(
                "Quantity must be greater than zero."
            )

    # --------------------------------------------------------
    # Create Component
    # --------------------------------------------------------

    def add_component(
        self,
        component: Union[Component, dict],
        allow_duplicate: bool = False
    ) -> int:
        """Validate and register a new inventory component."""

        component = self.validate_component(component)

        return self.repository.add_component(
            component,
            allow_duplicate=allow_duplicate
        )

    # --------------------------------------------------------
    # Retrieve Component
    # --------------------------------------------------------

    def get_component(
        self,
        component_id: int
    ) -> Component:
        """Retrieve a component or raise an exception."""

        component = self.repository.get_component(
            component_id
        )

        if component is None:

            raise ComponentNotFoundError(
                f"Component {component_id} was not found."
            )

        return component

    def get_all_components(
        self,
        sort_by: str = "name",
        descending: bool = False
    ) -> list[Component]:
        """Retrieve all inventory components."""

        return self.repository.get_all_components(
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
        """Validate and update an existing component."""

        component = self.validate_component(component)

        return self.repository.update_component(
            component_id,
            component,
            allow_duplicate=allow_duplicate
        )

    # --------------------------------------------------------
    # Delete Component
    # --------------------------------------------------------

    def delete_component(
        self,
        component_id: int
    ) -> bool:
        """Remove a component from the inventory."""

        return self.repository.delete_component(
            component_id
        )

    # --------------------------------------------------------
    # Search Components
    # --------------------------------------------------------

    def search_components(
        self,
        search_text: str
    ) -> list[Component]:
        """Search the component inventory."""

        if not isinstance(search_text, str):
            raise ValueError(
                "Search text must be a string."
            )

        return self.repository.search_components(
            search_text.strip()
        )

    # --------------------------------------------------------
    # Advanced Inventory Filtering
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
        """Apply advanced inventory filters."""

        return self.repository.filter_components(
            search_text=search_text,
            category=category,
            manufacturer=manufacturer,
            supplier=supplier,
            storage_location=storage_location,
            stock_status=stock_status,
            minimum_cost=minimum_cost,
            maximum_cost=maximum_cost,
            sort_by=sort_by,
            descending=descending
        )

    # --------------------------------------------------------
    # Duplicate Detection
    # --------------------------------------------------------

    def find_duplicate(
        self,
        component: Union[Component, dict],
        exclude_id: Optional[int] = None
    ) -> Optional[Component]:
        """Find a potential duplicate component."""

        component = self.validate_component(component)

        return self.repository.find_duplicate(
            component,
            exclude_id=exclude_id
        )

    def is_duplicate(
        self,
        component: Union[Component, dict],
        exclude_id: Optional[int] = None
    ) -> bool:
        """Determine whether a duplicate component exists."""

        return self.find_duplicate(
            component,
            exclude_id=exclude_id
        ) is not None

    # --------------------------------------------------------
    # Stock Availability
    # --------------------------------------------------------

    def has_available_stock(
        self,
        component_id: int,
        required_quantity: int
    ) -> bool:
        """Determine whether sufficient stock is available."""

        self.validate_quantity(required_quantity)

        component = self.get_component(component_id)

        return component.quantity >= required_quantity

    def get_available_quantity(
        self,
        component_id: int
    ) -> int:
        """Return the current recorded inventory quantity."""

        component = self.get_component(component_id)

        return component.quantity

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

        self.validate_quantity(quantity)

        return self.repository.add_stock(
            component_id=component_id,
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
        """Remove inventory stock without allowing negative stock."""

        self.validate_quantity(quantity)

        try:

            return self.repository.remove_stock(
                component_id=component_id,
                quantity=quantity,
                reason=reason,
                notes=notes
            )

        except ValueError as error:

            if str(error) == (
                "Insufficient stock for this transaction."
            ):

                raise InsufficientStockError(
                    f"Insufficient stock for component "
                    f"{component_id}."
                ) from error

            raise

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
        """Set inventory to a specific quantity."""

        self.validate_quantity(
            new_quantity,
            allow_zero=True
        )

        return self.repository.adjust_stock(
            component_id=component_id,
            new_quantity=new_quantity,
            reason=reason,
            notes=notes
        )

    # --------------------------------------------------------
    # Low-Stock Management
    # --------------------------------------------------------

    def get_low_stock_components(self) -> list[Component]:
        """Retrieve components at or below their threshold."""

        return self.repository.get_low_stock_components()

    def get_out_of_stock_components(self) -> list[Component]:
        """Retrieve components with zero inventory."""

        return self.repository.get_out_of_stock_components()

    def get_low_stock_count(self) -> int:
        """Return the number of low-stock components."""

        return len(self.get_low_stock_components())

    def get_out_of_stock_count(self) -> int:
        """Return the number of unavailable components."""

        return len(self.get_out_of_stock_components())

    # --------------------------------------------------------
    # Reorder Recommendations
    # --------------------------------------------------------

    def get_reorder_recommendations(self) -> list[dict]:
        """Calculate quantities needed to reach minimum stock."""

        recommendations = []

        for component in self.get_low_stock_components():

            required_quantity = component.stock_shortage

            if required_quantity <= 0:
                continue

            estimated_cost = (
                Decimal(str(component.unit_cost))
                * Decimal(required_quantity)
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

            recommendations.append({
                "component_id": component.id,
                "name": component.name,
                "part_number": component.part_number,
                "supplier": component.supplier,
                "current_quantity": component.quantity,
                "minimum_quantity": component.minimum_quantity,
                "recommended_quantity": required_quantity,
                "unit_cost": component.unit_cost,
                "estimated_cost": estimated_cost,
            })

        recommendations.sort(
            key=lambda item: (
                -item["recommended_quantity"],
                item["name"].casefold()
            )
        )

        return recommendations

    def get_total_reorder_cost(self) -> Decimal:
        """Calculate the estimated cost of replenishing stock."""

        return sum(
            (
                item["estimated_cost"]
                for item in self.get_reorder_recommendations()
            ),
            Decimal("0.00")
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

        return self.repository.get_stock_transactions(
            component_id=component_id,
            transaction_type=transaction_type,
            limit=limit
        )

    def get_recent_transactions(
        self,
        limit: int = 10
    ) -> list[StockTransaction]:
        """Retrieve the most recent inventory transactions."""

        return self.get_stock_transactions(
            limit=limit
        )

    # --------------------------------------------------------
    # Inventory Valuation
    # --------------------------------------------------------

    def get_inventory_value(self) -> Decimal:
        """Return the estimated total inventory value."""

        return self.repository.get_inventory_value()

    def get_component_value(
        self,
        component_id: int
    ) -> Decimal:
        """Calculate the value of an individual component record."""

        component = self.get_component(component_id)

        return component.total_value

    # --------------------------------------------------------
    # Inventory Counts
    # --------------------------------------------------------

    def get_component_count(self) -> int:
        """Return the number of component records."""

        return self.repository.get_component_count()

    def get_total_quantity(self) -> int:
        """Return the total number of individual inventory units."""

        return self.repository.get_total_quantity()

    # --------------------------------------------------------
    # Inventory Summary
    # --------------------------------------------------------

    def get_inventory_summary(self) -> dict:
        """Build a consistent inventory summary for the dashboard."""

        components = self.repository.get_all_components()

        total_components = len(components)

        total_quantity = sum(
            component.quantity
            for component in components
        )

        out_of_stock = sum(
            component.is_out_of_stock
            for component in components
        )

        low_stock = sum(
            component.is_low_stock
            for component in components
        )

        low_stock_available = sum(
            component.stock_status == "Low Stock"
            for component in components
        )

        healthy_stock = sum(
            component.stock_status == "In Stock"
            for component in components
        )

        inventory_value = sum(
            (
                Decimal(str(component.unit_cost))
                * Decimal(component.quantity)
                for component in components
            ),
            Decimal("0.00")
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        availability_percentage = (
            (
                (total_components - out_of_stock)
                / total_components
            ) * 100
            if total_components > 0
            else 0.0
        )

        return {
            "total_components": total_components,
            "total_quantity": total_quantity,
            "out_of_stock": out_of_stock,
            "low_stock_components": low_stock,
            "low_stock_available": low_stock_available,
            "healthy_stock": healthy_stock,
            "total_categories": len({
                component.category.casefold()
                for component in components
            }),
            "inventory_value": inventory_value,
            "availability_percentage": round(
                availability_percentage, 2
            ),
        }

    # --------------------------------------------------------
    # Inventory Grouping
    # --------------------------------------------------------

    def _group_inventory(
        self,
        field_name: str,
        fallback: str
    ) -> list[dict]:
        """Group inventory statistics by a supported model field."""

        allowed_fields = {
            "category",
            "manufacturer",
            "supplier",
            "storage_location",
        }

        if field_name not in allowed_fields:
            raise ValueError(
                "Unsupported inventory grouping field."
            )

        groups = {}

        for component in self.get_all_components():

            label = getattr(component, field_name)

            label = label.strip() or fallback

            key = label.casefold()

            if key not in groups:

                groups[key] = {
                    field_name: label,
                    "component_count": 0,
                    "total_quantity": 0,
                    "low_stock_count": 0,
                    "out_of_stock_count": 0,
                    "inventory_value": Decimal("0.00"),
                }

            group = groups[key]

            group["component_count"] += 1

            group["total_quantity"] += component.quantity

            group["low_stock_count"] += int(
                component.is_low_stock
            )

            group["out_of_stock_count"] += int(
                component.is_out_of_stock
            )

            group["inventory_value"] += (
                Decimal(str(component.unit_cost))
                * Decimal(component.quantity)
            )

        results = list(groups.values())

        for group in results:

            group["inventory_value"] = (
                group["inventory_value"].quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )
            )

        return sorted(
            results,
            key=lambda item: item[field_name].casefold()
        )

    # --------------------------------------------------------
    # Category Statistics
    # --------------------------------------------------------

    def get_category_statistics(self) -> list[dict]:
        """Calculate inventory statistics by category."""

        return self._group_inventory(
            "category",
            "Uncategorized"
        )

    # --------------------------------------------------------
    # Manufacturer Statistics
    # --------------------------------------------------------

    def get_manufacturer_statistics(self) -> list[dict]:
        """Calculate inventory statistics by manufacturer."""

        return self._group_inventory(
            "manufacturer",
            "Unknown Manufacturer"
        )

    # --------------------------------------------------------
    # Supplier Statistics
    # --------------------------------------------------------

    def get_supplier_statistics(self) -> list[dict]:
        """Calculate inventory statistics by supplier."""

        return self._group_inventory(
            "supplier",
            "Unknown Supplier"
        )

    # --------------------------------------------------------
    # Storage Location Statistics
    # --------------------------------------------------------

    def get_location_statistics(self) -> list[dict]:
        """Calculate inventory statistics by storage location."""

        return self._group_inventory(
            "storage_location",
            "Unassigned"
        )

    # --------------------------------------------------------
    # Filter Options
    # --------------------------------------------------------

    def get_filter_options(self) -> dict:
        """Return available inventory filtering options."""

        return {
            "categories": self.repository.get_categories(),

            "manufacturers": (
                self.repository.get_manufacturers()
            ),

            "suppliers": self.repository.get_suppliers(),

            "storage_locations": (
                self.repository.get_storage_locations()
            ),

            "stock_statuses": [
                "All",
                "In Stock",
                "Low Stock",
                "Out of Stock",
            ],

            "sort_columns": list(
                self.repository.SORT_COLUMNS.keys()
            ),
        }

    # --------------------------------------------------------
    # Dashboard Data
    # --------------------------------------------------------

    def get_dashboard_data(self) -> dict:
        """Collect inventory information for the dashboard."""

        return {
            "summary": self.get_inventory_summary(),

            "low_stock_components": [
                component.to_dict()
                for component in self.get_low_stock_components()
            ],

            "out_of_stock_components": [
                component.to_dict()
                for component in self.get_out_of_stock_components()
            ],

            "recent_transactions": [
                transaction.to_dict()
                for transaction in self.get_recent_transactions()
            ],

            "category_statistics": (
                self.get_category_statistics()
            ),

            "reorder_recommendations": (
                self.get_reorder_recommendations()
            ),
        }