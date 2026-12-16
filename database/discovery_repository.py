"""
CircuitVault - Discovery Repository
Version: 0.3.0

Responsibilities:
    - Persist discovery sessions
    - Persist device discovery observations
    - Manage discovery session lifecycle
    - Retrieve historical discovery results
    - Associate observations with registered devices
    - Support searching and filtering
    - Manage discovery history
    - Provide discovery statistics
"""

import logging

from copy import deepcopy
from typing import Optional, Iterable, Union

from database.database import DatabaseManager

from models.device import (
    ConnectionType,
    DiscoveryMethod,
    normalize_enum,
)

from models.discovered_device import DiscoveredDevice

from models.discovery_record import (
    DiscoveryType,
    DiscoverySessionStatus,
    DiscoverySession,
    DiscoveryRecord,
    parse_timestamp,
)


LOGGER = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================

class DiscoveryRepositoryError(RuntimeError):
    """Base discovery repository exception."""


class DiscoverySessionNotFoundError(LookupError):
    """Raised when a discovery session cannot be found."""


class DiscoveryRecordNotFoundError(LookupError):
    """Raised when a discovery record cannot be found."""


class DiscoverySessionStateError(DiscoveryRepositoryError):
    """Raised when a session operation is not permitted."""


# ============================================================
# DISCOVERY REPOSITORY
# ============================================================

