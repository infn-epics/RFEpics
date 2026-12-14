"""Channel identities from the RFS dataset PDF, pages 3-4 (2026-12-04 export)."""

ADC_ACC = 'BeamPhs PhaseWP AGCWP RFFrw RFLevel RFRvrsm PhsFdbk TnrWP ZMdFdbk'.split()
ADC_RING = ADC_ACC + 'SlideFbk PhErrKly WpKlyFbk Klystron'.split()
DAC_ACC = 'AbsPhsR PhsFdbkR RFLevRef AGCGain PhsLpGn PhsWndwP PhsWndwM RFLvRefA TnrPhsSh ZMdFdbkP'.split()
DAC_RING = DAC_ACC + 'Amplitud phaseFbk SlopeFbk ZeroFbk ManPhKly LowThKly HigThKly RfFbkOn KlyFbkOn'.split()
IO_ACC = 'TnrUpLSw TnrDwLSw PLCAllar FstIntlk ErInOnOf ZMdFdbkO TnrDw ResetPLC IMPCW TnrUp AGCOnOff PhsFdbkO TnrMnAt RFOnOff'.split()
IO_RING = 'TnrUpLSw TnrDwLSw PLCAllar FstIntlk ZMdFdbkO TnrDw ResetPLC IMPCW TnrUp AGCOnOff PhsFdbkO TnrMnAt RFOnOff ErInOnOf'.split()
IO_INPUTS = set('TnrUpLSw TnrDwLSw PLCAllar FstIntlk'.split())
SEQUENCES = ('SeqReset', 'SeqRFOff', 'SeqStart')
ELEMENTS = {'RFSA1001': (ADC_ACC, DAC_ACC, IO_ACC),
            'RFSEL001': (ADC_RING, DAC_RING, IO_RING),
            'RFSPS001': (ADC_RING, DAC_RING, IO_RING)}


def profile(element):
    try:
        return ELEMENTS[element]
    except KeyError:
        raise ValueError(f'Unsupported RFS element: {element}') from None


def channels(element='RFSA1001'):
    adc, dac, digital = profile(element)
    result = []

    def add(name, kind='float', access='ro', **metadata):
        result.append(dict(name=name, type=kind, access=access, **metadata))

    for name in adc + dac:
        add(name)
        add(name + '_Raw')
    for name in dac:
        add(name + '_SP', access='rw')
    for name in digital:
        add(name, 'bool')
        if name not in IO_INPUTS:
            add('C_' + name, 'bool', 'rw')
    add('tunerPosition')
    add('ElementName', 'string')
    for name in ('DeviceStatus', 'ConsoleName'):
        add(name, 'int')
    # EPICS signed LONG cannot represent the entire uint32 mask; DOUBLE can.
    for name in ('ErrorMask', 'ErrorMaskADC', 'ErrorMaskDAC', 'ErrorMaskIO'):
        add(name)
    for name in ('OnLine', 'ByPass', 'Remote', 'Busy', 'Simulation', 'CommandsEnabled'):
        add(name, 'bool')
    add('LastReadTime')
    for name in ('CommandStatus', 'CommandError', 'LastCommand'):
        add(name, 'string')
    add('LastCommandTime')
    add('StartUseTune', 'bool', 'rw')
    add('StartBusy', 'bool')
    add('StartTuneUsed', 'bool')
    add('StartState', 'string')
    for name in SEQUENCES:
        add(name, 'bool', 'cmd')
    return result


def ioc_config(element):
    inputs, outputs = {}, {}
    for ch in channels(element):
        item = {'type': ch['type'], 'source': 'driver'}
        if ch['type'] == 'float':
            item['prec'] = 3
        if ch['type'] == 'bool':
            item.update(znam='Off', onam='On')
        if ch['access'] in ('rw', 'cmd'):
            item['access'] = ch['access']
            inputs[ch['name']] = item
        else:
            outputs[ch['name']] = item
    return {'parameters': {'mode': 'continuous', 'interval': 0.5},
            'arguments': {'inputs': inputs, 'outputs': outputs}}
