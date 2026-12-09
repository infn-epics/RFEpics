import logging
import math
from types import SimpleNamespace

import pytest

from rfs_ioc.quality import QualityPublisher


class Record:
    def __init__(self):
        self.value = 0
        self.severity = 0
        self.calls = 0

    def set(self, value, severity=0, alarm=0):
        self.value, self.severity, self.alarm = value, severity, alarm
        self.calls += 1


@pytest.mark.parametrize('bad', [float('inf'), -float('inf'), float('nan')])
def test_invalid_readback_does_not_reach_output_record_and_recovers(bad):
    names = ['RFFrw', 'RFFrw_Raw', 'RFLevRef', 'RFLevRef_SP', 'BeamPhs']
    task = SimpleNamespace(
        pvs={n: Record() for n in names + ['InvalidCount', 'DataQuality']},
        _driver_specs={n: SimpleNamespace(writable=n.endswith('_SP')) for n in names},
        link_values={}, logger=logging.getLogger('test.quality'))
    accepted = []

    def publish_valid(values):
        accepted.append(values)
        for name, value in values.items():
            if task.link_values.get(name) != value:
                task.pvs[name].set(value)
            task.link_values[name] = value

    quality = QualityPublisher()
    finite = dict(RFFrw=10., RFFrw_Raw=100., RFLevRef=2., RFLevRef_SP=2., BeamPhs=0.25)
    quality.publish(task, finite, publish_valid, 3, 1)
    bad_values = {**finite, 'RFFrw': bad, 'RFFrw_Raw': bad, 'RFLevRef': bad, 'RFLevRef_SP': bad}
    for _ in range(2):
        quality.publish(task, bad_values, publish_valid, 3, 1)
        assert accepted[-1] == {'BeamPhs': 0.25}
        assert task.pvs['RFFrw'].severity == 3
        assert task.pvs['RFFrw'].alarm == 1
        assert not math.isfinite(task.pvs['RFFrw'].value)
        assert task.pvs['BeamPhs'].value == 0.25
        assert task.pvs['BeamPhs'].severity == 0
        assert task.pvs['RFLevRef_SP'].calls == 1
        assert task.pvs['InvalidCount'].value == 4
        assert task.pvs['DataQuality'].severity == 3
    quality.publish(task, finite, publish_valid, 3, 1)
    assert task.pvs['RFFrw'].value == 10.
    assert task.pvs['RFFrw'].severity == 0
    assert task.pvs['RFLevRef_SP'].calls == 2
    assert task.pvs['InvalidCount'].value == 0
    assert task.pvs['DataQuality'].value == 'OK'
    assert task.pvs['DataQuality'].severity == 0
