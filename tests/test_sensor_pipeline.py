"""v0.4.0 core regression tests: no hardware or Qt required."""
import csv
import json
import socket
import sqlite3
import sys
from pathlib import Path
from threading import Event,Thread

import pytest

from database.database import DatabaseManager
from database.migrations import MigrationManager
from database.sensor_repository import SensorRepository
from database.acquisition_repository import AcquisitionRepository
from models.sensor import Sensor
from models.sensor_reading import SensorReading,ReadingSource
from models.acquisition_session import AcquisitionConfig,AcquisitionStatus
from sensors.acquisition_manager import AcquisitionManager
from sensors.base_adapter import BaseAdapter,FrameError
from sensors.data_parser import parse_reading,DataParseError
from sensors.data_validator import ReadingValidationError
from sensors.serial_adapter import SerialAdapter
from sensors.tcp_adapter import TCPAdapter
from services.sensor_service import SensorService
from services.sensor_export_service import SensorExportService


@pytest.fixture
def telemetry_db(tmp_path):
    db=DatabaseManager(tmp_path/'v040.db'); db.initialize_database()
    with db.get_connection() as conn:
        conn.execute("INSERT INTO devices (name,device_type) VALUES ('Test board','ESP32')")
    return db


@pytest.fixture
def sensor_service_v040(telemetry_db):
    service=SensorService(telemetry_db)
    service.add_sensor(Sensor(1,'temperature','temperature','C',minimum_value=-50,maximum_value=100))
    return service


def config(**kwargs):
    return AcquisitionConfig(1,'TCP','127.0.0.1',port=8765,sampling_interval=.05,**kwargs)


def test_schema_4_and_empty_statistics(telemetry_db):
    assert telemetry_db.get_schema_version()==4
    telemetry_db.initialize_database()
    assert telemetry_db.get_sensor_count()==0
    assert telemetry_db.get_acquisition_statistics()['total_sessions']==0
    assert telemetry_db.check_database_integrity()
    assert telemetry_db.check_foreign_key_integrity()==[]


def test_upgrade_3_to_4_preserves_legacy_data(tmp_path):
    db=DatabaseManager(tmp_path/'legacy.db')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE'); db.create_base_tables(conn); db.create_base_indexes(conn)
        manager=MigrationManager(conn)
        for version in (1,2,3):
            manager.migrations[version](); manager.set_schema_version(version)
        conn.execute("INSERT INTO components(name,category,quantity) VALUES ('LED','Optics',3)")
        conn.execute("INSERT INTO devices(name,device_type) VALUES ('Board','ESP32')")
        conn.execute("INSERT INTO sensor_readings(device_id,sensor_name,metric,value,unit) VALUES (1,'legacy','temperature',23,'C')")
        conn.execute("INSERT INTO discovery_sessions(discovery_type) VALUES ('USB')")
    db.initialize_database()
    with db.get_connection() as conn:
        row=conn.execute('SELECT * FROM sensor_readings').fetchone()
        assert row['id']==1 and row['value']==23 and row['source']=='Manual'
        assert row['sensor_id'] is None and row['received_at']==row['timestamp']
        assert conn.execute('SELECT quantity FROM components').fetchone()[0]==3
        assert conn.execute('SELECT COUNT(*) FROM discovery_sessions').fetchone()[0]==1
    assert db.get_schema_version()==4
    assert db.check_foreign_key_integrity()==[]


def test_manual_readings_and_sensor_definition(sensor_service_v040):
    service=sensor_service_v040
    reading=SensorReading(1,'temperature','temperature',25,'C')
    key=service.add_manual_reading(reading)
    stored=service.repository.get_reading(key)
    assert stored.sensor_id==1 and stored.source==ReadingSource.MANUAL
    assert stored.value==25
    assert service.add_manual_reading(SensorReading(1,'legacy','voltage',3.3,'V'))>0
    assert service.database.get_sensor_reading_count()==2
    sensor=service.repository.get_sensor(1)
    sensor.unit='F'
    with pytest.raises(ValueError): service.update_sensor(1,sensor)
    assert service.delete_sensor(1)
    assert service.repository.get_reading(key).sensor_id is None


@pytest.mark.parametrize('bad',[True,float('nan'),float('inf'),'NaN','abc'])
def test_nonfinite_and_boolean_rejected(bad):
    with pytest.raises(ValueError): SensorReading(1,'t','temp',bad,'C')


def test_json_and_csv_parsers():
    reading=parse_reading(b'{"sensor_name":"t","metric":"temp","value":21,"unit":"C"}',device_id=1,source='Manual')
    assert reading.value==21
    assert parse_reading('t,temp,22,C',device_id=1,source='Manual',data_format='CSV').value==22
    with pytest.raises(DataParseError): parse_reading('{"sensor_name":"t","metric":"temp","value":3,"device_id":2}',device_id=1,source='Manual')
    with pytest.raises(DataParseError): parse_reading(b'bad',device_id=1,source='Manual')


def test_limits_and_unit_checks(sensor_service_v040):
    service=sensor_service_v040
    for value,unit in [(110,'C'),(21,'F')]:
        with pytest.raises(ReadingValidationError): service.add_manual_reading(SensorReading(1,'temperature','temperature',value,unit))
    assert service.database.get_sensor_reading_count()==0


