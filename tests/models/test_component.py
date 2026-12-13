import pytest
from decimal import Decimal
from models.component import Component

def test_value(component):
    assert component.total_value == Decimal("25.00")

@pytest.mark.parametrize("quantity,status", [(0,"Out of Stock"),(5,"Low Stock"),(6,"In Stock")])
def test_status(quantity,status):
    assert Component(name="X",category="IC",quantity=quantity,minimum_quantity=5).stock_status == status

@pytest.mark.parametrize("fields", [{"quantity":-1},{"minimum_quantity":-1},{"unit_cost":-1},{"unit_cost":float("nan")},{"quantity":True},{"name":" "}])
def test_invalid(fields):
    data = dict(name="X",category="IC")
    data.update(fields)
    with pytest.raises((ValueError,TypeError)):
        Component(**data)

def test_roundtrip(component):
    assert Component.from_dict(component.to_dict()) == component
