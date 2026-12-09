"""Generate Phoebus BOB displays and the PV inventory from the channel catalog."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from rfs_ioc.catalog import channels, profile


def prop(node, name, value):
    child = ET.SubElement(node, name)
    child.text = str(value)
    return child


def color(node, name, rgb):
    ET.SubElement(ET.SubElement(node, name), 'color', dict(zip(('red', 'green', 'blue'), map(str, rgb))))


def widget(root, kind, name, x, y, w, h, **properties):
    version = '3.0.0' if kind in ('textentry', 'action_button') else '2.0.0'
    obj = ET.SubElement(root, 'widget', type=kind, version=version)
    for key, value in dict(name=name, x=x, y=y, width=w, height=h, **properties).items():
        prop(obj, key, value)
    return obj


def label(root, text, x, y, w=400, h=24, size=14, rgb=(32, 46, 60)):
    obj = widget(root, 'label', text, x, y, w, h, text=text)
    ET.SubElement(ET.SubElement(obj, 'font'), 'font', family='Liberation Sans', style='REGULAR', size=str(size))
    color(obj, 'foreground_color', rgb)
    return obj


def pv(name):
    return '$(P):$(R):' + name


def enable_commands(obj):
    prop(obj, 'enabled', 'false')
    rule = ET.SubElement(ET.SubElement(obj, 'rules'), 'rule', name='Commands available', prop_id='enabled', out_exp='false')
    for expression, value in [('pv0 == 1 && pv1 == 1', 'true'), ('pv0 != 1 || pv1 != 1', 'false')]:
        prop(ET.SubElement(rule, 'exp', bool_exp=expression), 'value', value)
    prop(rule, 'pv_name', pv('CommandsEnabled'))
    prop(rule, 'pv_name', pv('Connected'))


def button(root, name, value, text, x, y):
    obj = widget(root, 'action_button', name + '_' + str(value), x, y, 52, 26,
                 pv_name=pv(name), text=text)
    action = ET.SubElement(ET.SubElement(obj, 'actions'), 'action', type='write_pv')
    prop(action, 'pv_name', pv(name))
    prop(action, 'value', value)
    prop(action, 'description', text)
    enable_commands(obj)


def panel(root, title, x, y, rows, metadata):
    height = 66 + len(rows) * 34
    card = widget(root, 'rectangle', title + '_background', x, y, 450, height, line_width=1)
    color(card, 'background_color', (247, 248, 250))
    color(card, 'line_color', (199, 207, 216))
    label(root, title, x + 14, y + 10, size=18)
    label(root, 'Segnale', x + 14, y + 39, 200, 20, 11)
    label(root, 'Lettura', x + 215, y + 39, 90, 20, 11)
    label(root, 'Impostazione', x + 316, y + 39, 120, 20, 11)
    for i, name in enumerate(rows):
        cy = y + 63 + i * 34
        label(root, name, x + 14, cy, 195)
        info = metadata[name]
        kind = 'led' if info['type'] == 'bool' else 'textupdate'
        obj = widget(root, kind, name, x + 214, cy, 90 if kind == 'textupdate' else 24, 26,
                     pv_name=pv(name))
        if kind == 'led':
            color(obj, 'on_color', (220, 49, 49) if name in ('PLCAllar', 'FstIntlk', 'ByPass') else (33, 164, 92))
            color(obj, 'off_color', (190, 196, 203))
        else:
            prop(obj, 'precision', 3)
        if name + '_SP' in metadata:
            entry = widget(root, 'textentry', name + '_SP', x + 316, cy, 116, 26, pv_name=pv(name + '_SP'))
            enable_commands(entry)
        elif 'C_' + name in metadata:
            button(root, 'C_' + name, 0, '0', x + 316, cy)
            button(root, 'C_' + name, 1, '1', x + 376, cy)
    return height


def display(element, filename):
    is_ring = element != 'RFSA1001'
    root = ET.Element('display', version='2.0.0')
    prop(root, 'name', 'RF Ring' if is_ring else 'RF Accumulator')
    prop(root, 'width', 1420)
    prop(root, 'height', 1160 if is_ring else 900)
    color(root, 'background_color', (225, 230, 236))
    macros = ET.SubElement(root, 'macros')
    prop(macros, 'P', 'TEST:RFS')
    prop(macros, 'R', element)
    header = widget(root, 'rectangle', 'header', 0, 0, 1420, 75, line_width=0)
    color(header, 'background_color', (27, 44, 62))
    label(root, 'RF / ' + ('RING' if is_ring else 'ACCUMULATOR') + '   $(R)', 20, 14, 760, 40, 25, (255, 255, 255))
    for i, name in enumerate(('Connected', 'Simulation', 'CommandsEnabled')):
        x = 20 + i * 300
        label(root, name, x, 88, 220)
        widget(root, 'led', name, x + 225, 85, 24, 24, pv_name=pv(name))
    label(root, '0 / 1 = valore digitale; comandi disponibili solo se CommandsEnabled = 1', 20, 120, 1350, 24, 13)
    widget(root, 'textupdate', 'DataQuality', 900, 85, 500, 28, pv_name=pv('DataQuality'))
    metadata = {c['name']: c for c in channels(element)}
    sections = [
        ('Potenza e loop di ampiezza', 'RFFrw RFRvrsm RFLevel AGCWP RFLevRef RFLvRefA AGCGain'),
        ('Fase cavita', 'PhaseWP PhsFdbk AbsPhsR PhsFdbkR PhsLpGn PhsWndwP PhsWndwM'),
        ('Tuner', 'TnrWP TnrPhsSh tunerPosition TnrMnAt TnrUp TnrDw TnrUpLSw TnrDwLSw'),
        ('Fascio e feedback modo zero', 'BeamPhs ZMdFdbk ZMdFdbkP ZMdFdbkO ErInOnOf'),
        ('Controlli RF', 'RFOnOff AGCOnOff PhsFdbkO IMPCW ResetPLC'),
        ('Interlock e stato', 'PLCAllar FstIntlk OnLine ByPass Remote Busy'),
    ]
    for i, (title, names) in enumerate(sections):
        panel(root, title, 20 + (i % 3) * 465, 160 if i < 3 else 520, names.split(), metadata)
    if is_ring:
        panel(root, 'Klystron', 20, 810, 'Klystron PhErrKly WpKlyFbk ManPhKly LowThKly HigThKly'.split(), metadata)
        panel(root, 'Feedback RF', 485, 810, 'SlideFbk Amplitud phaseFbk SlopeFbk ZeroFbk RfFbkOn KlyFbkOn'.split(), metadata)
    bottom = 1110 if is_ring else 850
    label(root, 'Ultimo errore', 20, bottom, 140)
    widget(root, 'textupdate', 'LastError', 170, bottom, 900, 28, pv_name=pv('LastError'))
    ET.indent(root)
    ET.ElementTree(root).write(ROOT / 'opi' / filename, encoding='utf-8', xml_declaration=True)


def main():
    (ROOT / 'opi').mkdir(exist_ok=True)
    display('RFSA1001', 'RF_Accumulator.bob')
    display('RFSEL001', 'RF_Ring.bob')
    rows = ['# Inventario PV', '', 'Prefisso: `$(P):$(R):`. Le unita fisiche non sono specificate nel PDF.', '',
            '| PV | Tipo EPICS | Accesso | Presente |', '|---|---|---|---|']
    acc = {c['name'] for c in channels()}
    for c in channels('RFSEL001'):
        rows.append(f"| `{c['name']}` | {c['type']} | {c['access']} | {'tutti' if c['name'] in acc else 'anelli'} |")
    rows += ['', 'Diagnostica aggiuntiva: `Connected`, `LastError`, `LastErrorLong`, `InvalidCount`, `DataQuality` e PV standard iocmng.',
             'Le PV RW inviano comandi solo in simulazione finche il protocollo DCS non e implementato.',
             'I valori `_Raw` sono letture grezze; i DAC senza suffisso sono i setting pubblicati dal DCS.',
             '`LastReadTime` e Unix time della lettura della cache, non timestamp della misura.']
    (ROOT / 'docs' / 'PVS.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
