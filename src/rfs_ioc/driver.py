"""iocmng drivers: memcached is a read-only telemetry transport, not DCS."""
from __future__ import annotations

import math
import time
import logging

from .catalog import SEQUENCES, channels, profile
from .codec import DatasetError, decode_dynamic, decode_static
from .dcs import DCSClient, command_text, tune_text
from .start import StartSequence

log = logging.getLogger(__name__)


def command_diagnostics():
    return dict(CommandStatus='No command', CommandError='', LastCommand='', LastCommandTime=0.0)


def run_sequence(driver, name, diagnostics, simulated=False):
    """Runs in iocmng's single driver worker, so writes cannot interleave.

    Abort on the first failure without retry or implicit compensation. Waiting
    measures time between acknowledged queue insertions, not hardware timing.
    """
    if name not in ('SeqReset', 'SeqRFOff'):
        raise ValueError(f'Unknown sequence: {name}')
    steps = [('C_AGCOnOff', 0), ('C_RFOnOff', 0)]
    if name == 'SeqRFOff':
        steps.append(('C_TnrMnAt', 0))
    if driver.element != 'RFSA1001':
        steps.append(('RfFbkOn_SP', 0.0))
    if name == 'SeqReset':
        steps.extend([('C_ResetPLC', 1), (None, 0.5), ('C_ResetPLC', 0)])
    for index, (channel, value) in enumerate(steps, 1):
        log.info('%s %s step %d/%d: %s %s', driver.element, name, index,
                 len(steps), channel or 'wait seconds', value)
        try:
            if channel is None:
                time.sleep(value)
            else:
                driver.write(channel, value)
        except Exception as exc:
            diagnostics.update(CommandStatus=f'{name} failed at step {index}',
                               CommandError=str(exc)[:39])
            log.error('%s stopped at step %d; no retry or later steps: %s', name, index, exc)
            raise
    diagnostics.update(CommandStatus=f'{name} simulated' if simulated else f'{name} queued; HW not verified',
                       CommandError='')


def element_for(device):
    element = device.element or device.name
    profile(element)
    return element


def make_dcs(device):
    """Validate settings without opening a connection or sending a command."""
    if not getattr(device, 'dcs_enabled', False):
        return None
    console = getattr(device, 'dcs_console', 190)
    if not isinstance(console, int) or not 0 <= console <= 999:
        raise ValueError('DCS console must be an integer from 0 to 999')
    return DCSClient(getattr(device, 'dcs_server', None),
                     getattr(device, 'dcs_port', 6342), getattr(device, 'dcs_timeout', 3.0))


class SimulationDriver:
    """UI demonstration only; does not model RF physics or hardware interlocks."""

    def __init__(self, element='RFSA1001', start_use_tune=True, start_wait_timeout=30.0):
        self.connected = False
        self.metadata = {c['name']: c for c in channels(element)}
        self.values = {name: 0 for name in self.metadata}
        self.values.update(Simulation=1, CommandsEnabled=1, OnLine=1, Remote=1, ElementName=element)
        self.values.update(command_diagnostics())
        self.element = element
        self.start = StartSequence(start_use_tune, start_wait_timeout)
        self.start_read_names = [n for n, c in self.metadata.items() if c['access'] != 'cmd']
        adc, dac, _ = profile(element)
        for i, name in enumerate(adc + dac):
            self.values[name] = (i + 1) * 0.25
            self.values[name + '_Raw'] = 100 + i
            if name in dac:
                self.values[name + '_SP'] = self.values[name]

    def connect(self):
        self.start.stopped.clear()
        self.connected = True

    def close(self):
        self.start.stopped.set()
        self.connected = False

    def _require_connection(self):
        if not self.connected:
            raise ConnectionError('driver is disconnected')

    def read(self, names):
        self._require_connection()
        self.values['LastReadTime'] = time.time()
        self.values.update(self.start.values)
        return {name: self.values[name] for name in names}

    def write(self, name, value):
        self._require_connection()
        if name == 'StartUseTune':
            self.start.set_use_tune(value)
            return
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
        self.values.update(CommandStatus='Simulated', CommandError='',
                           LastCommand=command_text(self.element, name, value)[:39],
                           LastCommandTime=time.time())
        # A simulated ResetPLC does not claim to clear an actual interlock.

    def command(self, name):
        if name == 'SeqStart':
            self.start.run(self, self.values, simulated=True)
        else:
            run_sequence(self, name, self.values, simulated=True)

    def require_commands(self):
        self._require_connection()

    def send_start_tune(self):
        self.require_commands()
        self.values.update(LastCommand=tune_text(self.element), LastCommandTime=time.time())
        log.info('Simulated: %s', self.values['LastCommand'])


