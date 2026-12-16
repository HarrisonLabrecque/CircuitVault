"""Persist acquisition session lifecycle and counters."""
from database.database import DatabaseManager
from models.acquisition_session import AcquisitionConfig, AcquisitionSession, AcquisitionStatus
from models.sensor import positive_id, utc_timestamp


class AcquisitionRepository:
    def __init__(self, database=None):
        self.database = database or DatabaseManager()

    def create_session(self, config: AcquisitionConfig) -> AcquisitionSession:
        with self.database.get_connection() as conn:
            cursor = conn.execute('''INSERT INTO acquisition_sessions
                (device_id, adapter_type, endpoint, sampling_interval, started_at)
                VALUES (?, ?, ?, ?, ?)''', (config.device_id, config.adapter_type.value,
                config.display_endpoint, config.sampling_interval, utc_timestamp()))
            row = conn.execute('SELECT * FROM acquisition_sessions WHERE id=?',
                               (cursor.lastrowid,)).fetchone()
            return AcquisitionSession.from_dict(row)

    def get_session(self, session_id):
        with self.database.get_connection() as conn:
            row = conn.execute('SELECT * FROM acquisition_sessions WHERE id=?',
                               (positive_id(session_id),)).fetchone()
            return AcquisitionSession.from_dict(row) if row else None

    def get_sessions(self, limit=100):
        self.database.validate_limit(limit)
        with self.database.get_connection() as conn:
            rows = conn.execute('SELECT * FROM acquisition_sessions ORDER BY id DESC LIMIT ?',
                                (limit,)).fetchall()
            return [AcquisitionSession.from_dict(row) for row in rows]

    @staticmethod
    def increment_counts(conn, session_id, saved=0, rejected=0):
        if any(type(n) is not int or n < 0 for n in (saved, rejected)):
            raise ValueError('Invalid counts.')
        cursor = conn.execute('''UPDATE acquisition_sessions SET
            readings_received=readings_received+?, readings_saved=readings_saved+?,
            readings_rejected=readings_rejected+? WHERE id=? AND status='Running' ''',
            (saved+rejected, saved, rejected, positive_id(session_id)))
        if cursor.rowcount != 1:
            raise RuntimeError('Acquisition session is not running.')

    def reject_reading(self, session_id):
        with self.database.get_connection() as conn:
            self.increment_counts(conn, session_id, rejected=1)

    def finish_session(self, session_id, status, error_message=None):
        status = AcquisitionStatus(status)
        if status == AcquisitionStatus.RUNNING:
            raise ValueError('A terminal status is required.')
        with self.database.get_connection() as conn:
            cursor = conn.execute('''UPDATE acquisition_sessions SET status=?,
                completed_at=?, error_message=? WHERE id=? AND status='Running' ''',
                (status.value, utc_timestamp(), str(error_message)[:2000] if error_message else None,
                 positive_id(session_id)))
            if cursor.rowcount != 1:
                raise RuntimeError('Acquisition session is no longer running.')
            row = conn.execute('SELECT * FROM acquisition_sessions WHERE id=?', (session_id,)).fetchone()
            return AcquisitionSession.from_dict(row)
