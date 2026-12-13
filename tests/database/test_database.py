def test_schema_version(database):
    assert database.get_schema_version() == 2

def test_foreign_keys_enabled(database):
    with database.get_connection() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1

def test_empty_inventory(database):
    stats = database.get_inventory_statistics()
    assert stats["total_components"] == 0
    assert stats["total_quantity"] == 0

def test_rollback(database):
    import pytest
    with pytest.raises(RuntimeError):
        with database.get_connection() as conn:
            conn.execute("INSERT INTO components(name,category) VALUES ('Test','Boards')")
            raise RuntimeError("rollback")
    assert database.get_inventory_statistics()["total_components"] == 0