class DiscoveryRepository:
    """Manage persistent device discovery history."""

    SESSION_COLUMNS = (
        "discovery_type",
        "interface_name",
        "started_at",
        "completed_at",
        "status",
        "devices_found",
        "error_message",
    )

    RECORD_COLUMNS = (
        "session_id",
        "registered_device_id",
        "device_name",
        "device_type",
        "manufacturer",
        "model",
        "hostname",
        "ip_address",
        "mac_address",
        "connection_type",
        "discovery_method",
        "service_name",
        "service_type",
        "port",
        "serial_port",
        "serial_number",
        "vendor_id",
        "product_id",
        "classification_confidence",
        "discovered_at",
        "metadata",
    )

    SESSION_SORT_COLUMNS = {
        "id": "id",
        "started_at": "started_at",
        "completed_at": "completed_at",
        "discovery_type": "discovery_type",
        "status": "status",
        "devices_found": "devices_found",
        "interface_name": "interface_name COLLATE NOCASE",
    }

    RECORD_SORT_COLUMNS = {
        "id": "id",
        "device_name": "device_name COLLATE NOCASE",
        "device_type": "device_type COLLATE NOCASE",
        "manufacturer": "manufacturer COLLATE NOCASE",
        "hostname": "hostname COLLATE NOCASE",
        "ip_address": "ip_address",
        "connection_type": "connection_type",
        "discovery_method": "discovery_method",
        "classification_confidence":
            "classification_confidence",
        "discovered_at": "discovered_at",
    }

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
    def validate_id(
        value: int,
        field_name: str = "ID",
    ) -> None:

        if type(value) is not int or value <= 0:

            raise ValueError(
                f"{field_name} must be a positive integer."
            )

    @staticmethod
    def validate_limit(limit: int) -> None:

        if type(limit) is not int or limit <= 0:

            raise ValueError(
                "Limit must be a positive integer."
            )

    @staticmethod
    def validate_offset(offset: int) -> None:

        if type(offset) is not int or offset < 0:

            raise ValueError(
                "Offset must be a nonnegative integer."
            )

    @staticmethod
    def validate_confidence(value: float) -> float:

        if isinstance(value, bool):

            raise ValueError(
                "Confidence must be numeric."
            )

        value = float(value)

        if not 0.0 <= value <= 1.0:

            raise ValueError(
                "Confidence must be between 0.0 and 1.0."
            )

        return value

    @staticmethod
    def escape_like(value: str) -> str:

        return (
            value.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )

    # ========================================================
    # INTERNAL SESSION OPERATIONS
    # ========================================================

    @staticmethod
    def _get_session_row(connection, session_id: int):

        return connection.execute(
            """
            SELECT *
            FROM discovery_sessions
            WHERE id = ?
            """,
            (session_id,),
        ).fetchone()

    def _require_session(
        self,
        connection,
        session_id: int,
    ) -> DiscoverySession:

        row = self._get_session_row(
            connection,
            session_id,
        )

        if row is None:

            raise DiscoverySessionNotFoundError(
                f"Discovery session {session_id} not found."
            )

        return DiscoverySession.from_dict(row)

    @staticmethod
    def _require_running_session(
        session: DiscoverySession,
    ) -> None:

        if not session.is_running:

            raise DiscoverySessionStateError(
                "The discovery session has already finished."
            )

    def _insert_session(
        self,
        connection,
        session: DiscoverySession,
    ) -> int:

        data = session.to_database_dict()

        columns = ", ".join(self.SESSION_COLUMNS)

        placeholders = ", ".join(
            "?" for _ in self.SESSION_COLUMNS
        )

        values = [
            data[column]
            for column in self.SESSION_COLUMNS
        ]

        cursor = connection.execute(
            f"""
            INSERT INTO discovery_sessions ({columns})
            VALUES ({placeholders})
            """,
            values,
        )

        return int(cursor.lastrowid)

    def _update_session(
        self,
        connection,
        session: DiscoverySession,
    ) -> bool:

        self.validate_id(
            session.id,
            "Session ID",
        )

        data = session.to_database_dict()

        assignments = ", ".join(
            f"{column} = ?"
            for column in self.SESSION_COLUMNS
        )

        values = [
            data[column]
            for column in self.SESSION_COLUMNS
        ]

        values.append(session.id)

        cursor = connection.execute(
            f"""
            UPDATE discovery_sessions
            SET {assignments}
            WHERE id = ?
            """,
            values,
        )

        return cursor.rowcount > 0

    # ========================================================
    # SESSION CREATION
    # ========================================================

    def create_session(
        self,
        discovery_type: Union[DiscoveryType, str],
        interface_name: str = "",
    ) -> DiscoverySession:
        """Create and persist a running discovery session."""

        session = DiscoverySession.create(
            discovery_type=discovery_type,
            interface_name=interface_name,
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            session_id = self._insert_session(
                connection,
                session,
            )

        session.id = session_id

        LOGGER.info(
            "Created discovery session %s.",
            session.id,
        )

        return session

    def add_session(
        self,
        session: DiscoverySession,
    ) -> int:
        """Persist an existing in-memory session."""

        if not isinstance(session, DiscoverySession):

            raise TypeError(
                "A DiscoverySession instance is required."
            )

        if session.id is not None:

            raise DiscoveryRepositoryError(
                "Session already has a database identifier."
            )

        snapshot = deepcopy(session)

        snapshot.normalize()
        snapshot.validate()

        # Sessions with observations must be saved using
        # save_discovery_results() to keep counts consistent.

        if snapshot.devices_found != 0:

            raise DiscoveryRepositoryError(
                "Use save_discovery_results() for sessions "
                "containing discovery observations."
            )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            session_id = self._insert_session(
                connection,
                snapshot,
            )

        session.id = session_id

        return session_id

    # ========================================================
    # SESSION RETRIEVAL
    # ========================================================

    def get_session(
        self,
        session_id: int,
    ) -> Optional[DiscoverySession]:

        self.validate_id(
            session_id,
            "Session ID",
        )

        with self.database.get_connection() as connection:

            row = self._get_session_row(
                connection,
                session_id,
            )

        return (
            DiscoverySession.from_dict(row)
            if row is not None
            else None
        )

    def get_session_by_id(
        self,
        session_id: int,
    ) -> Optional[DiscoverySession]:

        return self.get_session(session_id)

    def get_all_sessions(
        self,
        sort_by: str = "started_at",
        descending: bool = True,
    ) -> list[DiscoverySession]:

        return self.filter_sessions(
            sort_by=sort_by,
            descending=descending,
        )

    def get_latest_session(
        self,
    ) -> Optional[DiscoverySession]:

        sessions = self.filter_sessions(
            limit=1,
        )

        return sessions[0] if sessions else None

    def get_recent_sessions(
        self,
        limit: int = 10,
    ) -> list[DiscoverySession]:

        return self.filter_sessions(
            limit=limit,
        )

    # ========================================================
    # SESSION FILTERING
    # ========================================================

    def filter_sessions(
        self,
        discovery_type: Optional[str] = None,
        status: Optional[str] = None,
        interface_name: Optional[str] = None,
        sort_by: str = "started_at",
        descending: bool = True,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[DiscoverySession]:

        if sort_by not in self.SESSION_SORT_COLUMNS:

            raise ValueError(
                f"Unsupported sort column: {sort_by}"
            )

        self.validate_offset(offset)

        conditions = []
        parameters = []

        if discovery_type and discovery_type != "All":

            discovery_type = normalize_enum(
                discovery_type,
                DiscoveryType,
            ).value

            conditions.append(
                "discovery_type = ?"
            )

            parameters.append(discovery_type)

        if status and status != "All":

            status = normalize_enum(
                status,
                DiscoverySessionStatus,
            ).value

            conditions.append("status = ?")

            parameters.append(status)

        if interface_name:

            conditions.append(
                "interface_name = ? COLLATE NOCASE"
            )

            parameters.append(interface_name)

        query = "SELECT * FROM discovery_sessions"

        if conditions:

            query += (
                " WHERE "
                + " AND ".join(conditions)
            )

        direction = "DESC" if descending else "ASC"

        query += (
            f" ORDER BY "
            f"{self.SESSION_SORT_COLUMNS[sort_by]} "
            f"{direction}, id {direction}"
        )

        if limit is not None:

            self.validate_limit(limit)

            query += " LIMIT ? OFFSET ?"

            parameters.extend([limit, offset])

        elif offset:

            query += " LIMIT -1 OFFSET ?"

            parameters.append(offset)

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [
            DiscoverySession.from_dict(row)
            for row in rows
        ]

    # ========================================================
    # SESSION LIFECYCLE
    # ========================================================

    @staticmethod
    def _count_session_records(
        connection,
        session_id: int,
    ) -> int:

        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM discovery_records
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        return int(row["total"])

    def _finish_session(
        self,
        session_id: int,
        status: DiscoverySessionStatus,
        error_message: str = "",
    ) -> DiscoverySession:

        self.validate_id(
            session_id,
            "Session ID",
        )

        status = normalize_enum(
            status,
            DiscoverySessionStatus,
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            session = self._require_session(
                connection,
                session_id,
            )

            self._require_running_session(session)

            count = self._count_session_records(
                connection,
                session_id,
            )

            if status == DiscoverySessionStatus.COMPLETED:

                session.complete(
                    devices_found=count,
                )

            elif status == DiscoverySessionStatus.CANCELLED:

                session.cancel(
                    devices_found=count,
                )

            elif status == DiscoverySessionStatus.FAILED:

                session.fail(
                    error_message=error_message,
                    devices_found=count,
                )

            else:

                raise DiscoverySessionStateError(
                    "A terminal session status is required."
                )

            self._update_session(
                connection,
                session,
            )

        LOGGER.info(
            "Discovery session %s finished with status %s.",
            session_id,
            status.value,
        )

        return session

    def complete_session(
        self,
        session_id: int,
    ) -> DiscoverySession:

        return self._finish_session(
            session_id,
            DiscoverySessionStatus.COMPLETED,
        )

    def cancel_session(
        self,
        session_id: int,
    ) -> DiscoverySession:

        return self._finish_session(
            session_id,
            DiscoverySessionStatus.CANCELLED,
        )

    def fail_session(
        self,
        session_id: int,
        error_message: str,
    ) -> DiscoverySession:

        return self._finish_session(
            session_id,
            DiscoverySessionStatus.FAILED,
            error_message=error_message,
        )

    # ========================================================
    # INTERNAL RECORD OPERATIONS
    # ========================================================

    @staticmethod
    def _get_record_row(connection, record_id: int):

        return connection.execute(
            """
            SELECT *
            FROM discovery_records
            WHERE id = ?
            """,
            (record_id,),
        ).fetchone()

    def _require_record(
        self,
        connection,
        record_id: int,
    ) -> DiscoveryRecord:

        row = self._get_record_row(
            connection,
            record_id,
        )

        if row is None:

            raise DiscoveryRecordNotFoundError(
                f"Discovery record {record_id} not found."
            )

        return DiscoveryRecord.from_dict(row)

    @staticmethod
    def _require_registered_device(
        connection,
        device_id: int,
    ) -> None:

        row = connection.execute(
            """
            SELECT id
            FROM devices
            WHERE id = ?
            """,
            (device_id,),
        ).fetchone()

        if row is None:

            raise DiscoveryRepositoryError(
                f"Registered device {device_id} not found."
            )

    def _validate_record_session(
        self,
        record: DiscoveryRecord,
        session: DiscoverySession,
    ) -> None:

        if record.session_id != session.id:

            raise DiscoveryRepositoryError(
                "Record belongs to another session."
            )

        if (
            session.discovery_type == DiscoveryType.NETWORK
            and not record.is_network_device
        ):

            raise DiscoveryRepositoryError(
                "USB records cannot belong to a "
                "network-only session."
            )

        if (
            session.discovery_type == DiscoveryType.USB
            and not record.is_usb_device
        ):

            raise DiscoveryRepositoryError(
                "Network records cannot belong to a "
                "USB-only session."
            )

        discovered_at = parse_timestamp(
            record.discovered_at
        )

        started_at = parse_timestamp(
            session.started_at
        )

        if discovered_at < started_at:

            raise DiscoveryRepositoryError(
                "Observation predates the session."
            )

        if session.completed_at is not None:

            completed_at = parse_timestamp(
                session.completed_at
            )

            if discovered_at > completed_at:

                raise DiscoveryRepositoryError(
                    "Observation occurred after session completion."
                )

    def _insert_record(
        self,
        connection,
        record: DiscoveryRecord,
    ) -> int:

        data = record.to_database_dict()

        registered_device_id = data.get(
            "registered_device_id"
        )

        if registered_device_id is not None:

            self._require_registered_device(
                connection,
                registered_device_id,
            )

        columns = ", ".join(self.RECORD_COLUMNS)

        placeholders = ", ".join(
            "?" for _ in self.RECORD_COLUMNS
        )

        values = [
            data[column]
            for column in self.RECORD_COLUMNS
        ]

        cursor = connection.execute(
            f"""
            INSERT INTO discovery_records ({columns})
            VALUES ({placeholders})
            """,
            values,
        )

        return int(cursor.lastrowid)

    # ========================================================
    # RECORD CREATION
    # ========================================================

    def add_record(
        self,
        record: DiscoveryRecord,
    ) -> int:
        """Persist an observation in a running session."""

        if not isinstance(record, DiscoveryRecord):

            raise TypeError(
                "A DiscoveryRecord instance is required."
            )

        if record.id is not None:

            raise DiscoveryRepositoryError(
                "Record already has a database identifier."
            )

        snapshot = deepcopy(record)

        snapshot.normalize()
        snapshot.validate()

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            session = self._require_session(
                connection,
                snapshot.session_id,
            )

            self._require_running_session(session)

            self._validate_record_session(
                snapshot,
                session,
            )

            record_id = self._insert_record(
                connection,
                snapshot,
            )

            session.update_devices_found(
                self._count_session_records(
                    connection,
                    session.id,
                )
            )

            self._update_session(
                connection,
                session,
            )

        record.id = record_id

        return record_id

    def add_discovered_device(
        self,
        session_id: int,
        device: DiscoveredDevice,
    ) -> DiscoveryRecord:

        self.validate_id(
            session_id,
            "Session ID",
        )

        record = DiscoveryRecord.from_discovered_device(
            session_id=session_id,
            device=device,
        )

        self.add_record(record)

        return record

    def add_records(
        self,
        session_id: int,
        records: Iterable[DiscoveryRecord],
    ) -> list[int]:
        """Persist multiple records in one transaction."""

        self.validate_id(
            session_id,
            "Session ID",
        )

        records = list(records)

        if len({id(record) for record in records}) != len(records):

            raise ValueError(
                "The same record object was supplied more than once."
            )

        snapshots = []

        for record in records:

            if not isinstance(record, DiscoveryRecord):

                raise TypeError(
                    "All records must be DiscoveryRecord instances."
                )

            if record.id is not None:

                raise DiscoveryRepositoryError(
                    "Cannot insert an already persisted record."
                )

            snapshot = deepcopy(record)

            snapshot.normalize()
            snapshot.validate()

            snapshots.append(snapshot)

        record_ids = []

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            session = self._require_session(
                connection,
                session_id,
            )

            self._require_running_session(session)

            for snapshot in snapshots:

                self._validate_record_session(
                    snapshot,
                    session,
                )

                record_ids.append(
                    self._insert_record(
                        connection,
                        snapshot,
                    )
                )

            session.update_devices_found(
                self._count_session_records(
                    connection,
                    session_id,
                )
            )

            self._update_session(
                connection,
                session,
            )

        for record, record_id in zip(records, record_ids):

            record.id = record_id

        return record_ids

    # ========================================================
    # ATOMIC DISCOVERY PERSISTENCE
    # ========================================================

    def save_discovery_results(
        self,
        session: DiscoverySession,
        devices: Iterable[DiscoveredDevice],
    ) -> DiscoverySession:
        """
        Persist a finished scanner session and its observations.

        The session and all records are saved atomically.
        If any insertion fails, the transaction is rolled back.
        """

        if not isinstance(session, DiscoverySession):

            raise TypeError(
                "A DiscoverySession instance is required."
            )

        if session.id is not None:

            raise DiscoveryRepositoryError(
                "Session has already been persisted."
            )

        snapshot = deepcopy(session)

        snapshot.normalize()
        snapshot.validate()

        if snapshot.is_running:

            raise DiscoverySessionStateError(
                "Discovery must finish before saving results."
            )

        devices = list(devices)

        for device in devices:

            if not isinstance(device, DiscoveredDevice):

                raise TypeError(
                    "All observations must be "
                    "DiscoveredDevice instances."
                )

            device.validate()

        snapshot.devices_found = len(devices)

        snapshot.validate()

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            snapshot.id = self._insert_session(
                connection,
                snapshot,
            )

            for device in devices:

                record = (
                    DiscoveryRecord.from_discovered_device(
                        session_id=snapshot.id,
                        device=device,
                    )
                )

                self._validate_record_session(
                    record,
                    snapshot,
                )

                self._insert_record(
                    connection,
                    record,
                )

        # Update the caller's session only after commit.

        session.id = snapshot.id

        session.devices_found = snapshot.devices_found

        LOGGER.info(
            "Saved discovery session %s with %s observations.",
            snapshot.id,
            snapshot.devices_found,
        )

        return snapshot

    # ========================================================
    # RECORD RETRIEVAL
    # ========================================================

    def get_record(
        self,
        record_id: int,
    ) -> Optional[DiscoveryRecord]:

        self.validate_id(
            record_id,
            "Record ID",
        )

        with self.database.get_connection() as connection:

            row = self._get_record_row(
                connection,
                record_id,
            )

        return (
            DiscoveryRecord.from_dict(row)
            if row is not None
            else None
        )

    def get_record_by_id(
        self,
        record_id: int,
    ) -> Optional[DiscoveryRecord]:

        return self.get_record(record_id)

    def get_all_records(
        self,
        sort_by: str = "discovered_at",
        descending: bool = True,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            sort_by=sort_by,
            descending=descending,
        )

    def get_session_records(
        self,
        session_id: int,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            session_id=session_id,
        )

    def get_device_records(
        self,
        device_id: int,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            registered_device_id=device_id,
        )

    def get_recent_records(
        self,
        limit: int = 25,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            limit=limit,
        )

    # ========================================================
    # RECORD SEARCH AND FILTERING
    # ========================================================

    def search_records(
        self,
        search_text: str,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            search_text=search_text,
        )

    def filter_records(
        self,
        search_text: str = "",
        session_id: Optional[int] = None,
        registered_device_id: Optional[int] = None,
        device_type: Optional[str] = None,
        connection_type: Optional[str] = None,
        discovery_method: Optional[str] = None,
        minimum_confidence: Optional[float] = None,
        registered: Optional[bool] = None,
        sort_by: str = "discovered_at",
        descending: bool = True,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[DiscoveryRecord]:

        if sort_by not in self.RECORD_SORT_COLUMNS:

            raise ValueError(
                f"Unsupported sort column: {sort_by}"
            )

        self.validate_offset(offset)

        conditions = []
        parameters = []

        search_text = str(search_text or "").strip()

        if search_text:

            pattern = (
                f"%{self.escape_like(search_text)}%"
            )

            searchable_columns = (
                "device_name",
                "device_type",
                "manufacturer",
                "model",
                "hostname",
                "ip_address",
                "mac_address",
                "serial_port",
                "serial_number",
                "service_name",
            )

            conditions.append(
                "(" + " OR ".join(
                    f"{column} LIKE ? ESCAPE '\\'"
                    for column in searchable_columns
                ) + ")"
            )

            parameters.extend(
                [pattern] * len(searchable_columns)
            )

        if session_id is not None:

            self.validate_id(
                session_id,
                "Session ID",
            )

            conditions.append("session_id = ?")

            parameters.append(session_id)

        if registered_device_id is not None:

            self.validate_id(
                registered_device_id,
                "Registered device ID",
            )

            conditions.append(
                "registered_device_id = ?"
            )

            parameters.append(
                registered_device_id
            )

        if device_type and device_type != "All":

            device_type = getattr(
                device_type,
                "value",
                device_type,
            )

            conditions.append(
                "device_type = ? COLLATE NOCASE"
            )

            parameters.append(device_type)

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

        if minimum_confidence is not None:

            minimum_confidence = (
                self.validate_confidence(
                    minimum_confidence
                )
            )

            conditions.append(
                "classification_confidence >= ?"
            )

            parameters.append(
                minimum_confidence
            )

        if registered is not None:

            if type(registered) is not bool:

                raise ValueError(
                    "Registered filter must be boolean."
                )

            if registered:

                conditions.append(
                    "registered_device_id IS NOT NULL"
                )

            else:

                conditions.append(
                    "registered_device_id IS NULL"
                )

        query = "SELECT * FROM discovery_records"

        if conditions:

            query += (
                " WHERE "
                + " AND ".join(conditions)
            )

        direction = "DESC" if descending else "ASC"

        query += (
            f" ORDER BY "
            f"{self.RECORD_SORT_COLUMNS[sort_by]} "
            f"{direction}, id {direction}"
        )

        if limit is not None:

            self.validate_limit(limit)

            query += " LIMIT ? OFFSET ?"

            parameters.extend([limit, offset])

        elif offset:

            query += " LIMIT -1 OFFSET ?"

            parameters.append(offset)

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [
            DiscoveryRecord.from_dict(row)
            for row in rows
        ]

    # ========================================================
    # REGISTRATION ASSOCIATIONS
    # ========================================================

    def associate_record(
        self,
        record_id: int,
        device_id: int,
        allow_reassignment: bool = False,
    ) -> bool:
        """Associate an observation with a registered device."""

        self.validate_id(
            record_id,
            "Record ID",
        )

        self.validate_id(
            device_id,
            "Device ID",
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            record = self._require_record(
                connection,
                record_id,
            )

            self._require_registered_device(
                connection,
                device_id,
            )

            if (
                record.registered_device_id is not None
                and record.registered_device_id != device_id
                and not allow_reassignment
            ):

                raise DiscoveryRepositoryError(
                    "Record is associated with another device."
                )

            cursor = connection.execute(
                """
                UPDATE discovery_records
                SET registered_device_id = ?
                WHERE id = ?
                """,
                (device_id, record_id),
            )

            return cursor.rowcount > 0

    def clear_record_association(
        self,
        record_id: int,
    ) -> bool:

        self.validate_id(
            record_id,
            "Record ID",
        )

        with self.database.get_connection() as connection:

            cursor = connection.execute(
                """
                UPDATE discovery_records
                SET registered_device_id = NULL
                WHERE id = ?
                """,
                (record_id,),
            )

            return cursor.rowcount > 0

    def get_registered_records(
        self,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            registered=True,
        )

    def get_unregistered_records(
        self,
    ) -> list[DiscoveryRecord]:

        return self.filter_records(
            registered=False,
        )

    # ========================================================
    # DISCOVERY HISTORY MANAGEMENT
    # ========================================================

    def delete_record(
        self,
        record_id: int,
    ) -> bool:

        self.validate_id(
            record_id,
            "Record ID",
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            row = self._get_record_row(
                connection,
                record_id,
            )

            if row is None:

                return False

            session_id = row["session_id"]

            session = self._require_session(
                connection,
                session_id,
            )

            if session.is_running:

                raise DiscoverySessionStateError(
                    "Cannot delete observations from "
                    "an active discovery session."
                )

            cursor = connection.execute(
                """
                DELETE FROM discovery_records
                WHERE id = ?
                """,
                (record_id,),
            )

            count = self._count_session_records(
                connection,
                session_id,
            )

            connection.execute(
                """
                UPDATE discovery_sessions
                SET devices_found = ?
                WHERE id = ?
                """,
                (count, session_id),
            )

            return cursor.rowcount > 0

    def delete_session(
        self,
        session_id: int,
    ) -> bool:
        """Delete a finished session and its observations."""

        self.validate_id(
            session_id,
            "Session ID",
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            row = self._get_session_row(
                connection,
                session_id,
            )

            if row is None:

                return False

            session = DiscoverySession.from_dict(row)

            if session.is_running:

                raise DiscoverySessionStateError(
                    "Cannot delete an active discovery session."
                )

            cursor = connection.execute(
                """
                DELETE FROM discovery_sessions
                WHERE id = ?
                """,
                (session_id,),
            )

            return cursor.rowcount > 0

    def clear_history(self) -> int:
        """Delete all finished discovery sessions."""

        with self.database.get_connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            cursor = connection.execute(
                """
                DELETE FROM discovery_sessions
                WHERE status IN (
                    'Completed',
                    'Cancelled',
                    'Failed'
                )
                """
            )

            deleted = cursor.rowcount

        LOGGER.info(
            "Deleted %s finished discovery sessions.",
            deleted,
        )

        return deleted

    # ========================================================
    # SESSION AND RECORD COUNTS
    # ========================================================

    def get_session_count(self) -> int:

        return self.database.get_discovery_session_count()

    def get_record_count(
        self,
        session_id: Optional[int] = None,
    ) -> int:

        if session_id is None:

            return self.database.get_discovery_record_count()

        self.validate_id(
            session_id,
            "Session ID",
        )

        with self.database.get_connection() as connection:

            return self._count_session_records(
                connection,
                session_id,
            )

    # ========================================================
    # SESSION STATISTICS
    # ========================================================

    def get_session_statistics(
        self,
        session_id: int,
    ) -> dict:

        self.validate_id(
            session_id,
            "Session ID",
        )

        with self.database.get_connection() as connection:

            connection.execute("BEGIN")

            session = self._require_session(
                connection,
                session_id,
            )

            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_observations,

                    COALESCE(SUM(
                        CASE
                            WHEN connection_type = 'Network'
                            THEN 1 ELSE 0
                        END
                    ), 0) AS network_devices,

                    COALESCE(SUM(
                        CASE
                            WHEN connection_type = 'USB'
                            THEN 1 ELSE 0
                        END
                    ), 0) AS usb_devices,

                    COALESCE(SUM(
                        CASE
                            WHEN registered_device_id IS NOT NULL
                            THEN 1 ELSE 0
                        END
                    ), 0) AS registered_devices,

                    COALESCE(SUM(
                        CASE
                            WHEN device_type = 'Unknown'
                            THEN 1 ELSE 0
                        END
                    ), 0) AS unknown_devices,

                    COALESCE(
                        AVG(classification_confidence),
                        0.0
                    ) AS average_confidence

                FROM discovery_records
                WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()

        statistics = dict(row)

        statistics["session_id"] = session.id

        statistics["status"] = session.status.value

        statistics["discovery_type"] = (
            session.discovery_type.value
        )

        statistics["duration_seconds"] = (
            session.duration_seconds
        )

        statistics["classified_devices"] = (
            statistics["total_observations"]
            - statistics["unknown_devices"]
        )

        statistics["unregistered_devices"] = (
            statistics["total_observations"]
            - statistics["registered_devices"]
        )

        statistics["average_confidence"] = round(
            statistics["average_confidence"],
            4,
        )

        statistics["average_confidence_percentage"] = round(
            statistics["average_confidence"] * 100,
            2,
        )

        return statistics

    # ========================================================
    # GROUPED STATISTICS
    # ========================================================

    def _get_grouped_statistics(
        self,
        column: str,
        session_id: Optional[int] = None,
    ) -> list[dict]:

        allowed_columns = {
            "device_type",
            "manufacturer",
            "connection_type",
            "discovery_method",
        }

        if column not in allowed_columns:

            raise ValueError(
                "Unsupported statistics column."
            )

        expression = (
            f"COALESCE(NULLIF(TRIM({column}), ''), "
            "'Unknown') COLLATE NOCASE"
        )

        query = f"""
            SELECT
                {expression} AS category,
                COUNT(*) AS observation_count,
                COALESCE(
                    AVG(classification_confidence),
                    0.0
                ) AS average_confidence
            FROM discovery_records
        """

        parameters = []

        if session_id is not None:

            self.validate_id(
                session_id,
                "Session ID",
            )

            query += " WHERE session_id = ?"

            parameters.append(session_id)

        query += f"""
            GROUP BY {expression}
            ORDER BY observation_count DESC,
                     category COLLATE NOCASE
        """

        with self.database.get_connection() as connection:

            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [
            {
                "category": row["category"],
                "observation_count":
                    row["observation_count"],
                "average_confidence": round(
                    row["average_confidence"],
                    4,
                ),
            }
            for row in rows
        ]

    def get_device_type_statistics(
        self,
        session_id: Optional[int] = None,
    ) -> list[dict]:

        return self._get_grouped_statistics(
            "device_type",
            session_id,
        )

    def get_manufacturer_statistics(
        self,
        session_id: Optional[int] = None,
    ) -> list[dict]:

        return self._get_grouped_statistics(
            "manufacturer",
            session_id,
        )

    def get_connection_type_statistics(
        self,
        session_id: Optional[int] = None,
    ) -> list[dict]:

        return self._get_grouped_statistics(
            "connection_type",
            session_id,
        )

    def get_discovery_method_statistics(
        self,
        session_id: Optional[int] = None,
    ) -> list[dict]:

        return self._get_grouped_statistics(
            "discovery_method",
            session_id,
        )

    # ========================================================
    # GLOBAL DISCOVERY STATISTICS
    # ========================================================

    def get_statistics(self) -> dict:

        return self.database.get_discovery_statistics()

    def get_discovery_statistics(self) -> dict:

        return self.get_statistics()

    # ========================================================
    # SESSION DETAILS
    # ========================================================

    def get_session_details(
        self,
        session_id: int,
    ) -> dict:

        session = self.get_session(session_id)

        if session is None:

            raise DiscoverySessionNotFoundError(
                f"Discovery session {session_id} not found."
            )

        return {
            "session": session.to_dict(),

            "statistics":
                self.get_session_statistics(session_id),

            "records": [
                record.to_dict()
                for record in
                self.get_session_records(session_id)
            ],

            "device_types":
                self.get_device_type_statistics(session_id),

            "manufacturers":
                self.get_manufacturer_statistics(session_id),

            "connection_types":
                self.get_connection_type_statistics(session_id),

            "discovery_methods":
                self.get_discovery_method_statistics(session_id),
        }

    # ========================================================
    # DASHBOARD DATA
    # ========================================================

    def get_dashboard_data(self) -> dict:

        latest_session = self.get_latest_session()

        return {
            "statistics": self.get_statistics(),

            "latest_session": (
                latest_session.to_dict()
                if latest_session is not None
                else None
            ),

            "recent_sessions": [
                session.to_dict()
                for session in self.get_recent_sessions(10)
            ],

            "recent_records": [
                record.to_dict()
                for record in self.get_recent_records(10)
            ],

            "device_types":
                self.get_device_type_statistics(),

            "manufacturers":
                self.get_manufacturer_statistics(),

            "connection_types":
                self.get_connection_type_statistics(),

            "discovery_methods":
                self.get_discovery_method_statistics(),
        }