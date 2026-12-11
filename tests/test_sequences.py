import pytest

from rfs_ioc.driver import MemcachedDriver, SimulationDriver
from test_driver import Cache


def expected(element, sequence):
    commands = [f'190 SWTC {element} AGCOnOff,OFF', f'190 SWTC {element} RFOnOff ,OFF']
    if sequence == 'SeqRFOff':
        commands.append(f'190 SWTC {element} TnrMnAt ,OFF')
    if element != 'RFSA1001':
        commands.append(f'190 SETT {element} RfFbkOn ,0.0')
    if sequence == 'SeqReset':
        commands += [f'190 SWTC {element} ResetPLC,ON', ('wait', 0.5),
                     f'190 SWTC {element} ResetPLC,OFF']
    return commands


@pytest.mark.parametrize('element', ['RFSA1001', 'RFSEL001', 'RFSPS001'])
@pytest.mark.parametrize('sequence', ['SeqReset', 'SeqRFOff'])
def test_sequence_wire_order_and_wait(monkeypatch, element, sequence):
    events = []
    monkeypatch.setattr('rfs_ioc.driver.time.sleep', lambda delay: events.append(('wait', delay)))
    class Transport:
        def send(self, text):
            events.append(text)
    cache = Cache()
    driver = MemcachedDriver(cache, element, dcs=Transport())
    driver.connect()
    driver.command(sequence)
    assert events == expected(element, sequence)
    assert driver.command_values['CommandStatus'] == f'{sequence} queued; HW not verified'
    assert driver.command_values['CommandError'] == ''
    assert cache.calls == []  # Never write synthetic results into memcached.


@pytest.mark.parametrize('sequence', ['SeqReset', 'SeqRFOff'])
@pytest.mark.parametrize('fail_at', [1, 2, 3, 4])
def test_stop_at_first_failed_exchange(monkeypatch, sequence, fail_at):
    events = []
    monkeypatch.setattr('rfs_ioc.driver.time.sleep', lambda delay: events.append(('wait', delay)))
    class Transport:
        count = 0
        def send(self, text):
            events.append(text)
            self.count += 1
            if self.count == fail_at:
                raise TimeoutError('no reply')
    driver = MemcachedDriver(Cache(), 'RFSEL001', dcs=Transport())
    driver.connect()
    with pytest.raises(TimeoutError):
        driver.command(sequence)
    assert events == expected('RFSEL001', sequence)[:fail_at]
    assert driver.command_values['CommandStatus'] == f'{sequence} failed at step {fail_at}'
    assert driver.command_values['CommandError'] == 'no reply'
    assert driver.connected


def test_failed_reset_off_is_reported_without_repeating_on(monkeypatch):
    events = []
    monkeypatch.setattr('rfs_ioc.driver.time.sleep', lambda delay: events.append(('wait', delay)))
    class Transport:
        def send(self, text):
            events.append(text)
            if text.endswith('ResetPLC,OFF'):
                raise TimeoutError('OFF outcome unknown')
    driver = MemcachedDriver(Cache(), 'RFSA1001', dcs=Transport())
    driver.connect()
    with pytest.raises(TimeoutError):
        driver.command('SeqReset')
    assert events == expected('RFSA1001', 'SeqReset')
    assert driver.command_values['CommandStatus'] == 'SeqReset failed at step 5'


@pytest.mark.parametrize('sequence', ['SeqReset', 'SeqRFOff'])
def test_sequences_disabled_and_disconnected(sequence):
    driver = MemcachedDriver(Cache(), 'RFSA1001')
    driver.connect()
    with pytest.raises(PermissionError):
        driver.command(sequence)
    class Transport:
        def send(self, text):
            pytest.fail('must not send when disconnected')
    driver = MemcachedDriver(Cache(), 'RFSA1001', dcs=Transport())
    with pytest.raises(ConnectionError):
        driver.command(sequence)


@pytest.mark.parametrize('sequence', ['SeqReset', 'SeqRFOff'])
def test_simulated_sequences_preserve_alarms(monkeypatch, sequence):
    waits = []
    monkeypatch.setattr('rfs_ioc.driver.time.sleep', waits.append)
    driver = SimulationDriver('RFSEL001')
    driver.connect()
    driver.values.update(AGCOnOff=1, RFOnOff=1, TnrMnAt=1, PLCAllar=1, FstIntlk=1)
    driver.command(sequence)
    assert driver.values['AGCOnOff'] == driver.values['RFOnOff'] == 0
    assert driver.values['RfFbkOn'] == 0
    assert driver.values['PLCAllar'] == driver.values['FstIntlk'] == 1
    assert driver.values['TnrMnAt'] == (1 if sequence == 'SeqReset' else 0)
    assert driver.values['ResetPLC'] == 0
    assert waits == ([0.5] if sequence == 'SeqReset' else [])
    assert driver.values['CommandStatus'] == f'{sequence} simulated'


def test_unknown_sequence_never_sends():
    driver = MemcachedDriver(Cache(), 'RFSA1001')
    for name in ('START', 'TUNE', 'RESET'):
        with pytest.raises(ValueError):
            driver.command(name)
