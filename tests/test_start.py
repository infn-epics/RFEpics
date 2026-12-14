"""START against a synthetic cache/Devil; no hardware connections."""

import pytest

from rfs_ioc.dcs import tune_text
from rfs_ioc.driver import MemcachedDriver, SimulationDriver
from test_codec import packet, IO


class Plant:
    def __init__(self, element):
        self.payload = bytearray(packet(element))
        self.io_offset = 500 if element == 'RFSA1001' else 812
        self.digital = IO if element == 'RFSA1001' else IO[:4] + IO[5:] + [IO[4]]
        self.sent = []
        self.follow_commands = True
        self.busy_reads = 0
        self.fail_text = None
        self.reads = 0

    def set(self, channel, value):
        self.payload[self.io_offset + 4 + 9 * self.digital.index(channel) + 8] = value

    def version(self):
        return b'fake'

    def close(self):
        pass

    def get(self, key):
        self.reads += 1
        self.payload[35] = int(self.busy_reads > 0)
        if self.busy_reads:
            self.busy_reads -= 1
        return bytes(self.payload)

    def send(self, text):
        self.sent.append(text)
        if self.fail_text and self.fail_text in text:
            raise TimeoutError('fake TCP timeout')
        if text[4:8] == 'TUNE':
            self.busy_reads = 2
        elif text[4:8] == 'SWTC' and self.follow_commands:
            channel, value = text[18:].split(',')
            self.set(channel.strip(), int(value == 'ON'))
            if channel == 'ResetPLC' and value == 'OFF':
                self.busy_reads = 1


def make_plant(monkeypatch, element='RFSA1001', use_tune=True):
    plant = Plant(element)
    for channel, value in [('RFOnOff', 1), ('AGCOnOff', 0), ('TnrMnAt', 1)]:
        plant.set(channel, value)
    driver = MemcachedDriver(plant, element, dcs=plant, start_use_tune=use_tune, start_wait_timeout=1)
    driver.connect()
    pauses, updates = [], []
    elapsed = [0.0]
    monkeypatch.setattr('rfs_ioc.start.time.monotonic', lambda: elapsed[0])

    def pause(seconds):
        driver.start.check_stop()
        pauses.append(seconds)
        elapsed[0] += seconds

    driver.start.pause = pause
    driver.start.publish = lambda v: updates.append(dict(v))
    return driver, plant, pauses, updates


@pytest.mark.parametrize('element', ['RFSA1001', 'RFSEL001', 'RFSPS001'])
@pytest.mark.parametrize('use_tune', [False, True])
def test_complete_start(monkeypatch, element, use_tune):
    driver, plant, pauses, updates = make_plant(monkeypatch, element, use_tune)
    driver.command('SeqStart')
    prefix = f'190 SWTC {element} '
    expected = [prefix + 'RFOnOff ,OFF', prefix + 'TnrMnAt ,OFF']
    if use_tune:
        expected += [f'190 TUNE {element} 100000']
    expected += [prefix + 'ResetPLC,ON', prefix + 'ResetPLC,OFF', prefix + 'RFOnOff ,ON',
                 prefix + 'AGCOnOff,ON', prefix + 'TnrMnAt ,ON']
    if element != 'RFSA1001':
        expected += [f'190 SETT {element} RfFbkOn ,5.0']
    assert plant.sent == expected
    assert [s for s in pauses if s >= 0.5] == [0.5, 5.0]
    assert pauses.count(0.2) == (3 if use_tune else 1)
    assert driver.start.values == dict(StartBusy=0, StartState='Completed',
                                       StartUseTune=int(use_tune), StartTuneUsed=int(use_tune))
    assert updates[0]['StartBusy'] == 1 and updates[-1]['StartBusy'] == 0
    assert any('BeamPhs' in v for v in updates)  # Telemetry published during waits.
    assert driver.command_values['CommandStatus'] == 'START queued; HW not verified'
    assert driver.read(['RFOnOff', 'AGCOnOff', 'TnrMnAt']) == dict(RFOnOff=1, AGCOnOff=1, TnrMnAt=1)


def test_off_timeout_never_tunes_or_energizes(monkeypatch):
    driver, plant, pauses, _ = make_plant(monkeypatch)
    plant.follow_commands = False
    with pytest.raises(TimeoutError, match='Wait channels OFF'):
        driver.command('SeqStart')
    assert len(plant.sent) == 2
    assert driver.start.values['StartState'] == 'Failed: Wait channels OFF'
    assert driver.start.values['StartBusy'] == 0


