"""Local fake Devil only: these tests never connect to the plant."""
from contextlib import contextmanager
import socket
import struct
import threading
import time
from types import SimpleNamespace

import pytest

from rfs_ioc.dcs import DCSClient, DCSProtocolError, command_text
from rfs_ioc.driver import MemcachedDriver, make_dcs
from test_driver import Cache


def receive(sock, size):
    data = b''
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError('test client closed')
        data += chunk
    return data


@contextmanager
def devil(reply=None, delay=0, fragmented=False):
    requests, failures = [], []
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        listener.settimeout(2)

        def serve():
            try:
                with listener.accept()[0] as conn:
                    conn.settimeout(2)
                    header = receive(conn, 12)
                    length = struct.unpack('>I', header[:4])[0]
                    requests.append(header + receive(conn, length))
                    if delay:
                        time.sleep(delay)
                        return
                    data = reply if reply is not None else bytes.fromhex('00000004000000000000000000000002')
                    for part in ([data[i:i+1] for i in range(len(data))] if fragmented else [data]):
                        conn.sendall(part)
            except Exception as exc:
                failures.append(exc)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            yield DCSClient(*listener.getsockname(), timeout=0.15 if delay else 1), requests
        finally:
            thread.join(3)
            assert not thread.is_alive()
            assert not failures


@pytest.mark.parametrize('name,value,expected', [
    ('C_RFOnOff', 1, '190 SWTC RFSA1001 RFOnOff ,ON'),
    ('C_TnrUp', 0, '190 SWTC RFSA1001 TnrUp   ,OFF'),
    ('RFLevRef_SP', 1.25, '190 SETT RFSA1001 RFLevRef,1.25'),
    ('AbsPhsR_SP', -1e-7, '190 SETT RFSA1001 AbsPhsR ,-0.0000001'),
])
def test_wire_packet_and_fragmented_reply(name, value, expected):
    text = command_text('RFSA1001', name, value)
    assert text == expected
    with devil(fragmented=True) as (client, requests):
        client.send(text)
    # Independent byte-level expectation: length excludes the first 12 bytes.
    assert requests == [(len(expected) + 4).to_bytes(4, 'big') + b'\0' * 8 + b'\0\0\0\x02' + expected.encode('ascii')]


@pytest.mark.parametrize('name,value', [
    ('C_PLCAllar', 1), ('C_RFOnOff', 2), ('RFLevRef_SP', float('nan')),
    ('RFLevRef_SP', float('inf')), ('BeamPhs_SP', 1), ('C_Evil,ON', 1),
])
def test_reject_invalid_commands(name, value):
    with pytest.raises((ValueError, PermissionError)):
        command_text('RFSA1001', name, value)


@pytest.mark.parametrize('reply', [
    b'', b'\0' * 7,
    struct.pack('>III', 3, 0, 0),
    struct.pack('>III', 0xFFFFFFFF, 0, 0),
    struct.pack('>IIII', 4, 1, 0, 2),
    struct.pack('>IIII', 4, 0, 1, 2),
    struct.pack('>IIII', 4, 0, 0, 255),
    struct.pack('>III', 4, 0, 0) + b'\0\0',
    struct.pack('>IIII', 5, 0, 0, 2) + b'x',
])
def test_bad_reply_no_retry(reply):
    with devil(reply=reply) as (client, requests):
        with pytest.raises(DCSProtocolError):
            client.send('190 SWTC RFSA1001 RFOnOff ,OFF')
    assert len(requests) == 1


def test_timeout_no_retry():
    with devil(delay=0.3) as (client, requests):
        with pytest.raises((TimeoutError, socket.timeout)):
            client.send('190 SWTC RFSA1001 RFOnOff ,OFF')
    assert len(requests) == 1


def test_driver_write_does_not_change_cache_readback():
    cache = Cache()
    with devil() as (client, requests):
        driver = MemcachedDriver(cache, 'RFSA1001', dcs=client)
        driver.connect()
        before = driver.read(['RFLevRef'])['RFLevRef']
        driver.write('RFLevRef_SP', 17.5)
        result = driver.read(['RFLevRef', 'RFLevRef_SP', 'CommandStatus', 'CommandsEnabled'])
    assert result == dict(RFLevRef=before, RFLevRef_SP=before,
                          CommandStatus='Queued; HW not verified', CommandsEnabled=1)
    assert len(requests) == 1
    assert cache.calls == ['RFSA1001_DYN'] * 2


def test_command_error_survives_telemetry_and_next_write_recovers():
    class Transport:
        failed = True

        def send(self, text):
            if self.failed:
                raise TimeoutError('no DCS reply')

    transport = Transport()
    driver = MemcachedDriver(Cache(), 'RFSA1001', dcs=transport)
    driver.connect()
    with pytest.raises(TimeoutError):
        driver.write('C_RFOnOff', 0)
    for _ in range(2):
        values = driver.read(['CommandStatus', 'CommandError', 'RFLevel'])
        assert values['CommandStatus'] == 'Failed; execution unknown'
        assert values['CommandError'] == 'no DCS reply'
        assert driver.connected
    transport.failed = False
    driver.write('C_RFOnOff', 0)
    assert driver.read(['CommandError']) == {'CommandError': ''}


def test_ring_analog_feedback_and_console():
    assert command_text('RFSEL001', 'RfFbkOn_SP', 5, 191) == '191 SETT RFSEL001 RfFbkOn ,5.0'
    with pytest.raises(PermissionError):
        command_text('RFSA1001', 'RfFbkOn_SP', 5)


def test_configuration_and_polling_never_connect_to_devil(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('unexpected DCS connection')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    assert make_dcs(SimpleNamespace()) is None
    with pytest.raises(ValueError):
        make_dcs(SimpleNamespace(dcs_enabled=True))
    with pytest.raises(ValueError):
        make_dcs(SimpleNamespace(dcs_enabled=True, dcs_server='localhost', dcs_console=-1))
    client = make_dcs(SimpleNamespace(dcs_enabled=True, dcs_server='localhost'))
    driver = MemcachedDriver(Cache(), 'RFSA1001', dcs=client)
    with pytest.raises(ConnectionError):
        driver.write('C_RFOnOff', 1)
    driver.connect()
    for _ in range(3):
        assert driver.read(['CommandsEnabled']) == {'CommandsEnabled': 1}
    driver.close()
