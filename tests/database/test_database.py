def test_schema(database):
    assert database.get_schema_version() == 3
    with database.get_connection() as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {'devices', 'discovery_sessions', 'discovery_records', 'components', 'sensor_readings', 'projects', 'stock_transactions'} <= tables
        assert conn.execute('PRAGMA foreign_keys').fetchone()[0] == 1

def test_initialization_idempotent(database):
    database.initialize_database()
    assert database.get_schema_version() == 3

def test_empty_statistics(database):
    stats = database.get_device_statistics()
    for key in ('total_devices', 'online_devices', 'offline_devices', 'unknown_devices'):
        assert stats[key] == 0
    assert database.get_discovery_statistics()['total_sessions'] == 0

def test_backup(database, tmp_path):
    import sqlite3
    path = database.backup_database(tmp_path / 'backup.db')
    with sqlite3.connect(path) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
