"""
CircuitVault - CSV Service
Version: 0.2.0

Responsibilities:
    - Import component inventory from CSV files
    - Export component inventory to CSV files
    - Validate imported records
    - Preview CSV imports
    - Detect and handle duplicate components
    - Generate CSV templates
    - Export stock transaction history
    - Export low-stock components
    - Export reorder recommendations
    - Generate import result reports
"""

import csv
import logging
import sqlite3
import tempfile

from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum
from typing import Optional, Union

from models.component import Component
from services.inventory_service import InventoryService

from database.component_repository import (
    DuplicateComponentError,
)


# ============================================================
# CONFIGURATION
# ============================================================

LOGGER = logging.getLogger(__name__)

CSV_ENCODING = "utf-8-sig"

COMPONENT_FIELDS = (
    "name",
    "category",
    "manufacturer",
    "part_number",
    "quantity",
    "storage_location",
    "datasheet",
    "notes",
    "unit_cost",
    "minimum_quantity",
    "supplier",
)

REQUIRED_FIELDS = (
    "name",
    "category",
)

TRANSACTION_FIELDS = (
    "id",
    "component_id",
    "transaction_type",
    "quantity_change",
    "previous_quantity",
    "new_quantity",
    "reason",
    "notes",
    "timestamp",
)


# ============================================================
# CSV EXCEPTIONS
# ============================================================

class CSVServiceError(RuntimeError):
    """Base exception for CSV operations."""


class CSVImportError(CSVServiceError):
    """Raised when a CSV file cannot be imported."""


class CSVExportError(CSVServiceError):
    """Raised when a CSV file cannot be exported."""


# ============================================================
# DUPLICATE HANDLING
# ============================================================

class DuplicatePolicy(str, Enum):
    """Supported duplicate component policies."""

    SKIP = "skip"
    UPDATE = "update"
    MERGE = "merge"
    ALLOW = "allow"


# ============================================================
# IMPORT ROW
# ============================================================

