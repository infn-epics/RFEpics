"""Strict LabVIEW flattened RFS decoder, without converting name bytes to floats.

Offsets and types follow the supplied PDF. Big endian is LabVIEW's default;
byte_order is explicit since the PDF does not state the publisher's setting.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct

from .catalog import profile


class DatasetError(ValueError):
    pass


class Reader:
    def __init__(self, data, byte_order='big'):
        if byte_order not in ('big', 'little'):
            raise DatasetError('byte_order must be big or little')
        self.data = memoryview(data)
        self.order = '>' if byte_order == 'big' else '<'
        self.offset = 0

    def take(self, size):
        if size < 0 or self.offset + size > len(self.data):
            raise DatasetError(f'truncated dataset at byte {self.offset}, need {size}')
        value = self.data[self.offset:self.offset + size].tobytes()
        self.offset += size
        return value

    def unpack(self, fmt):
        return struct.unpack(self.order + fmt, self.take(struct.calcsize(self.order + fmt)))[0]

    def number(self, field='number', allow_nonfinite=False):
        value = self.unpack('d')
        if not allow_nonfinite and not math.isfinite(value):
            offset = self.offset - 8
            raw = self.data[offset:self.offset].tobytes().hex()
            raise DatasetError(f'non-finite {field}={value!r} at byte {offset} (hex={raw})')
        return value

    def name(self):
        raw = self.take(8)
        # A LabVIEW string cast to DBL then flattened little endian reverses bytes.
        if self.order == '<':
            raw = raw[::-1]
        try:
            name = raw.rstrip(b' \0').decode('ascii')
        except UnicodeDecodeError as exc:
            raise DatasetError('invalid channel/element name bytes') from exc
        if not name or not all(c.isalnum() or c == '_' for c in name):
            raise DatasetError(f'invalid name: {name!r}')
        return name

    def boolean(self):
        value = self.unpack('B')
        if value not in (0, 1):
            raise DatasetError(f'invalid LabVIEW boolean {value} at byte {self.offset - 1}')
        return value

    def count(self, maximum=256):
        value = self.unpack('I')
        if value > maximum:
            raise DatasetError(f'array length {value} exceeds {maximum}')
        return value

    def string(self):
        return self.take(self.count(65536)).decode('latin1')

    def matrix(self):
        rows, cols = self.count(1024), self.count(1024)
        if rows * cols > 65536:
            raise DatasetError('conversion matrix too large')
        return tuple(tuple(self.number() for _ in range(cols)) for _ in range(rows))

    def end(self):
        if self.offset != len(self.data):
            raise DatasetError(f'{len(self.data) - self.offset} unexpected trailing bytes')


@dataclass(frozen=True)
class DynamicDataset:
    element: str
    header: dict
    adc: dict
    dac: dict
    digital: dict
    tuner_position: float

    def values(self):
        result = dict(self.header, ElementName=self.element, tunerPosition=self.tuner_position)
        for group in (self.adc, self.dac):
            for name, (value, raw) in group.items():
                result[name], result[name + '_Raw'] = value, raw
        result.update(self.digital)
        for name, (value, _) in self.dac.items():
            result[name + '_SP'] = value
        for name, value in self.digital.items():
            result['C_' + name] = value
        return result


def decode_dynamic(data, expected_element, byte_order='big'):
    r = Reader(data, byte_order)
    element = r.name()
    if element != expected_element:
        raise DatasetError(f'element mismatch: expected {expected_element}, got {element}')
    expected_adc, expected_dac, expected_io = profile(element)
    header = {name: r.unpack(fmt) for name, fmt in (
        ('DeviceStatus', 'i'), ('ConsoleName', 'i'), ('ErrorMask', 'I'),
        ('ErrorMaskADC', 'I'), ('ErrorMaskDAC', 'I'), ('ErrorMaskIO', 'I'))}
    header.update({name: r.boolean() for name in ('OnLine', 'ByPass', 'Remote', 'Busy')})

    def array(expected, numeric, field='readOut', allow_empty=False):
        count = r.count()
        if count == 0 and allow_empty:
            # Missing DAC telemetry is not a transport failure. NaN readbacks
            # receive INVALID alarms; QualityPublisher excludes NaN setpoints
            # from write echo handling and retains the operator's last request.
            return {name: (float('nan'), float('nan')) for name in expected}
        if count != len(expected):
            raise DatasetError(f'expected {len(expected)} channels, got {count}')
        values = {}
        for _ in range(count):
            name = r.name()
            # The VI uses RFRvrs, while the PDF spells this channel RFRvrsm.
            if name == 'RFRvrs':
                name = 'RFRvrsm'
            if name in values or name not in expected:
                raise DatasetError(f'duplicate or unexpected channel: {name}')
            values[name] = (r.number(f'{name}.{field}', allow_nonfinite=True),
                            r.number(f'{name}.{field}Raw', allow_nonfinite=True)) if numeric else r.boolean()
        return values

    adc = array(expected_adc, True)
    dac = array(expected_dac, True, 'setting', allow_empty=True)
    digital = array(expected_io, False)
    tuner = r.number('tunerPosition', allow_nonfinite=True)
    r.end()
    return DynamicDataset(element, header, adc, dac, digital, tuner)


def decode_static(data, expected_element, byte_order='big'):
    """Optional static fork, PDF page 2. Its cache key is not specified in the PDF."""
    r = Reader(data, byte_order)
    record_class, element = r.unpack('i'), r.name()
    if element != expected_element:
        raise DatasetError('static element mismatch')
    expected_adc, expected_dac, expected_io = profile(element)

    def analog(expected, adc):
        if r.count() != len(expected):
            raise DatasetError('unexpected static analog channel count')
        result = {}
        for _ in expected:
            name = r.name()
            if name == 'RFRvrs':
                name = 'RFRvrsm'
            if name not in expected or name in result:
                raise DatasetError(f'unexpected static channel {name}')
            fields = ('slope', 'offset', 'min', 'max', 'sensitivity', 'errorRange') if adc else (
                'slope', 'offset', 'min', 'max', 'precision')
            channel = {field: r.number() for field in fields}
            channel['baseAdd'] = r.string()
            channel['adcMax'], channel['adcMin'] = r.number(), r.number()
            if not adc:
                channel['boardType'] = r.unpack('I')
            channel['functionID'] = r.unpack('I')
            channel['matrix'] = r.matrix()
            result[name] = channel
        return result

    adc, dac = analog(expected_adc, True), analog(expected_dac, False)
    if r.count() != len(expected_io):
        raise DatasetError('unexpected static digital channel count')
    digital = {}
    for _ in expected_io:
        name = r.name()
        if name not in expected_io or name in digital:
            raise DatasetError(f'unexpected static digital channel {name}')
        digital[name] = dict(baseAdd=r.string(), direction=r.unpack('I'), inverted=r.boolean())
    serial = r.unpack('i')
    r.end()
    return dict(recordClass=record_class, element=element, adc=adc, dac=dac, digital=digital,
                serialChID=serial)
