import math
import struct

import pytest

from rfs_ioc.codec import DatasetError, decode_dynamic, decode_static


# Independent transcription of the PDF, rather than importing production lists.
ADC = 'BeamPhs PhaseWP AGCWP RFFrw RFLevel RFRvrsm PhsFdbk TnrWP ZMdFdbk'.split()
DAC = 'AbsPhsR PhsFdbkR RFLevRef AGCGain PhsLpGn PhsWndwP PhsWndwM RFLvRefA TnrPhsSh ZMdFdbkP'.split()
IO = 'TnrUpLSw TnrDwLSw PLCAllar FstIntlk ErInOnOf ZMdFdbkO TnrDw ResetPLC IMPCW TnrUp AGCOnOff PhsFdbkO TnrMnAt RFOnOff'.split()


def packet(element='RFSA1001', order='>', reverse=False):
    adc, dac, digital = ADC[:], DAC[:], IO[:]
    if element != 'RFSA1001':
        adc += 'SlideFbk PhErrKly WpKlyFbk Klystron'.split()
        dac += 'Amplitud phaseFbk SlopeFbk ZeroFbk ManPhKly LowThKly HigThKly RfFbkOn KlyFbkOn'.split()
        digital = IO[:4] + IO[5:] + [IO[4]]

    def name(n):
        b = n.encode().ljust(8, b' ')
        return b[::-1] if order == '<' else b

    data = name(element) + struct.pack(order + 'iiIIII4B', -2, 123, 0xFFFFFFFF, 2, 4, 8, 1, 0, 1, 0)
    for group in (adc, dac):
        entries = [(n, i + 0.125, 1000.0 + i) for i, n in enumerate(group)]
        if reverse:
            entries.reverse()
        data += struct.pack(order + 'I', len(entries))
        data += b''.join(name(n) + struct.pack(order + 'dd', v, raw) for n, v, raw in entries)
    data += struct.pack(order + 'I', len(digital))
    data += b''.join(name(n) + bytes([i % 2]) for i, n in enumerate(digital))
    return data + struct.pack(order + 'd', 42.25)


@pytest.mark.parametrize('element,size,dac_offset,io_offset,tuner_offset', [
    ('RFSA1001', 638, 256, 500, 630),
    ('RFSEL001', 950, 352, 812, 942),
    ('RFSPS001', 950, 352, 812, 942),
])
def test_documented_offsets(element, size, dac_offset, io_offset, tuner_offset):
    data = packet(element)
    assert len(data) == size
    assert data[dac_offset + 4:dac_offset + 12] == b'AbsPhsR '
    assert struct.unpack_from('>I', data, io_offset)[0] == 14
    assert struct.unpack_from('>d', data, tuner_offset)[0] == 42.25
    decoded = decode_dynamic(data, element)
    assert decoded.header['ErrorMask'] == 4294967295
    assert decoded.header['DeviceStatus'] == -2
    assert decoded.adc['BeamPhs'] == (0.125, 1000)
    assert decoded.dac['PhsFdbkR'] == (1.125, 1001)
    assert decoded.values()['PhsFdbkR_SP'] == 1.125
    assert decoded.digital['RFOnOff'] == (1 if element == 'RFSA1001' else 0)


def test_name_matching_not_index_matching():
    assert decode_dynamic(packet(reverse=True), 'RFSA1001').adc['BeamPhs'][0] == 0.125


def test_vi_reverse_channel_alias():
    data = packet().replace(b'RFRvrsm ', b'RFRvrs  ')
    assert 'RFRvrsm' in decode_dynamic(data, 'RFSA1001').adc


def test_little_endian_is_explicit():
    assert decode_dynamic(packet(order='<'), 'RFSA1001', 'little').tuner_position == 42.25
    with pytest.raises(DatasetError):
        decode_dynamic(packet(order='<'), 'RFSA1001')


def test_every_truncation_is_rejected():
    data = packet()
    for length in range(len(data)):
        with pytest.raises(DatasetError):
            decode_dynamic(data[:length], 'RFSA1001')


@pytest.mark.parametrize('mutation', [
    lambda b: b + b'\0',
    lambda b: b[:32] + b'\x02' + b[33:],
    lambda b: b[:36] + struct.pack('>I', 0xFFFFFFFF) + b[40:],
    lambda b: b[:64] + b'BeamPhs ' + b[72:],
    lambda b: b'RFSPS001' + b[8:],
    lambda b: b[:40] + b'Unknown ' + b[48:],
])
def test_corrupt_packets(mutation):
    with pytest.raises(DatasetError):
        decode_dynamic(mutation(packet()), 'RFSA1001')


def static_packet():
    def name(n):
        return n.encode().ljust(8, b' ')
    address = struct.pack('>I', 4) + b'ABCD'
    matrix = struct.pack('>II2d', 1, 2, 1.0, 2.0)
    data = struct.pack('>i', 11) + name('RFSA1001')
    for names, is_adc in ((ADC, True), (DAC, False)):
        data += struct.pack('>I', len(names))
        for n in names:
            data += name(n) + struct.pack('>' + ('6d' if is_adc else '5d'), *([1.0] * (6 if is_adc else 5)))
            data += address + struct.pack('>dd', 10., -10.)
            if not is_adc:
                data += struct.pack('>I', 2)
            data += struct.pack('>I', 0) + matrix
    data += struct.pack('>I', len(IO))
    data += b''.join(name(n) + address + struct.pack('>IB', 1, 0) for n in IO)
    return data + struct.pack('>i', 7)


def test_static_variable_length_strings_and_matrices():
    decoded = decode_static(static_packet(), 'RFSA1001')
    assert decoded['recordClass'] == 11
    assert decoded['adc']['BeamPhs']['baseAdd'] == 'ABCD'
    assert decoded['dac']['RFLevRef']['matrix'] == ((1.0, 2.0),)
    assert decoded['serialChID'] == 7
    with pytest.raises(DatasetError):
        decode_static(static_packet()[:-1], 'RFSA1001')


def test_static_trailing_bytes():
    with pytest.raises(DatasetError):
        decode_static(static_packet() + b'x', 'RFSA1001')


@pytest.mark.parametrize('value', [math.nan, math.inf, -math.inf])
def test_nonfinite_measurement_preserved_without_rejecting_packet(value):
    data = packet()
    encoded = struct.pack('>d', value)
    data = data[:120] + encoded + data[128:]
    decoded = decode_dynamic(data, 'RFSA1001')
    actual = decoded.adc['RFFrw'][0]
    assert math.isnan(actual) if math.isnan(value) else actual == value
    assert decoded.adc['BeamPhs'][0] == 0.125


@pytest.mark.parametrize('element,offset,end', [
    ('RFSA1001', 256, 500), ('RFSEL001', 352, 812), ('RFSPS001', 352, 812),
])
def test_empty_dac_keeps_other_telemetry_and_validates_tail(element, offset, end):
    complete = packet(element)
    empty = complete[:offset] + struct.pack('>I', 0) + complete[end:]
    values = decode_dynamic(empty, element).values()
    assert values['BeamPhs'] == 0.125
    assert values['tunerPosition'] == 42.25
    assert values['RFOnOff'] == (element == 'RFSA1001')
    for key in ('RFLevRef', 'RFLevRef_Raw', 'RFLevRef_SP'):
        assert math.isnan(values[key])
    assert decode_dynamic(complete, element).values()['RFLevRef'] == 2.125
    with pytest.raises(DatasetError):
        decode_dynamic(empty[:-1], element)
    with pytest.raises(DatasetError):
        decode_dynamic(empty + b'x', element)
