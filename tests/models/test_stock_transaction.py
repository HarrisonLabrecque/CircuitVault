import pytest
from models.stock_transaction import StockTransaction, TransactionType

def test_incoming():
    tx = StockTransaction.create_incoming(1,10,3)
    assert (tx.previous_quantity,tx.quantity_change,tx.new_quantity) == (10,3,13)
    assert tx.transaction_type == TransactionType.IN

def test_outgoing():
    assert StockTransaction.create_outgoing(1,10,3).new_quantity == 7

def test_adjustment():
    assert StockTransaction.create_adjustment(1,10,2).quantity_change == -8

def test_insufficient_stock():
    with pytest.raises(ValueError):
        StockTransaction.create_outgoing(1,2,3)

def test_no_change():
    with pytest.raises(ValueError):
        StockTransaction.create_adjustment(1,2,2)
