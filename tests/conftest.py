import os
import sys
from pathlib import Path
import pytest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

@pytest.fixture
def database(tmp_path, monkeypatch):
    import database.database as module
    path = tmp_path / "test.db"
    original = module.DatabaseManager.__init__
    def isolated_init(self, database_path=None):
        original(self, database_path=path)
    monkeypatch.setattr(module.DatabaseManager, "__init__", isolated_init)
    monkeypatch.setattr(module, "DATABASE_PATH", path)
    db = module.DatabaseManager(database_path=path)
    db.initialize_database()
    return db

@pytest.fixture
def repository(database):
    from database.component_repository import ComponentRepository
    return ComponentRepository(database)

@pytest.fixture
def inventory(repository):
    from services.inventory_service import InventoryService
    return InventoryService(repository)

@pytest.fixture
def csv_service(inventory):
    from services.csv_service import CSVService
    return CSVService(inventory)

@pytest.fixture
def component():
    from models.component import Component
    return Component(name="ESP32", category="Boards", manufacturer="Espressif", part_number="ESP32", quantity=10, minimum_quantity=5, unit_cost=2.50)

@pytest.fixture
def component_id(inventory, component):
    return inventory.add_component(component)
