def test_required_columns(database):
    with database.get_connection() as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(components)")}
        assert {"unit_cost", "minimum_quantity", "supplier", "updated_at"} <= columns
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='stock_transactions'").fetchone()

def test_reinitialization_preserves_records(database, repository, component):
    cid = repository.add_component(component)
    database.initialize_database()
    assert repository.get_component(cid).quantity == 10
    assert database.get_schema_version() == 2

def test_newer_schema_rejected(database):
    import pytest
    with database.get_connection() as conn:
        conn.execute("PRAGMA user_version=999")
    with pytest.raises(Exception):
        database.initialize_database()
