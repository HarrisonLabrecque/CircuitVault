from unittest.mock import patch
from network.connectivity_checker import check_connectivity

def test_success():
    with patch('network.connectivity_checker.socket.socket') as factory:
        result = check_connectivity('192.168.0.12', 22)
        factory.return_value.__enter__.return_value.connect.assert_called_once_with(('192.168.0.12',22))
        assert result.status == 'Online'
        assert result.latency_ms >= 0

def test_timeout():
    with patch('network.connectivity_checker.socket.socket') as factory:
        factory.return_value.__enter__.return_value.connect.side_effect = TimeoutError()
        assert check_connectivity('192.168.0.12',22).status == 'Unknown'

def test_invalid():
    with patch('network.connectivity_checker.socket.socket') as factory:
        for host, port in [('8.8.8.8',22), ('192.168.0.12',None), ('invalid',22)]:
            assert check_connectivity(host,port).status == 'Unknown'
        factory.assert_not_called()
