"""Explicit TCP endpoint checks for registered devices; no subnet scanning."""
from dataclasses import dataclass
import socket
import time
import ipaddress

@dataclass(frozen=True)
class ConnectivityResult:
    status: str
    latency_ms: float | None = None
    detail: str = ''


def check_connectivity(host: str, port: int, timeout: float = 3.0) -> ConnectivityResult:
    """Check a single private IPv4 endpoint. Failure does not prove device offline."""
    try:
        address = ipaddress.IPv4Address(host.strip())
    except (ValueError, AttributeError):
        return ConnectivityResult('Unknown', detail='Enter a private IPv4 address.')
    if not any(address in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        return ConnectivityResult('Unknown', detail='Only private IPv4 endpoints are supported.')
    if type(port) is not int or not 1 <= port <= 65535:
        return ConnectivityResult('Unknown', detail='Configure a valid TCP port.')
    if not 0 < timeout <= 10:
        raise ValueError('Timeout must be between 0 and 10 seconds.')
    start = time.monotonic()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((str(address), port))
        return ConnectivityResult('Online', round((time.monotonic()-start)*1000, 2), 'TCP connection succeeded.')
    except OSError as exc:
        return ConnectivityResult('Unknown', detail=f'TCP connection unsuccessful: {exc}')
