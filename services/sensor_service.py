"""Application facade for sensor configuration, history and acquisition."""
from database.database import DatabaseManager
from database.sensor_repository import SensorRepository
from database.acquisition_repository import AcquisitionRepository
from sensors.acquisition_manager import AcquisitionManager
from models.sensor_reading import SensorReading, ReadingSource


class SensorService:
    def __init__(self, database=None, sensor_repository=None, acquisition_repository=None, manager=None):
        self.database = database or DatabaseManager()
        self.repository = sensor_repository or SensorRepository(self.database)
        self.acquisition_repository = acquisition_repository or AcquisitionRepository(self.database)
        self.manager = manager or AcquisitionManager(self.repository,self.acquisition_repository)

    def get_devices(self):
        with self.database.get_connection() as conn:
            return [dict(row) for row in conn.execute('SELECT * FROM devices ORDER BY name COLLATE NOCASE,id')]

    def get_sensors(self, device_id=None, enabled_only=False):
        return self.repository.get_all_sensors(device_id,enabled_only)

    def add_sensor(self,sensor):
        return self.repository.add_sensor(sensor)

    def update_sensor(self,sensor_id,sensor):
        return self.repository.update_sensor(sensor_id,sensor)

    def delete_sensor(self,sensor_id):
        return self.repository.delete_sensor(sensor_id)

    def add_manual_reading(self,reading):
        if reading.source != ReadingSource.MANUAL:
            raise ValueError('Expected a manual reading.')
        return self.repository.add_reading(reading)

    def get_readings(self,device_id=None,sensor_id=None,limit=1000):
        return self.repository.get_readings(device_id,sensor_id,limit)

    def delete_reading(self,reading_id):
        return self.repository.delete_reading(reading_id)

    def acquire(self,config,**kwargs):
        if not self.get_sensors(config.device_id,enabled_only=True):
            raise ValueError('Configure at least one enabled sensor for this device.')
        return self.manager.run(config,**kwargs)

    def get_dashboard_data(self):
        return self.database.get_sensor_dashboard_data()
