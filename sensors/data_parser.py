"""Parse one UTF-8 telemetry line. The selected registered device is authoritative."""
import csv
import json
from models.sensor import utc_timestamp
from models.sensor_reading import SensorReading


class DataParseError(ValueError):
    pass


def parse_reading(line, *, device_id, source, session_id=None, data_format='JSON'):
    try:
        if isinstance(line, bytes):
            line = line.decode('utf-8', errors='strict')
        if not isinstance(line, str) or len(line) > 8192:
            raise ValueError('Invalid frame length.')
        if data_format == 'JSON':
            data = json.loads(line)
            if not isinstance(data, dict):
                raise ValueError('JSON frame must be an object.')
        elif data_format == 'CSV':
            fields = next(csv.reader([line], strict=True))
            if len(fields) not in (4,5):
                raise ValueError('CSV requires sensor_name,metric,value,unit[,timestamp].')
            data = dict(zip(('sensor_name','metric','value','unit','timestamp'),fields))
        else:
            raise ValueError('Unsupported format.')
        if 'device_id' in data and data['device_id'] != device_id:
            raise ValueError('Payload device ID conflicts with selected device.')
        return SensorReading(device_id=device_id,sensor_name=data['sensor_name'],metric=data['metric'],
                             value=data['value'],unit=data.get('unit',''),timestamp=data.get('timestamp') or utc_timestamp(),
                             received_at=utc_timestamp(),source=source,acquisition_session_id=session_id)
    except (ValueError, TypeError, KeyError, csv.Error, StopIteration, RecursionError) as error:
        raise DataParseError(str(error)) from error