@dataclass
class ImportRow:
    """Represent an individual CSV import record."""

    row_number: int

    component: Optional[Component] = None

    duplicate_id: Optional[int] = None

    duplicate_in_file: bool = False

    errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Return whether the imported record is valid."""

        return (
            self.component is not None
            and not self.errors
        )

    @property
    def is_duplicate(self) -> bool:
        """Return whether the record is a duplicate."""

        return (
            self.duplicate_id is not None
            or self.duplicate_in_file
        )


# ============================================================
# IMPORT PREVIEW
# ============================================================

@dataclass
class ImportPreview:
    """Represent the results of a CSV import preview."""

    file_path: str

    rows: list[ImportRow] = field(default_factory=list)

    @property
    def total_rows(self) -> int:
        return len(self.rows)

    @property
    def valid_rows(self) -> int:
        return sum(row.is_valid for row in self.rows)

    @property
    def invalid_rows(self) -> int:
        return self.total_rows - self.valid_rows

    @property
    def duplicate_rows(self) -> int:
        return sum(row.is_duplicate for row in self.rows)

    @property
    def new_rows(self) -> int:
        return sum(
            row.is_valid and not row.is_duplicate
            for row in self.rows
        )

    def to_dict(self) -> dict:
        """Return preview statistics."""

        return {
            "file_path": self.file_path,
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "invalid_rows": self.invalid_rows,
            "duplicate_rows": self.duplicate_rows,
            "new_rows": self.new_rows,
        }


# ============================================================
# IMPORT RESULT
# ============================================================

@dataclass
class ImportResult:
    """Represent the results of a completed CSV import."""

    file_path: str

    total_rows: int = 0

    imported: int = 0

    updated: int = 0

    merged: int = 0

    skipped: int = 0

    failed: int = 0

    errors: list[dict] = field(default_factory=list)

    @property
    def successful_rows(self) -> int:

        return (
            self.imported
            + self.updated
            + self.merged
        )

    @property
    def success(self) -> bool:

        return self.failed == 0

    def add_error(
        self,
        row_number: int,
        message: str
    ) -> None:
        """Record a failed import row."""

        self.errors.append({
            "row_number": row_number,
            "message": message,
        })

        self.failed += 1

    def to_dict(self) -> dict:
        """Return the complete import report."""

        return {
            "file_path": self.file_path,
            "total_rows": self.total_rows,
            "imported": self.imported,
            "updated": self.updated,
            "merged": self.merged,
            "skipped": self.skipped,
            "failed": self.failed,
            "successful_rows": self.successful_rows,
            "success": self.success,
            "errors": self.errors,
        }


# ============================================================
# CSV SERVICE
# ============================================================

class CSVService:
    """Manage CircuitVault CSV import and export operations."""

    def __init__(
        self,
        inventory_service: InventoryService
    ):

        self.inventory_service = inventory_service

    # --------------------------------------------------------
    # File Validation
    # --------------------------------------------------------

    @staticmethod
    def validate_import_path(
        file_path: Union[str, Path]
    ) -> Path:
        """Validate a CSV import file."""

        path = Path(file_path)

        if not path.exists():

            raise CSVImportError(
                f"CSV file does not exist: {path}"
            )

        if not path.is_file():

            raise CSVImportError(
                "The selected path is not a file."
            )

        if path.suffix.lower() != ".csv":

            raise CSVImportError(
                "The selected file must be a CSV file."
            )

        return path

    @staticmethod
    def validate_export_path(
        file_path: Union[str, Path]
    ) -> Path:
        """Validate and prepare a CSV export path."""

        path = Path(file_path)

        if path.suffix.lower() != ".csv":

            path = path.with_suffix(".csv")

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        return path

    # --------------------------------------------------------
    # Header Normalization
    # --------------------------------------------------------

    @staticmethod
    def normalize_header(header: str) -> str:
        """Normalize CSV column names."""

        return (
            header.strip()
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
        )

    # --------------------------------------------------------
    # Integer Parsing
    # --------------------------------------------------------

    @staticmethod
    def parse_integer(
        value,
        field_name: str,
        default: int = 0
    ) -> int:
        """Parse a non-negative integer from CSV data."""

        if value is None or str(value).strip() == "":

            return default

        try:

            result = int(str(value).strip())

        except (ValueError, TypeError) as error:

            raise ValueError(
                f"{field_name} must be an integer."
            ) from error

        if result < 0:

            raise ValueError(
                f"{field_name} cannot be negative."
            )

        return result

    # --------------------------------------------------------
    # Cost Parsing
    # --------------------------------------------------------

    @staticmethod
    def parse_cost(value) -> float:
        """Parse a finite, non-negative unit cost."""

        import math

        if value is None or str(value).strip() == "":

            return 0.0

        try:

            cost = float(str(value).strip())

        except (ValueError, TypeError, OverflowError) as error:

            raise ValueError(
                "Unit cost must be numeric."
            ) from error

        if not math.isfinite(cost) or cost < 0:

            raise ValueError(
                "Unit cost must be finite and non-negative."
            )

        return cost

    # --------------------------------------------------------
    # Component Parsing
    # --------------------------------------------------------

    def parse_component(self, row: dict) -> Component:
        """Convert a CSV record into a component model."""

        data = {}

        for key, value in row.items():

            if key is None:

                raise ValueError(
                    "Row contains more values than CSV headers."
                )

            normalized_key = self.normalize_header(key)

            data[normalized_key] = (
                value.strip()
                if isinstance(value, str)
                else value
            )

        return Component(
            name=data.get("name") or "",

            category=data.get("category") or "",

            manufacturer=data.get("manufacturer") or "",

            part_number=data.get("part_number") or "",

            quantity=self.parse_integer(
                data.get("quantity"),
                "Quantity"
            ),

            storage_location=(
                data.get("storage_location") or ""
            ),

            datasheet=data.get("datasheet") or "",

            notes=data.get("notes") or "",

            unit_cost=self.parse_cost(
                data.get("unit_cost")
            ),

            minimum_quantity=self.parse_integer(
                data.get("minimum_quantity"),
                "Minimum quantity"
            ),

            supplier=data.get("supplier") or "",
        )

    # --------------------------------------------------------
    # Duplicate Identity
    # --------------------------------------------------------

    @staticmethod
    def get_component_identity(
        component: Component
    ) -> tuple:
        """Generate an identity for duplicate detection."""

        if component.part_number:

            return (
                "part_number",
                component.manufacturer.casefold(),
                component.part_number.casefold(),
            )

        return (
            "name",
            component.name.casefold(),
            component.category.casefold(),
            component.manufacturer.casefold(),
        )

    # --------------------------------------------------------
    # Import Preview
    # --------------------------------------------------------

    def preview_import(
        self,
        file_path: Union[str, Path]
    ) -> ImportPreview:
        """Validate CSV records without modifying the database."""

        path = self.validate_import_path(file_path)

        preview = ImportPreview(
            file_path=str(path)
        )

        seen_components = set()

        try:

            with path.open(
                mode="r",
                encoding=CSV_ENCODING,
                newline=""
            ) as csv_file:

                reader = csv.DictReader(
                    csv_file,
                    strict=True
                )

                if not reader.fieldnames:

                    raise CSVImportError(
                        "The CSV file has no column headers."
                    )

                headers = [
                    self.normalize_header(header)
                    for header in reader.fieldnames
                ]

                if len(headers) != len(set(headers)):

                    raise CSVImportError(
                        "The CSV contains duplicate column headers."
                    )

                missing_fields = [
                    name
                    for name in REQUIRED_FIELDS
                    if name not in headers
                ]

                if missing_fields:

                    raise CSVImportError(
                        "Missing required CSV columns: "
                        + ", ".join(missing_fields)
                    )

                for row in reader:

                    row_number = reader.line_num

                    import_row = ImportRow(
                        row_number=row_number
                    )

                    try:

                        component = self.parse_component(row)

                        identity = self.get_component_identity(
                            component
                        )

                        duplicate = (
                            self.inventory_service.find_duplicate(
                                component
                            )
                        )

                        import_row.component = component

                        if duplicate is not None:

                            import_row.duplicate_id = duplicate.id

                        if identity in seen_components:

                            import_row.duplicate_in_file = True

                        seen_components.add(identity)

                    except (ValueError, TypeError) as error:

                        import_row.errors.append(
                            str(error)
                        )

                    preview.rows.append(import_row)

        except (
            OSError,
            UnicodeError,
            csv.Error,
            sqlite3.Error
        ) as error:

            raise CSVImportError(
                f"Unable to read CSV file: {error}"
            ) from error

        return preview

    # --------------------------------------------------------
    # Import Components
    # --------------------------------------------------------

    def import_components(
        self,
        file_path: Union[str, Path],
        duplicate_policy: Union[
            DuplicatePolicy, str
        ] = DuplicatePolicy.SKIP
    ) -> ImportResult:
        """Import validated components into the inventory."""

        try:

            duplicate_policy = DuplicatePolicy(
                duplicate_policy
            )

        except ValueError as error:

            raise CSVImportError(
                "Invalid duplicate handling policy."
            ) from error

        preview = self.preview_import(file_path)

        result = ImportResult(
            file_path=preview.file_path,
            total_rows=preview.total_rows
        )

        for row in preview.rows:

            if not row.is_valid:

                result.add_error(
                    row.row_number,
                    "; ".join(row.errors)
                )

                continue

            component = row.component

            try:

                # Recheck duplicates because earlier rows
                # may have inserted matching components.

                duplicate = (
                    self.inventory_service.find_duplicate(
                        component
                    )
                )

                if duplicate is None:

                    self.inventory_service.add_component(
                        component
                    )

                    result.imported += 1

                    continue

                if duplicate_policy == DuplicatePolicy.SKIP:

                    result.skipped += 1

                elif duplicate_policy == DuplicatePolicy.UPDATE:

                    self.inventory_service.update_component(
                        duplicate.id,
                        component,
                        allow_duplicate=True
                    )

                    result.updated += 1

                elif duplicate_policy == DuplicatePolicy.MERGE:

                    if component.quantity == 0:

                        result.skipped += 1

                        continue

                    self.inventory_service.add_stock(
                        component_id=duplicate.id,
                        quantity=component.quantity,
                        reason="CSV inventory import",
                        notes=Path(file_path).name
                    )

                    result.merged += 1

                elif duplicate_policy == DuplicatePolicy.ALLOW:

                    self.inventory_service.add_component(
                        component,
                        allow_duplicate=True
                    )

                    result.imported += 1

            except (
                ValueError,
                TypeError,
                LookupError,
                DuplicateComponentError,
                sqlite3.Error,
                OverflowError
            ) as error:

                result.add_error(
                    row.row_number,
                    str(error)
                )

        LOGGER.info(
            "CSV import completed: %s",
            result.to_dict()
        )

        return result

    # --------------------------------------------------------
    # Spreadsheet Formula Protection
    # --------------------------------------------------------

    @staticmethod
    def sanitize_csv_value(value):
        """Reduce spreadsheet formula injection risks."""

        if value is None:

            return ""

        if isinstance(value, str):

            stripped = value.lstrip()

            if (
                stripped.startswith(("=", "+", "-", "@"))
                or value.startswith(("\t", "\r", "\n"))
            ):

                return "'" + value

        return value

    # --------------------------------------------------------
    # Generic CSV Writer
    # --------------------------------------------------------

    def write_csv(
        self,
        file_path: Union[str, Path],
        fieldnames,
        rows,
        overwrite: bool = False
    ) -> int:
        """Write records to a CSV file safely."""

        temporary_path = None

        try:

            path = self.validate_export_path(file_path)

            if path.exists() and not overwrite:

                raise CSVExportError(
                    f"CSV file already exists: {path}"
                )

            row_count = 0

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding=CSV_ENCODING,
                newline="",
                suffix=".tmp",
                dir=path.parent,
                delete=False
            ) as csv_file:

                temporary_path = Path(csv_file.name)

                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=list(fieldnames),
                    extrasaction="ignore"
                )

                writer.writeheader()

                for row in rows:

                    sanitized_row = {
                        key: self.sanitize_csv_value(value)
                        for key, value in row.items()
                    }

                    writer.writerow(sanitized_row)

                    row_count += 1

            if overwrite:

                temporary_path.replace(path)

            else:

                # Exclusive creation prevents accidental
                # replacement of an existing export.

                import shutil

                with path.open("xb") as destination:

                    try:

                        with temporary_path.open("rb") as source:

                            shutil.copyfileobj(
                                source,
                                destination
                            )

                    except Exception:

                        destination.close()
                        path.unlink(missing_ok=True)

                        raise

            LOGGER.info(
                "Exported %s records to %s.",
                row_count,
                path
            )

            return row_count

        except (
            OSError,
            UnicodeError,
            csv.Error,
            ValueError,
            TypeError
        ) as error:

            raise CSVExportError(
                f"Unable to export CSV file: {error}"
            ) from error

        finally:

            if temporary_path is not None:

                temporary_path.unlink(missing_ok=True)

    # --------------------------------------------------------
    # Export Component Inventory
    # --------------------------------------------------------

    def export_components(
        self,
        file_path: Union[str, Path],
        components: Optional[list[Component]] = None,
        overwrite: bool = False
    ) -> int:
        """Export all or selected inventory components."""

        if components is None:

            components = (
                self.inventory_service.get_all_components()
            )

        rows = (
            component.to_database_dict()
            for component in components
        )

        return self.write_csv(
            file_path=file_path,
            fieldnames=COMPONENT_FIELDS,
            rows=rows,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Filtered Inventory
    # --------------------------------------------------------

    def export_filtered_components(
        self,
        file_path: Union[str, Path],
        overwrite: bool = False,
        **filters
    ) -> int:
        """Export components matching inventory filters."""

        components = (
            self.inventory_service.filter_components(
                **filters
            )
        )

        return self.export_components(
            file_path=file_path,
            components=components,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Low-Stock Components
    # --------------------------------------------------------

    def export_low_stock_components(
        self,
        file_path: Union[str, Path],
        overwrite: bool = False
    ) -> int:
        """Export components requiring stock attention."""

        components = (
            self.inventory_service.get_low_stock_components()
        )

        return self.export_components(
            file_path=file_path,
            components=components,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Out-of-Stock Components
    # --------------------------------------------------------

    def export_out_of_stock_components(
        self,
        file_path: Union[str, Path],
        overwrite: bool = False
    ) -> int:
        """Export components with no available inventory."""

        components = (
            self.inventory_service.get_out_of_stock_components()
        )

        return self.export_components(
            file_path=file_path,
            components=components,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Stock Transaction History
    # --------------------------------------------------------

    def export_stock_transactions(
        self,
        file_path: Union[str, Path],
        component_id: Optional[int] = None,
        transaction_type: Optional[str] = None,
        overwrite: bool = False
    ) -> int:
        """Export inventory transaction history."""

        transactions = (
            self.inventory_service.get_stock_transactions(
                component_id=component_id,
                transaction_type=transaction_type
            )
        )

        rows = (
            transaction.to_dict()
            for transaction in transactions
        )

        return self.write_csv(
            file_path=file_path,
            fieldnames=TRANSACTION_FIELDS,
            rows=rows,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Reorder Recommendations
    # --------------------------------------------------------

    def export_reorder_recommendations(
        self,
        file_path: Union[str, Path],
        overwrite: bool = False
    ) -> int:
        """Export recommended inventory replenishments."""

        recommendations = (
            self.inventory_service.get_reorder_recommendations()
        )

        fieldnames = (
            "component_id",
            "name",
            "part_number",
            "supplier",
            "current_quantity",
            "minimum_quantity",
            "recommended_quantity",
            "unit_cost",
            "estimated_cost",
        )

        return self.write_csv(
            file_path=file_path,
            fieldnames=fieldnames,
            rows=recommendations,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Category Statistics
    # --------------------------------------------------------

    def export_category_statistics(
        self,
        file_path: Union[str, Path],
        overwrite: bool = False
    ) -> int:
        """Export inventory statistics grouped by category."""

        statistics = (
            self.inventory_service.get_category_statistics()
        )

        fieldnames = (
            "category",
            "component_count",
            "total_quantity",
            "low_stock_count",
            "out_of_stock_count",
            "inventory_value",
        )

        return self.write_csv(
            file_path=file_path,
            fieldnames=fieldnames,
            rows=statistics,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Generate CSV Template
    # --------------------------------------------------------

    def generate_template(
        self,
        file_path: Union[str, Path],
        include_examples: bool = False,
        overwrite: bool = False
    ) -> int:
        """Generate a compatible inventory import template."""

        rows = []

        if include_examples:

            rows = [
                {
                    "name": "ESP32 DevKit",
                    "category": "Microcontrollers",
                    "manufacturer": "Espressif",
                    "part_number": "ESP32-WROOM-32",
                    "quantity": 10,
                    "storage_location": "Drawer A1",
                    "datasheet": "",
                    "notes": "Example microcontroller",
                    "unit_cost": 7.50,
                    "minimum_quantity": 5,
                    "supplier": "",
                },
                {
                    "name": "220 Ohm Resistor",
                    "category": "Passive Components",
                    "manufacturer": "",
                    "part_number": "",
                    "quantity": 100,
                    "storage_location": "Drawer B2",
                    "datasheet": "",
                    "notes": "Example resistor",
                    "unit_cost": 0.05,
                    "minimum_quantity": 20,
                    "supplier": "",
                },
                {
                    "name": "DHT22",
                    "category": "Sensors",
                    "manufacturer": "",
                    "part_number": "DHT22",
                    "quantity": 5,
                    "storage_location": "Drawer C1",
                    "datasheet": "",
                    "notes": "Temperature and humidity sensor",
                    "unit_cost": 4.50,
                    "minimum_quantity": 2,
                    "supplier": "",
                },
            ]

        return self.write_csv(
            file_path=file_path,
            fieldnames=COMPONENT_FIELDS,
            rows=rows,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Export Import Error Report
    # --------------------------------------------------------

    def export_import_errors(
        self,
        file_path: Union[str, Path],
        result: ImportResult,
        overwrite: bool = False
    ) -> int:
        """Export errors from a completed inventory import."""

        return self.write_csv(
            file_path=file_path,
            fieldnames=(
                "row_number",
                "message",
            ),
            rows=result.errors,
            overwrite=overwrite
        )

    # --------------------------------------------------------
    # Supported CSV Fields
    # --------------------------------------------------------

    @staticmethod
    def get_supported_fields() -> list[str]:
        """Return supported component CSV columns."""

        return list(COMPONENT_FIELDS)

    @staticmethod
    def get_required_fields() -> list[str]:
        """Return mandatory component CSV columns."""

        return list(REQUIRED_FIELDS)

    @staticmethod
    def get_duplicate_policies() -> list[str]:
        """Return supported duplicate handling policies."""

        return [
            policy.value
            for policy in DuplicatePolicy
        ]