"""
CircuitVault - Shared Pytest Configuration
Version: 0.3.0

Preserves original v0.2.0 inventory fixtures and adds
v0.3.0 device discovery fixtures.

Runtime verification pending.
"""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]),
)


# ============================================================
# DATABASE FIXTURES
# ============================================================

@pytest.fixture
def database(tmp_path, monkeypatch):
    import database.database as module

    path = tmp_path / "test.db"

    original = module.DatabaseManager.__init__

    def isolated_init(self, database_path=None):
        original(self, database_path=path)

    monkeypatch.setattr(
        module.DatabaseManager,
        "__init__",
        isolated_init,
    )

    monkeypatch.setattr(
        module,
        "DATABASE_PATH",
        path,
    )

    db = module.DatabaseManager(database_path=path)
    db.initialize_database()

    return db


# ============================================================
# INVENTORY FIXTURES - V0.2.0
# ============================================================

@pytest.fixture
def repository(database):
    from database.component_repository import ComponentRepository

    return ComponentRepository(database)


@pytest.fixture
def component_repository(repository):
    return repository


@pytest.fixture
def inventory(repository):
    from services.inventory_service import InventoryService

    return InventoryService(repository)


@pytest.fixture
def inventory_service(inventory):
    return inventory


@pytest.fixture
def csv_service(inventory):
    from services.csv_service import CSVService

    return CSVService(inventory)


@pytest.fixture
def component():
    from models.component import Component

    return Component(
        name="ESP32",
        category="Boards",
        manufacturer="Espressif",
        part_number="ESP32",
        quantity=10,
        minimum_quantity=5,
        unit_cost=2.50,
    )


@pytest.fixture
def sample_component(component):
    return component


@pytest.fixture
def component_id(inventory, component):
    return inventory.add_component(component)


# ============================================================
# DEVICE DISCOVERY FIXTURES - V0.3.0
# ============================================================

@pytest.fixture
def devices(database):
    from database.device_repository import DeviceRepository

    return DeviceRepository(database)


@pytest.fixture
def device_repository(devices):
    return devices


@pytest.fixture
def history(database):
    from database.discovery_repository import DiscoveryRepository

    return DiscoveryRepository(database)


@pytest.fixture
def discovery_repository(history):
    return history


@pytest.fixture
def discovery_service(database, devices, history):
    from services.discovery_service import DiscoveryService

    return DiscoveryService(
        database=database,
        device_repository=devices,
        discovery_repository=history,
    )