class MemcachedDriver:
    """Fetch and decode the dynamic fork once per polling cycle.

    The PDF has no producer timestamp: LastReadTime measures successful cache
    retrieval, never the age of the producer's measurement. No writes to cache.
    """

    def __init__(self, client, element, dynamic_key=None, static_key=None, byte_order='big',
                 dcs=None, console=190, start_use_tune=True, start_wait_timeout=30.0):
        profile(element)
        self.client, self.element = client, element
        self.dynamic_key = dynamic_key or element + '_DYN'
        self.static_key, self.byte_order = static_key, byte_order
        self.static = None
        self.connected = False
        self.dcs, self.console = dcs, console
        self.command_values = command_diagnostics()
        self.start = StartSequence(start_use_tune, start_wait_timeout)
        self.start_read_names = [c['name'] for c in channels(element) if c['access'] != 'cmd']

    def connect(self):
        self.client.version()
        if self.static_key:
            data = self.client.get(self.static_key)
            if data is None:
                raise DatasetError(f'missing memcached key: {self.static_key}')
            self.static = decode_static(data, self.element, self.byte_order)
        self.start.stopped.clear()
        self.connected = True

    def close(self):
        self.start.stopped.set()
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
        values.update(Simulation=0, CommandsEnabled=int(self.dcs is not None), LastReadTime=time.time())
        values.update(self.command_values)
        values.update(self.start.values)
        # Command records are normally excluded from polling by iocmng.
        values.update({name: 0 for name in SEQUENCES})
        return {name: values[name] for name in names}

    def write(self, name, value):
        if name == 'StartUseTune':
            self.start.set_use_tune(value)
            return
        try:
            self.require_commands()
            text = command_text(self.element, name, value, self.console)
        except (ValueError, TypeError, PermissionError, ConnectionError) as exc:
            self.command_values.update(CommandStatus='Rejected', CommandError=str(exc)[:39])
            raise
        self._send(text)

    def require_commands(self):
        if self.dcs is None:
            raise PermissionError('DCS command transport not configured; real IOC is read-only')
        if not self.connected:
            raise ConnectionError('driver is disconnected')

    def send_start_tune(self):
        self.require_commands()
        self._send(tune_text(self.element, self.console))

    def _send(self, text):
        self.command_values.update(LastCommand=text[:39], LastCommandTime=time.time(),
                                   CommandStatus='Sending', CommandError='')
        log.info('DCS request %s: %s', self.element, text)
        try:
            self.dcs.send(text)
        except Exception as exc:
            self.command_values.update(CommandStatus='Failed; execution unknown', CommandError=str(exc)[:39])
            log.error('DCS exchange failed; no retry: %s', exc)
            raise
        self.command_values.update(CommandStatus='Queued; HW not verified', CommandError='')
        log.info('DCS queued %s; hardware result not verified', self.element)

    def command(self, name):
        if name == 'SeqStart':
            self.start.run(self, self.command_values)
        else:
            run_sequence(self, name, self.command_values)


def make_driver(device):
    element = element_for(device)
    start_options = dict(start_use_tune=getattr(device, 'start_use_tune', True),
                         start_wait_timeout=getattr(device, 'start_wait_timeout', 30.0))
    if device.simulate:
        return SimulationDriver(element, **start_options)
    if not device.server:
        raise ValueError('server is required in real mode')
    from pymemcache.client.base import Client
    client = Client((device.server, device.port), connect_timeout=device.timeout,
                    timeout=device.timeout, no_delay=True, ignore_exc=False)
    dcs = make_dcs(device)
    return MemcachedDriver(client, element, device.dynamic_key, device.static_key, device.byte_order,
                           dcs=dcs, console=getattr(device, 'dcs_console', 190), **start_options)
