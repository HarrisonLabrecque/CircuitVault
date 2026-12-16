"""Export a consistent bounded history selection without spreadsheet formulas."""
import csv
from pathlib import Path


class SensorExportService:
    FIELDS = ('id','device_id','sensor_id','sensor_name','metric','value','unit','timestamp',
              'received_at','source','acquisition_session_id')

    def __init__(self,sensor_service):
        self.service = sensor_service

    @staticmethod
    def safe_cell(value):
        if isinstance(value,str) and (value.startswith(('\t','\r','\n')) or value.lstrip().startswith(('=','+','-','@'))):
            return "'"+value
        return value

    def export_readings(self,file_path,device_id=None,sensor_id=None,limit=10000,overwrite=False):
        rows = self.service.get_readings(device_id,sensor_id,limit)
        path = Path(file_path)
        with path.open('w' if overwrite else 'x',encoding='utf-8-sig',newline='') as handle:
            writer = csv.DictWriter(handle,fieldnames=self.FIELDS)
            writer.writeheader()
            for reading in reversed(rows):
                data = reading.to_dict()
                writer.writerow({key:self.safe_cell(data[key]) for key in self.FIELDS})
        return len(rows)
