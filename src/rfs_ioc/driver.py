"""iocmng drivers: memcached is a read-only telemetry transport, not DCS."""
from __future__ import annotations

import math
import time

from .catalog import channels, profile
from .codec import DatasetError, decode_dynamic, decode_static


def element_for(device):
    element = device.element or device.name
    profile(element)
    return element


class SimulationDriver:
    """UI demonstration only; does not model RF physics or hardware interlocks."""

    def __init__(self, element='RFSA1001'):
        self.connected = False
        self.metadata = {c['name']: c for c in channels(element)}
        self.values = {name: 0 for name in self.metadata}
        self.values.update(Simulation=1, CommandsEnabled=1, OnLine=1, Remote=1, ElementName=element)
        adc, dac, _ = profile(element)
        for i, name in enumerate(adc + dac):
            self.values[name] = (i + 1) * 0.25
            self.values[name + '_Raw'] = 100 + i
            if name in dac:
                self.values[name + '_SP'] = self.values[name]

    def connect(self):
        self.connected = True

    def close(self):
        self.connected = False

    def _require_connection(self):
        if not self.connected:
            raise ConnectionError('driver is disconnected')

    def read(self, names):
        self._require_connection()
        self.values['LastReadTime'] = time.time()
        return {name: self.values[name] for name in names}

    def write(self, name, value):
        self._require_connection()
        if name not in self.metadata or self.metadata[name]['access'] != 'rw':
            raise PermissionError(f'{name} is not writable')
        if self.metadata[name]['type'] == 'bool':
            if value not in (0, 1):
                raise ValueError('boolean value must be 0 or 1')
        elif not math.isfinite(float(value)):
            raise ValueError('setpoint must be finite')
        self.values[name] = value
        if name.startswith('C_'):
            self.values[name[2:]] = value
        elif name.endswith('_SP'):
            self.values[name[:-3]] = value
        # A simulated ResetPLC does not claim to clear an actual interlock.

    def command(self, name):
        raise ValueError(f'No sequence is defined for {name}; use channel writes')


class MemcachedDriver:
    """Fetch and decode the dynamic fork once per polling cycle.

    The PDF has no producer timestamp: LastReadTime measures successful cache
    retrieval, never the age of the producer's measurement. No writes to cache.
    """

    def __init__(self, client, element, dynamic_key=None, static_key=None, byte_order='big'):
        profile(element)
        self.client, self.element = client, element
        self.dynamic_key = dynamic_key or element + '_DYN'
        self.static_key, self.byte_order = static_key, byte_order
        self.static = None
        self.connected = False

    def connect(self):
        self.client.version()
        if self.static_key:
            data = self.client.get(self.static_key)
            if data is None:
                raise DatasetError(f'missing memcached key: {self.static_key}')
            self.static = decode_static(data, self.element, self.byte_order)
        self.connected = True

    def close(self):
        self.connected = False
        self.static = None
        self.client.close()

    def read(self, names):
        if not self.connected:
            raise ConnectionError('driver is disconnected')
        data = self.client.get(self.dynamic_key)
        if data is None:
            raise DatasetError(f'missing memcached key: {self.dynamic_key}')
        values = decode_dynamic(data, self.element, self.byte_order).values()
        values.update(Simulation=0, CommandsEnabled=0, LastReadTime=time.time())
        return {name: values[name] for name in names}

    def write(self, name, value):
        raise PermissionError('DCS command transport not configured; real IOC is read-only')

    def command(self, name):
        raise PermissionError('DCS sequences require the documented command/acknowledgement protocol')


def make_driver(device):
    element = element_for(device)
    if device.simulate:
        return SimulationDriver(element)
    if not device.server:
        raise ValueError('server is required in real mode')
    from pymemcache.client.base import Client
    client = Client((device.server, device.port), connect_timeout=device.timeout,
                    timeout=device.timeout, no_delay=True, ignore_exc=False)
    return MemcachedDriver(client, element, device.dynamic_key, device.static_key, device.byte_order)
