from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from rfs_ioc.catalog import channels, ioc_config

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('filename,element', [('RF_Accumulator.bob', 'RFSA1001'), ('RF_Ring.bob', 'RFSEL001')])
def test_all_display_pvs_exist_and_writes_are_gated(filename, element):
    display = ET.parse(ROOT / 'opi' / filename)
    catalog = {c['name']: c for c in channels(element)}
    all_names = set(catalog) | {'Connected', 'LastError', 'LastErrorLong', 'DataQuality', 'InvalidCount'}
    for item in display.iter('pv_name'):
        assert item.text.startswith('$(P):$(R):')
        assert item.text.removeprefix('$(P):$(R):') in all_names
    for widget in display.iter('widget'):
        if widget.attrib['type'] not in ('action_button', 'textentry'):
            continue
        if widget.findtext('pv_name') is None:
            assert widget.find('actions/action[@type="open_display"]') is not None
            continue
        name = widget.findtext('pv_name').removeprefix('$(P):$(R):')
        assert catalog[name]['access'] in ('rw', 'cmd')
        assert widget.findtext('enabled') == 'false'
        assert widget.find("rules/rule[@prop_id='enabled']") is not None
    config = ioc_config(element)
    assert set(config['arguments']['inputs']) == {n for n, c in catalog.items() if c['access'] in ('rw', 'cmd')}
    for name, title in [('SeqReset', 'RESET'), ('SeqRFOff', 'RF OFF'), ('SeqStart', 'START')]:
        assert config['arguments']['inputs'][name]['access'] == 'cmd'
        button = display.find(f".//widget[name='{name}_1']")
        assert button.findtext('text') == title
        assert button.findtext('actions/action/value') == '1'
    for value in (0, 1):
        toggle = display.find(f".//widget[name='StartUseTune_{value}']")
        assert toggle.findtext('actions/action/value') == str(value)


def test_accumulator_has_no_ring_only_channels():
    names = {c['name'] for c in channels()}
    assert 'Klystron' not in names
    assert 'RFOnOff' in names
