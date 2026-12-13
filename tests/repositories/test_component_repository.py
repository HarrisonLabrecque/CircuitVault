import pytest
from database.component_repository import DuplicateComponentError

def test_crud(repository, component):
    cid = repository.add_component(component)
    saved = repository.get_component(cid)
    assert saved.name == component.name
    saved.supplier = "Supplier A"
    assert repository.update_component(cid,saved)
    assert repository.get_component(cid).supplier == "Supplier A"
    assert repository.delete_component(cid)
    assert repository.get_component(cid) is None

def test_duplicate(repository, component):
    repository.add_component(component)
    with pytest.raises(DuplicateComponentError):
        repository.add_component(component)

def test_search(repository, component_id):
    assert len(repository.search_components("esp32")) == 1
    assert not repository.search_components("missing")

def test_stock_history(repository, component_id):
    repository.add_stock(component_id,3)
    repository.remove_stock(component_id,2)
    assert repository.get_component(component_id).quantity == 11
    assert len(repository.get_stock_transactions(component_id)) == 3

def test_failed_removal_atomic(repository, component_id):
    before = len(repository.get_stock_transactions(component_id))
    with pytest.raises(ValueError):
        repository.remove_stock(component_id,100)
    assert repository.get_component(component_id).quantity == 10
    assert len(repository.get_stock_transactions(component_id)) == before