def test_busy_timeout_does_not_reset_or_turn_on(monkeypatch):
    driver, plant, _, _ = make_plant(monkeypatch, use_tune=False)
    plant.busy_reads = 100
    with pytest.raises(TimeoutError, match='Wait Busy after TUNE'):
        driver.command('SeqStart')
    assert all(text.endswith(',OFF') for text in plant.sent)


def test_busy_after_reset_timeout_never_turns_rf_on(monkeypatch):
    driver, plant, _, _ = make_plant(monkeypatch, use_tune=False)
    send = plant.send
    def reset_stays_busy(text):
        send(text)
        if text.endswith('ResetPLC,OFF'):
            plant.busy_reads = 100
    plant.send = reset_stays_busy
    with pytest.raises(TimeoutError, match='Wait Busy after reset'):
        driver.command('SeqStart')
    assert plant.sent[-1].endswith('ResetPLC,OFF')
    assert not any(text.endswith('RFOnOff ,ON') for text in plant.sent)


@pytest.mark.parametrize('fail_text', ['TUNE', 'ResetPLC,ON', 'ResetPLC,OFF', 'RFOnOff ,ON', 'AGCOnOff,ON'])
def test_tcp_failure_stops_at_failed_command(monkeypatch, fail_text):
    driver, plant, _, _ = make_plant(monkeypatch)
    plant.fail_text = fail_text
    with pytest.raises(TimeoutError, match='fake TCP'):
        driver.command('SeqStart')
    assert fail_text in plant.sent[-1]
    assert sum(fail_text in s for s in plant.sent) == 1
    assert driver.command_values['CommandStatus'] == 'START failed'
    assert driver.start.values['StartBusy'] == 0


def test_option_snapshot_and_independent_instances(monkeypatch):
    driver, plant, _, _ = make_plant(monkeypatch)
    other = SimulationDriver('RFSPS001')
    def change_after_start(values):
        driver.write('StartUseTune', 0)
    driver.start.publish = change_after_start
    driver.command('SeqStart')
    assert '190 TUNE RFSA1001 100000' in plant.sent
    assert driver.start.values['StartTuneUsed'] == 1
    assert driver.start.values['StartUseTune'] == 0
    assert other.start.use_tune is True
    plant.sent.clear()
    driver.command('SeqStart')
    assert not any(' TUNE ' in s for s in plant.sent)


def test_shutdown_during_delay_stops_later_commands(monkeypatch):
    driver, plant, _, _ = make_plant(monkeypatch, use_tune=False)
    pause = driver.start.pause
    def cancel(seconds):
        if seconds == 5:
            driver.start.stopped.set()
        pause(seconds)
    driver.start.pause = cancel
    with pytest.raises(InterruptedError):
        driver.command('SeqStart')
    assert plant.sent[-1].endswith('RFOnOff ,ON')
    assert driver.start.values['StartBusy'] == 0


def test_cache_failure_stops_start(monkeypatch):
    driver, plant, _, _ = make_plant(monkeypatch)
    plant.get = lambda key: b'broken'
    with pytest.raises(ValueError):
        driver.command('SeqStart')
    assert plant.sent == []


@pytest.mark.parametrize('connected,enabled', [(False, True), (True, False)])
def test_rejected_start_sends_nothing(monkeypatch, connected, enabled):
    driver, plant, _, _ = make_plant(monkeypatch)
    driver.connected = connected
    if not enabled:
        driver.dcs = None
    with pytest.raises((ConnectionError, PermissionError)):
        driver.command('SeqStart')
    assert plant.sent == []


@pytest.mark.parametrize('use_tune', [0, 1])
def test_simulation_start(monkeypatch, use_tune):
    driver = SimulationDriver('RFSEL001')
    driver.connect()
    driver.write('StartUseTune', use_tune)
    pauses = []
    published = []
    driver.start.publish = lambda v: published.append(dict(v))
    driver.start.pause = pauses.append
    driver.command('SeqStart')
    assert pauses == [0.5, 5]
    assert driver.values['RfFbkOn'] == 5
    assert driver.values['RFOnOff'] == driver.values['AGCOnOff'] == driver.values['TnrMnAt'] == 1
    assert driver.read(['StartTuneUsed']) == {'StartTuneUsed': use_tune}
    assert driver.values['CommandStatus'] == 'START simulated'
    assert all('SeqStart' not in values for values in published)


def test_tune_has_fixed_offsets_and_element():
    assert tune_text('RFSPS001', 7) == '007 TUNE RFSPS001 100000'
    with pytest.raises(ValueError):
        tune_text('UNKNOWN')
