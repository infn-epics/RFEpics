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
    for expression, value in [('pv0 == 1 && pv1 == 1 && pv2 == 0', 'true'),
                              ('pv0 != 1 || pv1 != 1 || pv2 != 0', 'false')]:
        prop(ET.SubElement(rule, 'exp', bool_exp=expression), 'value', value)
    prop(rule, 'pv_name', pv('CommandsEnabled'))
    prop(rule, 'pv_name', pv('Connected'))
    prop(rule, 'pv_name', pv('StartBusy'))


def button(root, name, value, text, x, y, width=52):
    obj = widget(root, 'action_button', name + '_' + str(value), x, y, width, 26,
                 pv_name=pv(name), text=text)
    action = ET.SubElement(ET.SubElement(obj, 'actions'), 'action', type='write_pv')
    prop(action, 'pv_name', pv(name))
    prop(action, 'value', value)
    prop(action, 'description', text)
    enable_commands(obj)


def open_ring_button(root, element, text, x):
    obj = widget(root, 'action_button', 'open_' + element, x, 24, 90, 26, text=text)
    action = ET.SubElement(ET.SubElement(obj, 'actions'), 'action', type='open_display')
    prop(action, 'file', 'RF_Ring.bob')
    prop(action, 'target', 'tab')
    prop(action, 'description', text)
    macros = ET.SubElement(action, 'macros')
    prop(macros, 'P', '$(P)')
    prop(macros, 'R', element)