def test_session_device_and_source_consistency(sensor_service_v040):
    service=sensor_service_v040
    session=service.acquisition_repository.create_session(config())
    with pytest.raises(ReadingValidationError):
        service.repository.add_reading(SensorReading(1,'temperature','temperature',20,'C',source='Serial',acquisition_session_id=session.id))
    with pytest.raises(ReadingValidationError):
        service.repository.add_reading(SensorReading(1,'unknown','temperature',20,'C',source='TCP',acquisition_session_id=session.id))
    assert service.acquisition_repository.get_session(session.id).readings_saved==0
    service.acquisition_repository.finish_session(session.id,'Cancelled')


class FakeAdapter(BaseAdapter):
    def __init__(self,chunks):
        super().__init__(); self.chunks=iter(chunks); self.closed=False
    def open(self): pass
    def _read_chunk(self):
        try: return next(self.chunks)
        except StopIteration: raise EOFError()
    def close(self): self.closed=True


def test_partial_frames_and_multiple_frames():
    adapter=FakeAdapter([b'a',b'b\r\nc\n',b'd\n'])
    assert adapter.read_line() is None
    assert adapter.read_line()==b'ab'
    assert adapter.read_line()==b'c'
    assert adapter.read_line()==b'd'


def test_oversize_frame_recovery():
    adapter=FakeAdapter([b'x'*8193,b'ignored\nok\n'])
    with pytest.raises(FrameError): adapter.read_line()
    assert adapter.read_line() is None
    assert adapter.read_line()==b'ok'


def test_acquisition_saves_and_rejects(sensor_service_v040):
    service=sensor_service_v040
    adapter=FakeAdapter([b'{"sensor_name":"temperature","metric":"temperature","value":21,"unit":"C"}\ninvalid\n'])
    manager=AcquisitionManager(service.repository,service.acquisition_repository,lambda c:adapter)
    readings=[]
    result=manager.run(config(),reading_callback=readings.append)
    assert result.status==AcquisitionStatus.COMPLETED
    assert (result.readings_received,result.readings_saved,result.readings_rejected)==(2,1,1)
    assert readings[0].value==21 and adapter.closed and not manager.is_running
    assert service.database.get_acquisition_statistics()['total_readings_saved']==1


def test_prestart_cancellation(sensor_service_v040):
    service=sensor_service_v040; stop=Event(); stop.set()
    def no_adapter(_): raise AssertionError('Should not open adapter')
    manager=AcquisitionManager(service.repository,service.acquisition_repository,no_adapter)
    result=manager.run(config(),stop_event=stop)
    assert result.status==AcquisitionStatus.CANCELLED
    assert not manager.is_running


def test_failed_open_releases_manager(sensor_service_v040):
    service=sensor_service_v040
    class FailedAdapter(FakeAdapter):
        def open(self): raise OSError('simulated port error')
    adapter=FailedAdapter([])
    manager=AcquisitionManager(service.repository,service.acquisition_repository,lambda c:adapter)
    result=manager.run(config())
    assert result.status==AcquisitionStatus.FAILED and adapter.closed and not manager.is_running
    assert result.error_message=='simulated port error'


def test_tcp_loopback_adapter():
    # A private, ephemeral loopback connection; no external hosts or port scans.
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1',0)); listener.listen(1); listener.settimeout(2)
        port=listener.getsockname()[1]
        def serve():
            conn,_=listener.accept()
            with conn: conn.sendall(b'first\nsecond\n')
        worker=Thread(target=serve,daemon=True); worker.start()
        adapter=TCPAdapter(AcquisitionConfig(1,'TCP','127.0.0.1',port=port))
        try:
            adapter.open()
            lines=[]
            for _ in range(20):
                line=adapter.read_line()
                if line is not None: lines.append(line)
                if len(lines)==2: break
            assert lines==[b'first',b'second']
            with pytest.raises(EOFError): adapter.read_line()
        finally: adapter.close(); worker.join(3)


def test_mock_serial(monkeypatch):
    class FakeSerial:
        def __init__(self,**kwargs): self.in_waiting=2; self.closed=False
        def read(self,n): return b'x\n'
        def close(self): self.closed=True
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules,'serial',SimpleNamespace(Serial=FakeSerial))
    adapter=SerialAdapter(AcquisitionConfig(1,'Serial','COM1'))
    adapter.open(); serial_obj=adapter._serial
    assert adapter.read_line()==b'x'
    adapter.close(); assert serial_obj.closed


def test_export_and_backup(sensor_service_v040,tmp_path):
    service=sensor_service_v040
    service.add_manual_reading(SensorReading(1,'=formula','voltage',3.3,'V'))
    path=tmp_path/'readings.csv'; exporter=SensorExportService(service)
    assert exporter.export_readings(path)==1
    with path.open(encoding='utf-8-sig',newline='') as handle:
        assert next(csv.DictReader(handle))['sensor_name']=="'=formula"
    with pytest.raises(FileExistsError): exporter.export_readings(path)
    backup=service.database.backup_database(tmp_path/'backup.db')
    with sqlite3.connect(backup) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert conn.execute('PRAGMA user_version').fetchone()[0]==4


def test_ros2_reserved(sensor_service_v040):
    result=sensor_service_v040.acquire(AcquisitionConfig(1,'ROS2','test_topic'))
    assert result.status==AcquisitionStatus.FAILED and 'future version' in result.error_message
