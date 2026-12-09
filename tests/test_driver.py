import pytest
import struct

from rfs_ioc.catalog import channels
from rfs_ioc.codec import DatasetError
from rfs_ioc.driver import MemcachedDriver, SimulationDriver
from test_codec import packet


class Cache:
    def __init__(self):
        self.payload = packet()
        self.calls = []

    def version(self):
        return b'1.6'

    def get(self, key):
        self.calls.append(key)
        return self.payload

    def close(self):
        self.calls.append('close')


def test_one_get_per_cycle_and_no_cache_writes():
    cache = Cache()
    driver = MemcachedDriver(cache, 'RFSA1001')
    driver.connect()
    result = driver.read([c['name'] for c in channels()])
    assert cache.calls == ['RFSA1001_DYN']
    assert result['BeamPhs'] == 0.125
    assert result['Simulation'] == result['CommandsEnabled'] == 0
    assert result['LastReadTime'] > 0
    with pytest.raises(PermissionError, match='DCS'):
        driver.write('C_RFOnOff', 1)
    assert cache.calls == ['RFSA1001_DYN']


def test_missing_invalid_recovered_data():
    cache = Cache()
    driver = MemcachedDriver(cache, 'RFSA1001')
    driver.connect()
    for bad in (None, b'', packet()[:-1]):
        cache.payload = bad
        with pytest.raises(DatasetError):
            driver.read(['RFLevel'])
    driver.close()
    with pytest.raises(ConnectionError):
        driver.read(['RFLevel'])
    cache.payload = packet()
    driver.connect()
    assert driver.read(['RFLevel'])['RFLevel'] == 4.125


def test_network_timeout_propagates():
    cache = Cache()
    def timeout(key):
        raise TimeoutError('timed out')
    cache.get = timeout
    driver = MemcachedDriver(cache, 'RFSA1001')
    driver.connect()
    with pytest.raises(TimeoutError):
        driver.read(['RFLevel'])


def test_real_nonfinite_power_channels_keep_connection_and_other_values():
    cache = Cache()
    data = bytearray(cache.payload)
    for offset, value in [(120, float('inf')), (144, -float('inf')), (168, float('inf'))]:
        struct.pack_into('>dd', data, offset, value, value)
    cache.payload = bytes(data)
    driver = MemcachedDriver(cache, 'RFSA1001')
    driver.connect()
    for _ in range(3):
        values = driver.read(['RFFrw', 'RFLevel', 'RFRvrsm', 'BeamPhs', 'LastReadTime'])
        assert values['RFFrw'] == float('inf')
        assert values['RFLevel'] == -float('inf')
        assert values['RFRvrsm'] == float('inf')
        assert values['BeamPhs'] == 0.125
        assert driver.connected
    assert cache.calls == ['RFSA1001_DYN'] * 3


@pytest.mark.parametrize('element', ['RFSA1001', 'RFSEL001', 'RFSPS001'])
def test_simulation_catalog_and_write_readback(element):
    driver = SimulationDriver(element)
    driver.connect()
    assert len(driver.read([c['name'] for c in channels(element)])) == len(channels(element))
    driver.write('C_RFOnOff', 1)
    driver.write('RFLevRef_SP', 2.5)
    assert driver.read(['RFOnOff', 'RFLevRef']) == {'RFOnOff': 1, 'RFLevRef': 2.5}
    with pytest.raises(PermissionError):
        driver.write('RFLevel', 1)
    with pytest.raises(ValueError):
        driver.write('C_RFOnOff', 2)
    with pytest.raises(ValueError):
        driver.write('RFLevRef_SP', float('nan'))