def panel(root, title, x, y, rows, metadata):
    height = 66 + len(rows) * 34
    card = widget(root, 'rectangle', title + '_background', x, y, 450, height, line_width=1)
    color(card, 'background_color', (247, 248, 250))
    color(card, 'line_color', (199, 207, 216))
    label(root, title, x + 14, y + 10, size=18)
    label(root, 'Segnale', x + 14, y + 39, 200, 20, 11)
    label(root, 'Lettura', x + 215, y + 39, 90, 20, 11)
    label(root, 'Impostazione', x + 316, y + 39, 120, 20, 11)
    for i, (name, caption) in enumerate(rows):
        cy = y + 63 + i * 34
        label(root, caption, x + 14, cy, 195)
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
    height_node = prop(root, 'height', 0)
    color(root, 'background_color', (225, 230, 236))
    header = widget(root, 'rectangle', 'header', 0, 0, 1420, 75, line_width=0)
    color(header, 'background_color', (27, 44, 62))
    label(root, 'RF / ' + ('RING' if is_ring else 'ACCUMULATOR') + '   $(R)', 20, 14, 580, 40, 25, (255, 255, 255))
    button(root, 'SeqStart', 1, 'START', 610, 24, width=150)
    button(root, 'SeqReset', 1, 'RESET', 1030, 24, width=160)
    button(root, 'SeqRFOff', 1, 'RF OFF', 1220, 24, width=160)
    if not is_ring:
        open_ring_button(root, 'RFSEL001', 'Anello e−', 790)
        open_ring_button(root, 'RFSPS001', 'Anello e+', 890)
    for i, name in enumerate(('Connected', 'Simulation', 'CommandsEnabled')):
        x = 20 + i * 300
        label(root, name, x, 88, 220)
        widget(root, 'led', name, x + 225, 85, 24, 24, pv_name=pv(name))
    label(root, '0 = OFF / 1 = ON; TnrUp/TnrDw: inviare OFF per arrestare. Risposta DCS = accodato, non esito HW.', 20, 120, 1350, 24, 13)
    widget(root, 'textupdate', 'DataQuality', 900, 85, 500, 28, pv_name=pv('DataQuality'))
    label(root, 'START include TUNE', 20, 158, 170)
    widget(root, 'led', 'StartUseTune', 195, 158, 24, 24, pv_name=pv('StartUseTune'))
    button(root, 'StartUseTune', 0, 'Escludi TUNE', 235, 155, width=140)
    button(root, 'StartUseTune', 1, 'Includi TUNE', 390, 155, width=140)
    label(root, 'START:', 570, 158, 80)
    widget(root, 'textupdate', 'StartState', 650, 155, 360, 28, pv_name=pv('StartState'))
    label(root, 'TUNE ultimo START', 1070, 158, 200)
    widget(root, 'led', 'StartTuneUsed', 1290, 158, 24, 24, pv_name=pv('StartTuneUsed'))
    metadata = {c['name']: c for c in channels(element)}
    sections = [
        ('RF', [('RFOnOff', 'RF ON/OFF'), ('RFLevRef', 'RF level'), ('AbsPhsR', 'RF Phase'), ('IMPCW', 'CW / IMP')]),
        ('Amplitude loop', [('AGCOnOff', 'ON/OFF'), ('AGCGain', 'gain'), ('RFLvRefA', 'level (off)'), ('AGCWP', 'W.P.')]),
        ('Cavity voltage', [('RFLevel', 'Voltage [kV]')]),
        ('Klystron power', [('RFFrw', 'forward [kW]'), ('RFRvrsm', 'reverse [kW]')]),
        ('Cavity phase', [('PhsFdbkO', 'ON/OFF'), ('PhsLpGn', 'gain'), ('PhsFdbkR', 'ref (OFF)'),
                          ('PhaseWP', 'W.P.'), ('PhsFdbk', 'ph. detect'),
                          ('PhsWndwP', 'WINDOW high threshold'), ('PhsWndwM', 'WINDOW low threshold')]),
        ('TUNER', [('TnrWP', 'Tuning'), ('TnrPhsSh', 'detuning angle'), ('tunerPosition', 'position'),
                   ('TnrMnAt', 'Man / Auto'), ('TnrUp', 'UP'), ('TnrDw', 'DOWN'),
                   ('TnrUpLSw', 'UP limit'), ('TnrDwLSw', 'DOWN limit')]),
        ('0-mode feedback', [('ZMdFdbkO', 'ON/OFF'), ('ZMdFdbkP', 'reference'),
                             ('ZMdFdbk', 'W.P.'), ('BeamPhs', 'beam phase'), ('ErInOnOf', 'ErIn OnOf')]),
        ('Allarmi', [('PLCAllar', 'INTLK'), ('FstIntlk', 'FastIntk'), ('ResetPLC', 'ResetPLC diretto')]),
        ('Stato DCS', [('OnLine', 'OnLine'), ('ByPass', 'ByPass'), ('Remote', 'Remote'), ('Busy', 'Busy')]),
    ]
    if is_ring:
        sections += [
            ('RF feedback', [('RfFbkOn', 'ON/OFF (0 / 5)'), ('Amplitud', 'amplitude'),
                             ('phaseFbk', 'phase'), ('SlopeFbk', 'slope'), ('ZeroFbk', 'zero'),
                             ('SlideFbk', 'Slide')]),
            ('Klystron phase loop', [('KlyFbkOn', 'ON/OFF (0 / 5)'), ('ManPhKly', 'man phase'),
                                    ('WpKlyFbk', 'W.P.'), ('PhErrKly', 'phase error'),
                                    ('LowThKly', 'WINDOW low threshold'), ('HigThKly', 'WINDOW high threshold')]),
            ('Klystron Ready', [('Klystron', 'Klystron value')]),
        ]
    row_bottom = [205, 205, 205]
    for i, (title, rows) in enumerate(sections):
        column = i % 3
        row_bottom[column] += panel(root, title, 20 + column * 465, row_bottom[column], rows, metadata) + 12
    bottom = max(row_bottom) + 18
    height_node.text = str(bottom + 70)
    label(root, 'Comando', 20, bottom - 30, 140)
    widget(root, 'textupdate', 'CommandStatus', 170, bottom - 30, 300, 26, pv_name=pv('CommandStatus'))
    widget(root, 'textupdate', 'LastCommand', 480, bottom - 30, 440, 26, pv_name=pv('LastCommand'))
    widget(root, 'textupdate', 'CommandError', 930, bottom - 30, 470, 26, pv_name=pv('CommandError'))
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
             'Le PV RW inviano SETT/SWTC quando dcs_enabled=true; altrimenti il driver reale rifiuta le scritture.',
             '`SeqReset` e `SeqRFOff`: scrivere 1 per avviare RESET/RF OFF; il framework ripristina 0 al termine, anche su errore.',
             '`SeqStart`: avvia START; `StartUseTune` (0/1) seleziona TUNE per la prossima esecuzione. Default true da start_use_tune.',
             '`StartState`, `StartBusy` e `StartTuneUsed` indicano passo corrente, esecuzione in corso e opzione acquisita all\'avvio.',
             '`CommandsEnabled` indica configurazione abilitata, non connessione TCP o successo HW.',
             '`CommandStatus`/`CommandError` conservano l\'esito fino al prossimo comando; `LastCommandTime` e Unix time della richiesta.',
             'I valori `_Raw` sono letture grezze; i DAC senza suffisso sono i setting pubblicati dal DCS.',
             '`LastReadTime` e Unix time della lettura della cache, non timestamp della misura.']
    (ROOT / 'docs' / 'PVS.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
