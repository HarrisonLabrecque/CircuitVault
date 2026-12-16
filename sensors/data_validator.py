"""Validate readings against an explicitly configured sensor."""
from models.sensor_reading import SensorReading
from models.sensor import Sensor


class ReadingValidationError(ValueError):
    pass


def validate_reading(reading: SensorReading, sensor: Sensor) -> None:
    if not sensor.enabled:
        raise ReadingValidationError('Sensor is disabled.')
    if (reading.device_id, reading.sensor_name, reading.metric, reading.unit) != (
        sensor.device_id, sensor.name, sensor.metric, sensor.unit
    ):
        raise ReadingValidationError('Sensor identity or unit does not match configuration.')
    if reading.sensor_id is not None and reading.sensor_id != sensor.id:
        raise ReadingValidationError('Sensor ID does not match configuration.')
    if sensor.minimum_value is not None and reading.value < sensor.minimum_value:
        raise ReadingValidationError('Reading below configured minimum.')
    if sensor.maximum_value is not None and reading.value > sensor.maximum_value:
        raise ReadingValidationError('Reading above configured maximum.')
