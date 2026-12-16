"""
CircuitVault - Device Repository
Version: 0.3.0

Responsibilities:
    - Manage registered devices
    - Support device CRUD operations
    - Register discovered devices
    - Identify potential duplicate devices
    - Update device discovery information
    - Manage connectivity status
    - Search and filter registered devices
    - Retrieve device statistics
"""

import logging

from typing import Optional, Union, Mapping

from database.database import DatabaseManager

from models.device import (
    Device,
    DeviceType,
    DeviceStatus,
    ConnectionType,
    DiscoveryMethod,
    normalize_enum,
    utc_timestamp,
)

from models.discovered_device import DiscoveredDevice


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class DeviceRepositoryError(RuntimeError):
    """Base device repository exception."""


class DeviceNotFoundError(LookupError):
    """Raised when a registered device cannot be found."""


class DuplicateDeviceError(ValueError):
    """Raised when a potential duplicate device is detected."""


# ============================================================
# DEVICE REPOSITORY
# ============================================================

class DeviceRepository:
    """Manage registered devices in the SQLite database."""

    SORT_COLUMNS = {
        "id": "id",
        "name": "name COLLATE NOCASE",
        "device_type": "device_type COLLATE NOCASE",
        "manufacturer": "manufacturer COLLATE NOCASE",
        "model": "model COLLATE NOCASE",
        "hostname": "hostname COLLATE NOCASE",
        "ip_address": "ip_address",
        "connection_type": "connection_type",
        "discovery_method": "discovery_method",
        "discovery_status": "discovery_status",
        "status": "status",
        "last_seen": "last_seen",
        "first_discovered": "first_discovered",
        "last_discovered": "last_discovered",
        "created_at": "created_at",
        "updated_at": "updated_at",
    }

    DEVICE_COLUMNS = (
        "name",
        "device_type",
        "manufacturer",
        "model",
        "hostname",
        "ip_address",
        "mac_address",
        "status",
        "last_seen",
        "connection_type",
        "discovery_method",
        "discovery_status",
        "service_name",
        "service_type",
        "port",
        "serial_port",
        "serial_number",
        "vendor_id",
        "product_id",
        "first_discovered",
        "last_discovered",
        "updated_at",
        "notes",
    )

    def __init__(
        self,
        database: Optional[DatabaseManager] = None,
    ):

        self.database = (
            database
            if database is not None
            else DatabaseManager()
        )

    # ========================================================
    # VALIDATION
    # ========================================================

    @staticmethod
    def validate_device_id(device_id: int) -> None:

        if type(device_id) is not int or device_id <= 0:

            raise ValueError(
                "Device ID must be a positive integer."
            )

    @staticmethod
    def validate_limit(limit: int) -> None:

        if type(limit) is not int or limit <= 0:

            raise ValueError(
                "Limit must be a positive integer."
            )

    @staticmethod
    def normalize_device(
        device: Union[Device, Mapping],
    ) -> Device:

        if isinstance(device, Mapping):

            device = Device.from_dict(device)

        elif isinstance(device, Device):

            device = Device.from_dict(
                device.to_dict()
            )

        else:

            raise TypeError(
                "A Device instance or mapping is required."
            )

        device.normalize()
        device.validate()

        return device

    @staticmethod
    def normalize_device_type(device_type) -> str:

        if isinstance(device_type, DeviceType):

            return device_type.value

        return str(device_type).strip()

    # ========================================================
    # INTERNAL DATABASE OPERATIONS
    # ========================================================

    @staticmethod
    def _get_device_row(
        connection,
        device_id: int,
    ):

        return connection.execute(
            """
            SELECT *
            FROM devices
            WHERE id = ?
            """,
            (device_id,),
        ).fetchone()

    def _require_device(
        self,
        connection,
        device_id: int,
    ) -> Device:

        row = self._get_device_row(
            connection,
            device_id,
        )

        if row is None:

            raise DeviceNotFoundError(
                f"Device {device_id} was not found."
            )

        return Device.from_dict(row)

    def _insert_device(
        self,
        connection,
        device: Device,
    ) -> int:

        device.updated_at = utc_timestamp()

        data = device.to_database_dict()

        columns = ", ".join(
            self.DEVICE_COLUMNS
        )

        placeholders = ", ".join(
            "?" for _ in self.DEVICE_COLUMNS
        )

        values = [
            data[column]
            for column in self.DEVICE_COLUMNS
        ]

        cursor = connection.execute(
            f"""
            INSERT INTO devices ({columns})
            VALUES ({placeholders})
            """,
            values,
        )

        return int(cursor.lastrowid)

    def _update_device(
        self,
        connection,
        device_id: int,
        device: Device,
    ) -> bool:

        device.updated_at = utc_timestamp()

        data = device.to_database_dict()

        assignments = ", ".join(
            f"{column} = ?"
            for column in self.DEVICE_COLUMNS
        )

        values = [
            data[column]
            for column in self.DEVICE_COLUMNS
        ]

        values.append(device_id)

        cursor = connection.execute(
            f"""
            UPDATE devices
            SET {assignments}
            WHERE id = ?
            """,
            values,
        )

        return cursor.rowcount > 0

    # ========================================================
    # DEVICE CREATION
    # ========================================================

    def add_device(
        self,
        device: Union[Device, Mapping],
        allow_duplicate: bool = False,
    ) -> int:
        """Register a new device."""

        device = self.normalize_device(device)

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            if not allow_duplicate:

                matches = self._find_matching_devices(
                    connection,
                    device,
                )

                if matches:

                    raise DuplicateDeviceError(
                        f"Potential duplicate device: "
                        f"{matches[0].name} "
                        f"(ID: {matches[0].id})"
                    )

            device_id = self._insert_device(
                connection,
                device,
            )

        LOGGER.info(
            "Registered device %s with ID %s.",
            device.name,
            device_id,
        )

        return device_id

    # ========================================================
    # DEVICE RETRIEVAL
    # ========================================================

    def get_device(
        self,
        device_id: int,
    ) -> Optional[Device]:

        self.validate_device_id(device_id)

        with self.database.get_connection() as connection:

            row = self._get_device_row(
                connection,
                device_id,
            )

        return (
            Device.from_dict(row)
            if row is not None
            else None
        )

    def get_device_by_id(
        self,
        device_id: int,
    ) -> Optional[Device]:

        return self.get_device(device_id)

    def get_all_devices(
        self,
        sort_by: str = "name",
        descending: bool = False,
    ) -> list[Device]:

        return self.filter_devices(
            sort_by=sort_by,
            descending=descending,
        )

    def device_exists(
        self,
        device_id: int,
    ) -> bool:

        return self.get_device(device_id) is not None

    # ========================================================
    # DEVICE UPDATE
    # ========================================================

    def update_device(
        self,
        device_id: int,
        device: Union[Device, Mapping],
        allow_duplicate: bool = False,
    ) -> bool:
        """Update an existing registered device."""

        self.validate_device_id(device_id)

        device = self.normalize_device(device)

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            existing = self._require_device(
                connection,
                device_id,
            )

            if not allow_duplicate:

                matches = self._find_matching_devices(
                    connection,
                    device,
                    exclude_id=device_id,
                )

                if matches:

                    raise DuplicateDeviceError(
                        f"Potential duplicate device: "
                        f"{matches[0].name}"
                    )

            device.id = device_id

            device.created_at = existing.created_at

            # Preserve the original discovery timestamp.

            if existing.first_discovered:

                device.first_discovered = (
                    existing.first_discovered
                )

            if not device.last_discovered:

                device.last_discovered = (
                    existing.last_discovered
                )

            updated = self._update_device(
                connection,
                device_id,
                device,
            )

        LOGGER.info(
            "Updated registered device %s.",
            device_id,
        )

        return updated

    # ========================================================
    # DEVICE DELETION
    # ========================================================

    def delete_device(
        self,
        device_id: int,
    ) -> bool:

        self.validate_device_id(device_id)

        with self.database.get_connection() as connection:

            cursor = connection.execute(
                """
                DELETE FROM devices
                WHERE id = ?
                """,
                (device_id,),
            )

            deleted = cursor.rowcount > 0

        if deleted:

            LOGGER.info(
                "Deleted registered device %s.",
                device_id,
            )

        return deleted

    # ========================================================
    # SEARCH AND FILTERING
    # ========================================================

    @staticmethod
    def escape_like(value: str) -> str:

        return (
            value.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )

    def search_devices(
        self,
        search_text: str,
    ) -> list[Device]:

        return self.filter_devices(
            search_text=search_text,
        )

    def filter_devices(
        self,
        search_text: str = "",
        device_type: Optional[str] = None,
        manufacturer: Optional[str] = None,
        connection_type: Optional[str] = None,
        discovery_method: Optional[str] = None,
        discovery_status: Optional[str] = None,
        sort_by: str = "name",
        descending: bool = False,
    ) -> list[Device]:

        if sort_by not in self.SORT_COLUMNS:

            raise ValueError(
                f"Unsupported sort column: {sort_by}"
            )

        conditions = []
        parameters = []

        search_text = str(search_text or "").strip()

        if search_text:

            pattern = (
                f"%{self.escape_like(search_text)}%"
            )

            searchable_columns = (
                "name",
                "device_type",
                "manufacturer",
                "model",
                "hostname",
                "ip_address",
                "mac_address",
                "serial_port",
                "serial_number",
                "notes",
            )

            search_conditions = [
                f"{column} LIKE ? ESCAPE '\\'"
                for column in searchable_columns
            ]

            conditions.append(
                "(" + " OR ".join(
                    search_conditions
                ) + ")"
            )

            parameters.extend(
                [pattern] * len(searchable_columns)
            )

        if device_type and device_type != "All":

            conditions.append(
                "device_type = ? COLLATE NOCASE"
            )

            parameters.append(
                self.normalize_device_type(device_type)
            )

        if manufacturer and manufacturer != "All":

            conditions.append(
                "manufacturer = ? COLLATE NOCASE"
            )

            parameters.append(manufacturer.strip())

        if connection_type and connection_type != "All":

            connection_type = normalize_enum(
                connection_type,
                ConnectionType,
            ).value

            conditions.append(
                "connection_type = ?"
            )

            parameters.append(connection_type)

        if discovery_method and discovery_method != "All":

            discovery_method = normalize_enum(
                discovery_method,
                DiscoveryMethod,
            ).value

            conditions.append(
                "discovery_method = ?"
            )

            parameters.append(discovery_method)

        if discovery_status and discovery_status != "All":

            discovery_status = normalize_enum(
                discovery_status,
                DeviceStatus,
            ).value

            conditions.append(
                "discovery_status = ?"
            )

            parameters.append(discovery_status)

        query = "SELECT * FROM devices"

        if conditions:

            query += (
                " WHERE "
                + " AND ".join(conditions)
            )

        direction = (
            "DESC" if descending else "ASC"
        )

        query += (
            f" ORDER BY "
            f"{self.SORT_COLUMNS[sort_by]} "
            f"{direction}, id ASC"
        )

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [
            Device.from_dict(row)
            for row in rows
        ]

    # ========================================================
    # DUPLICATE MATCHING
    # ========================================================

    def _find_matching_devices(
        self,
        connection,
        device: Device,
        exclude_id: Optional[int] = None,
    ) -> list[Device]:
        """
        Find potential duplicate registrations.

        Matches are candidates, not definitive proof
        that two observations represent the same hardware.
        """

        conditions = []
        parameters = []

        # MAC address matching.

        if device.mac_address:

            conditions.append(
                "mac_address = ? COLLATE NOCASE"
            )

            parameters.append(
                device.mac_address
            )

        # USB serial number with vendor and product IDs.

        if (
            device.serial_number
            and device.vendor_id is not None
            and device.product_id is not None
        ):

            conditions.append(
                """
                (
                    serial_number = ?
                    AND vendor_id = ?
                    AND product_id = ?
                )
                """
            )

            parameters.extend([
                device.serial_number,
                device.vendor_id,
                device.product_id,
            ])

        # Hostname matching.

        if device.hostname:

            conditions.append(
                """
                RTRIM(hostname, '.') = ?
                COLLATE NOCASE
                """
            )

            parameters.append(
                device.hostname.rstrip(".")
            )

        # Advertised service matching.

        if device.service_name and device.service_type:

            conditions.append(
                """
                (
                    service_name = ? COLLATE NOCASE
                    AND service_type = ? COLLATE NOCASE
                )
                """
            )

            parameters.extend([
                device.service_name,
                device.service_type,
            ])

        # Manual records without hardware identifiers.

        if (
            not conditions
            and device.is_manual_device
        ):

            conditions.append(
                """
                (
                    name = ? COLLATE NOCASE
                    AND device_type = ? COLLATE NOCASE
                    AND connection_type = 'Manual'
                )
                """
            )

            parameters.extend([
                device.name,
                device.device_type,
            ])

        if not conditions:
            return []

        query = (
            "SELECT * FROM devices WHERE ("
            + " OR ".join(conditions)
            + ")"
        )

        if exclude_id is not None:

            query += " AND id != ?"

            parameters.append(exclude_id)

        query += " ORDER BY id ASC"

        rows = connection.execute(
            query,
            parameters,
        ).fetchall()

        return [
            Device.from_dict(row)
            for row in rows
        ]

    def find_matching_devices(
        self,
        device: Union[Device, Mapping],
        exclude_id: Optional[int] = None,
    ) -> list[Device]:

        device = self.normalize_device(device)

        if exclude_id is not None:

            self.validate_device_id(exclude_id)

        with self.database.get_connection() as connection:

            return self._find_matching_devices(
                connection,
                device,
                exclude_id,
            )

    def find_duplicate(
        self,
        device: Union[Device, Mapping],
        exclude_id: Optional[int] = None,
    ) -> Optional[Device]:

        matches = self.find_matching_devices(
            device,
            exclude_id,
        )

        return matches[0] if matches else None

    # ========================================================
    # DISCOVERY MATCHING
    # ========================================================

    def find_discovered_device_matches(
        self,
        discovered_device: DiscoveredDevice,
    ) -> list[Device]:

        if not isinstance(
            discovered_device,
            DiscoveredDevice,
        ):

            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        discovered_device.validate()

        return self.find_matching_devices(
            discovered_device.to_device()
        )

    # ========================================================
    # DISCOVERY REGISTRATION
    # ========================================================

    def register_discovered_device(
        self,
        discovered_device: DiscoveredDevice,
        notes: str = "",
        allow_duplicate: bool = False,
    ) -> int:
        """Register a discovered device as a new device."""

        if not isinstance(
            discovered_device,
            DiscoveredDevice,
        ):

            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        if discovered_device.is_registered:

            raise DeviceRepositoryError(
                "This observation is already associated "
                "with a registered device."
            )

        discovered_device.validate()

        device = discovered_device.to_device(
            notes=notes,
        )

        device_id = self.add_device(
            device,
            allow_duplicate=allow_duplicate,
        )

        discovered_device.mark_registered(
            device_id
        )

        LOGGER.info(
            "Registered discovered device %s.",
            device_id,
        )

        return device_id

    # ========================================================
    # DISCOVERY-BASED UPDATES
    # ========================================================

    def update_from_discovery(
        self,
        device_id: int,
        discovered_device: DiscoveredDevice,
        update_classification: bool = False,
    ) -> Device:
        """
        Associate a discovery observation with an explicitly
        selected registered device.

        Preserve user-defined names, notes and original
        discovery history.
        """

        self.validate_device_id(device_id)

        if not isinstance(
            discovered_device,
            DiscoveredDevice,
        ):

            raise TypeError(
                "A DiscoveredDevice instance is required."
            )

        discovered_device.validate()

        if (
            discovered_device.registered_device_id
            is not None
            and discovered_device.registered_device_id
            != device_id
        ):

            raise DeviceRepositoryError(
                "Observation belongs to another device."
            )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            device = self._require_device(
                connection,
                device_id,
            )

            observation = discovered_device.to_device()

            # Reject conflicting known hardware identifiers.

            if (
                device.mac_address
                and observation.mac_address
                and device.mac_address
                != observation.mac_address
            ):

                raise DeviceRepositoryError(
                    "The MAC addresses do not match."
                )

            if (
                device.serial_number
                and observation.serial_number
                and device.serial_number
                != observation.serial_number
            ):

                raise DeviceRepositoryError(
                    "The USB serial numbers do not match."
                )

            for field_name in (
                "vendor_id",
                "product_id",
            ):

                old_value = getattr(device, field_name)

                new_value = getattr(
                    observation,
                    field_name,
                )

                if (
                    old_value is not None
                    and new_value is not None
                    and old_value != new_value
                ):

                    raise DeviceRepositoryError(
                        f"Conflicting {field_name}."
                    )

            if (
                not device.is_manual_device
                and device.connection_type
                != observation.connection_type
            ):

                raise DeviceRepositoryError(
                    "Connection types do not match."
                )

            # Ignore stale observations.

            if (
                device.last_discovered
                and discovered_device.discovered_at
                < device.last_discovered
            ):

                raise DeviceRepositoryError(
                    "Observation predates the latest "
                    "recorded discovery."
                )

            device.connection_type = (
                observation.connection_type
            )

            device.discovery_method = (
                observation.discovery_method
            )

            text_fields = (
                "hostname",
                "ip_address",
                "mac_address",
                "service_name",
                "service_type",
                "serial_port",
                "serial_number",
            )

            for field_name in text_fields:

                value = getattr(
                    observation,
                    field_name,
                )

                if value:

                    setattr(
                        device,
                        field_name,
                        value,
                    )

            numeric_fields = (
                "port",
                "vendor_id",
                "product_id",
            )

            for field_name in numeric_fields:

                value = getattr(
                    observation,
                    field_name,
                )

                if value is not None:

                    setattr(
                        device,
                        field_name,
                        value,
                    )

            # Preserve manual hardware information unless
            # explicitly requested or currently missing.

            if (
                update_classification
                and discovered_device.is_classified
            ):

                device.device_type = (
                    discovered_device.device_type
                )

            elif (
                device.device_type
                == DeviceType.UNKNOWN.value
                and discovered_device.is_classified
            ):

                device.device_type = (
                    discovered_device.device_type
                )

            if (
                observation.manufacturer
                and (
                    update_classification
                    or not device.manufacturer
                )
            ):

                device.manufacturer = (
                    observation.manufacturer
                )

            if (
                observation.model
                and (
                    update_classification
                    or not device.model
                )
            ):

                device.model = observation.model

            device.record_discovery(
                discovered_device.discovered_at
            )

            device.normalize()
            device.validate()

            self._update_device(
                connection,
                device_id,
                device,
            )

        discovered_device.mark_registered(
            device_id
        )

        return device

    # ========================================================
    # CONNECTIVITY STATUS
    # ========================================================

    def update_device_status(
        self,
        device_id: int,
        status: Union[DeviceStatus, str],
    ) -> bool:

        self.validate_device_id(device_id)

        status = normalize_enum(
            status,
            DeviceStatus,
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            device = self._require_device(
                connection,
                device_id,
            )

            if status == DeviceStatus.ONLINE:

                device.mark_online()

            elif status == DeviceStatus.OFFLINE:

                device.mark_offline()

            else:

                device.mark_unknown()

            return self._update_device(
                connection,
                device_id,
                device,
            )

    def mark_device_online(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.ONLINE,
        )

    def mark_device_offline(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.OFFLINE,
        )

    def mark_device_unknown(
        self,
        device_id: int,
    ) -> bool:

        return self.update_device_status(
            device_id,
            DeviceStatus.UNKNOWN,
        )

    # ========================================================
    # STATUS FILTERING
    # ========================================================

    def get_devices_by_status(
        self,
        status: Union[DeviceStatus, str],
    ) -> list[Device]:

        return self.filter_devices(
            discovery_status=status,
        )

    def get_online_devices(self) -> list[Device]:

        return self.get_devices_by_status(
            DeviceStatus.ONLINE
        )

    def get_offline_devices(self) -> list[Device]:

        return self.get_devices_by_status(
            DeviceStatus.OFFLINE
        )

    def get_unknown_devices(self) -> list[Device]:

        return self.get_devices_by_status(
            DeviceStatus.UNKNOWN
        )

    # ========================================================
    # CONNECTION FILTERING
    # ========================================================

    def get_network_devices(self) -> list[Device]:

        return self.filter_devices(
            connection_type=ConnectionType.NETWORK
        )

    def get_usb_devices(self) -> list[Device]:

        return self.filter_devices(
            connection_type=ConnectionType.USB
        )

    def get_manual_devices(self) -> list[Device]:

        return self.filter_devices(
            connection_type=ConnectionType.MANUAL
        )

    def get_devices_by_type(
        self,
        device_type: Union[DeviceType, str],
    ) -> list[Device]:

        return self.filter_devices(
            device_type=device_type,
        )

    # ========================================================
    # RECENT DISCOVERY HISTORY
    # ========================================================

    def get_recently_discovered_devices(
        self,
        limit: int = 10,
    ) -> list[Device]:

        self.validate_limit(limit)

        with self.database.get_connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM devices
                WHERE last_discovered IS NOT NULL
                ORDER BY last_discovered DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            Device.from_dict(row)
            for row in rows
        ]

    # ========================================================
    # UNIQUE FILTER VALUES
    # ========================================================

    def _get_unique_values(
        self,
        column: str,
    ) -> list[str]:

        allowed_columns = {
            "device_type",
            "manufacturer",
            "model",
            "connection_type",
            "discovery_method",
            "discovery_status",
        }

        if column not in allowed_columns:

            raise ValueError(
                "Unsupported device column."
            )

        with self.database.get_connection() as connection:

            rows = connection.execute(
                f"""
                SELECT DISTINCT
                    {column} COLLATE NOCASE AS value
                FROM devices
                WHERE {column} IS NOT NULL
                    AND TRIM({column}) != ''
                ORDER BY value COLLATE NOCASE
                """
            ).fetchall()

        return [
            row["value"]
            for row in rows
        ]

    def get_device_types(self) -> list[str]:

        return self._get_unique_values(
            "device_type"
        )

    def get_manufacturers(self) -> list[str]:

        return self._get_unique_values(
            "manufacturer"
        )

    def get_models(self) -> list[str]:

        return self._get_unique_values(
            "model"
        )

    def get_filter_options(self) -> dict:

        return {
            "device_types": self.get_device_types(),

            "manufacturers": self.get_manufacturers(),

            "connection_types": [
                item.value
                for item in ConnectionType
            ],

            "discovery_methods": [
                item.value
                for item in DiscoveryMethod
            ],

            "discovery_statuses": [
                item.value
                for item in DeviceStatus
            ],

            "sort_columns": list(
                self.SORT_COLUMNS.keys()
            ),
        }

    # ========================================================
    # DEVICE COUNTS
    # ========================================================

    def get_device_count(self) -> int:

        with self.database.get_connection() as connection:

            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM devices
                """
            ).fetchone()

        return int(row["total"])

    def get_online_device_count(self) -> int:

        return self.get_statistics()[
            "online_devices"
        ]

    def get_offline_device_count(self) -> int:

        return self.get_statistics()[
            "offline_devices"
        ]

    def get_unknown_device_count(self) -> int:

        return self.get_statistics()[
            "unknown_devices"
        ]

    # ========================================================
    # STATISTICS
    # ========================================================

    def get_statistics(self) -> dict:

        return self.database.get_device_statistics()

    def get_device_statistics(self) -> dict:

        return self.get_statistics()

    def get_device_type_statistics(self) -> list[dict]:

        return (
            self.database.get_device_type_statistics()
        )

    def get_connection_type_statistics(self) -> list[dict]:

        return (
            self.database.get_connection_type_statistics()
        )

    def get_discovery_method_statistics(self) -> list[dict]:

        return (
            self.database.get_discovery_method_statistics()
        )

    def get_dashboard_data(self) -> dict:

        return {
            "statistics": self.get_statistics(),

            "device_types":
                self.get_device_type_statistics(),

            "connection_types":
                self.get_connection_type_statistics(),

            "discovery_methods":
                self.get_discovery_method_statistics(),

            "recent_devices": [
                device.to_dict()
                for device in
                self.get_recently_discovered_devices()
            ],
        }