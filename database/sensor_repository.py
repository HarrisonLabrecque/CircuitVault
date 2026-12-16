"""Sensor definitions and readings. Legacy manual rows remain readable."""
from database.database import DatabaseManager
from database.acquisition_repository import AcquisitionRepository
from models.sensor import Sensor, positive_id, utc_timestamp
from models.sensor_reading import SensorReading, ReadingSource
from sensors.data_validator import validate_reading, ReadingValidationError


class SensorRepository:
    def __init__(self, database=None):
        self.database = database or DatabaseManager()

    def add_sensor(self, sensor: Sensor) -> int:
        sensor = Sensor.from_dict(sensor.to_dict())
        with self.database.get_connection() as conn:
            cursor = conn.execute('''INSERT INTO sensors
                (device_id,name,metric,unit,description,minimum_value,maximum_value,enabled,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)''', (sensor.device_id,sensor.name,sensor.metric,sensor.unit,
                sensor.description,sensor.minimum_value,sensor.maximum_value,int(sensor.enabled),utc_timestamp(),utc_timestamp()))
            return cursor.lastrowid

    def get_sensor(self, sensor_id):
        with self.database.get_connection() as conn:
            row = conn.execute('SELECT * FROM sensors WHERE id=?', (positive_id(sensor_id),)).fetchone()
            return Sensor.from_dict(row) if row else None

    def get_all_sensors(self, device_id=None, enabled_only=False):
        where, params = [], []
        if device_id is not None:
            where.append('device_id=?'); params.append(positive_id(device_id))
        if enabled_only:
            where.append('enabled=1')
        query = 'SELECT * FROM sensors' + (' WHERE ' + ' AND '.join(where) if where else '')
        with self.database.get_connection() as conn:
            return [Sensor.from_dict(row) for row in conn.execute(query+' ORDER BY name COLLATE NOCASE, metric,id', params)]

    def update_sensor(self, sensor_id, sensor: Sensor):
        sensor = Sensor.from_dict(sensor.to_dict())
        with self.database.get_connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            old = conn.execute('SELECT * FROM sensors WHERE id=?', (positive_id(sensor_id),)).fetchone()
            if not old:
                return False
            if (old['device_id'], old['name'], old['metric'], old['unit']) != (sensor.device_id,sensor.name,sensor.metric,sensor.unit):
                if conn.execute('SELECT 1 FROM sensor_readings WHERE sensor_id=? LIMIT 1', (sensor_id,)).fetchone():
                    raise ValueError('Create a new sensor instead of changing the identity or unit of a sensor with readings.')
            cursor = conn.execute('''UPDATE sensors SET device_id=?,name=?,metric=?,unit=?,description=?,
                minimum_value=?,maximum_value=?,enabled=?,updated_at=? WHERE id=?''',
                (sensor.device_id,sensor.name,sensor.metric,sensor.unit,sensor.description,
                 sensor.minimum_value,sensor.maximum_value,int(sensor.enabled),utc_timestamp(),sensor_id))
            return cursor.rowcount == 1

    def delete_sensor(self, sensor_id):
        with self.database.get_connection() as conn:
            return conn.execute('DELETE FROM sensors WHERE id=?',(positive_id(sensor_id),)).rowcount == 1

    def add_reading(self, reading: SensorReading) -> int:
        reading = SensorReading.from_dict(reading.to_dict())
        with self.database.get_connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            row = conn.execute('SELECT * FROM sensors WHERE device_id=? AND name=? AND metric=?',
                (reading.device_id,reading.sensor_name,reading.metric)).fetchone()
            if row:
                sensor = Sensor.from_dict(row)
                validate_reading(reading, sensor)
                reading.sensor_id = sensor.id
            elif reading.source != ReadingSource.MANUAL or reading.sensor_id is not None:
                raise ReadingValidationError('Configure this sensor before acquisition.')
            if reading.source == ReadingSource.MANUAL:
                if reading.acquisition_session_id is not None:
                    raise ReadingValidationError('Manual readings cannot belong to acquisition sessions.')
            else:
                if reading.acquisition_session_id is None:
                    raise ReadingValidationError('Acquired readings require a session.')
                session = conn.execute('SELECT * FROM acquisition_sessions WHERE id=?',
                                      (reading.acquisition_session_id,)).fetchone()
                if not session or session['device_id'] != reading.device_id or session['adapter_type'] != reading.source.value or session['status'] != 'Running':
                    raise ReadingValidationError('Acquisition session does not match the reading.')
            cursor = conn.execute('''INSERT INTO sensor_readings (device_id,sensor_name,metric,value,unit,timestamp,
                sensor_id,acquisition_session_id,source,received_at) VALUES (?,?,?,?,?,?,?,?,?,?)''',
                (reading.device_id,reading.sensor_name,reading.metric,reading.value,reading.unit,reading.timestamp,
                 reading.sensor_id,reading.acquisition_session_id,reading.source.value,reading.received_at))
            if reading.acquisition_session_id is not None:
                AcquisitionRepository.increment_counts(conn, reading.acquisition_session_id, saved=1)
            return cursor.lastrowid

    def get_reading(self, reading_id):
        with self.database.get_connection() as conn:
            row = conn.execute('SELECT * FROM sensor_readings WHERE id=?',(positive_id(reading_id),)).fetchone()
            return SensorReading.from_dict(row) if row else None

    def get_readings(self, device_id=None, sensor_id=None, limit=1000):
        self.database.validate_limit(limit)
        where, params = [], []
        for name, value in (('device_id',device_id),('sensor_id',sensor_id)):
            if value is not None:
                where.append(name+'=?'); params.append(positive_id(value))
        query = 'SELECT * FROM sensor_readings'+(' WHERE '+' AND '.join(where) if where else '')
        with self.database.get_connection() as conn:
            return [SensorReading.from_dict(row) for row in conn.execute(query+' ORDER BY julianday(timestamp) DESC,id DESC LIMIT ?',(*params,limit))]

    def get_all_readings(self, limit=1000):
        return self.get_readings(limit=limit)

    def get_device_readings(self, device_id, limit=1000):
        return self.get_readings(device_id=device_id,limit=limit)

    def delete_reading(self, reading_id):
        # Session counters describe acquisition-time totals, not current history size.
        with self.database.get_connection() as conn:
            return conn.execute('DELETE FROM sensor_readings WHERE id=?',(positive_id(reading_id),)).rowcount == 1
