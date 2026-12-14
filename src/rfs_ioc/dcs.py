"""Dante TCP command client, reconstructed from the exported LabVIEW VIs."""
from __future__ import annotations

from decimal import Decimal
import math
import socket
import struct
import threading
import time

from .catalog import IO_INPUTS, profile


class DCSProtocolError(ConnectionError):
    pass


def command_text(element, name, value, console=190):
    """Only known writable PVs; no arbitrary commands or numeric raw conversion."""
    _, dac, digital = profile(element)
    if not isinstance(console, int) or not 0 <= console <= 999:
        raise ValueError('DCS console must be an integer from 0 to 999')
    if name.endswith('_SP') and name[:-3] in dac:
        channel, service = name[:-3], 'SETT'
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('setpoint must be finite')
        # Decimal notation, independent of locale; preserve float precision.
        argument = format(Decimal(str(number)), 'f')
    elif name.startswith('C_') and name[2:] in set(digital) - IO_INPUTS:
        channel, service = name[2:], 'SWTC'
        if value not in (0, 1):
            raise ValueError('boolean value must be 0 or 1')
        argument = 'ON' if value else 'OFF'
    else:
        raise PermissionError(f'{name} is not a writable DCS channel')
    return f'{console:03d} {service} {element} {channel:8s},{argument}'


def tune_text(element, console=190):
    profile(element)
    if not isinstance(console, int) or not 0 <= console <= 999:
        raise ValueError('DCS console must be an integer from 0 to 999')
    return f'{console:03d} TUNE {element} 100000'


class DCSClient:
    """One connection per exchange; no retries, including ambiguous timeouts.

    LabVIEW Type Cast uses big-endian integers. Transaction/unit IDs are zero
    as in the original console. A reply acknowledges enqueue, never hardware.
    """

    def __init__(self, host, port=6342, timeout=3.0):
        if not host or not 1 <= int(port) <= 65535:
            raise ValueError('DCS host and valid port are required')
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError('DCS timeout must be positive and finite')
        self.address = (host, int(port))
        self.timeout = float(timeout)
        self._lock = threading.Lock()

    def send(self, text):
        payload = text.encode('ascii')
        packet = struct.pack('>IIII', 4 + len(payload), 0, 0, 2) + payload
        with self._lock:
            deadline = time.monotonic() + self.timeout

            def remaining():
                seconds = deadline - time.monotonic()
                if seconds <= 0:
                    raise TimeoutError('DCS exchange timed out; execution unknown')
                return seconds

            with socket.create_connection(self.address, timeout=remaining()) as sock:
                sock.settimeout(remaining())
                sock.sendall(packet)

                def receive(size):
                    data = bytearray()
                    while len(data) < size:
                        sock.settimeout(remaining())
                        chunk = sock.recv(size - len(data))
                        if not chunk:
                            raise DCSProtocolError('DCS connection closed before complete reply')
                        data.extend(chunk)
                    return bytes(data)

                length, transaction, unit = struct.unpack('>III', receive(12))
                if not 4 <= length <= 65536:
                    raise DCSProtocolError(f'invalid DCS reply length: {length}')
                body = receive(length)
                if transaction != 0 or unit != 0:
                    raise DCSProtocolError('DCS reply identifiers do not match request')
                if body != struct.pack('>I', 2):
                    raise DCSProtocolError('unexpected DCS reply code or payload')
