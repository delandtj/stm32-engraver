#!/usr/bin/env python3
"""PCBWay fabrication and assembly outputs (trial order next to the JLC set).

Usage: python3 tools/pcb5/pcbwayfab.py [board.kicad_pcb] [out_dir]

Defaults: graver-controller.kicad_pcb and fab-pcbway/. Writes:
  gerbers/ + <name>-gerbers.zip   same plot settings as pcbkit jlcfab
  <name>-bom-pcbway.csv           one line per part number: manufacturer, MPN,
                                  LCSC number as a sourcing reference, and
                                  whether an equivalent may be substituted
  <name>-centroid-pcbway.csv      KiCad rotations as drawn (NO JLC/EasyEDA
                                  corrections), mm, Y flipped like the Gerbers
  <name>-pcbway-notes.txt         order-form values and assembly notes

PCBWay sources by manufacturer part number, so the MPN field is the key and
the LCSC number is only a hint. Footprints without an MPN (wire pads,
mounting holes), DNP footprints and the refs in DO_NOT_FIT are left out of
the BOM and centroid file and listed in the notes.
"""
import csv
import os
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.environ.get('PCBKIT', os.path.expanduser('~/Electronics/pcbkit')))
import pcbnew  # noqa: E402
from pcbkit import jlc  # noqa: E402

# Decided but not yet taken out of the schematic. ref -> reason.
DO_NOT_FIT = {}

# MPN prefix -> manufacturer, and whether PCBWay may substitute an equivalent.
# Generic = standard-value passives and jellybean discretes in a standard
# package. Exact = the footprint or the circuit depends on this very part.
MAKERS = [
    (r'63ZLJ',            'Rubycon',            'equivalent OK: 470 uF 63 V low-ESR, D12.5 x 20 mm, 5 mm pitch'),
    (r'CC0',              'Yageo',              'equivalent OK'),
    (r'CL\d',             'Samsung Electro-Mechanics', 'equivalent OK (same value, voltage, dielectric)'),
    (r'0603B|0402CG',     'Fenghua',            'equivalent OK (same value, voltage, dielectric)'),
    (r'0603WA|0402WG',    'UNI-ROYAL',          'equivalent OK (same value and tolerance)'),
    (r'FRC',              'FOJAN',              'equivalent OK (same value, tolerance, power)'),
    (r'KT-0',             'Hubei KENTO',        'equivalent OK (same colour and package)'),
    (r'GZ1608',           'Sunlord',            'equivalent OK: 600 ohm at 100 MHz, 0603'),
    (r'SMBJ|SS1|BZT52|BSS123', 'any',           'equivalent OK (generic part number)'),
    (r'LBAT54S',          'LRC',                'equivalent OK: any BAT54S, SOT-23 (dual series Schottky, 30 V)'),
    (r'TYPE-C-31-M-12',   'Korean Hroparts Elec', 'EXACT: footprint is drawn for this connector'),
    (r'PZ254V',           'XFCN',               'equivalent OK: 1x5 2.54 mm vertical pin header'),
    (r'B\dB-XH-A',        'JST',                'equivalent OK: any XH 2.50 mm vertical THT header, same pin count (the polarised shroud is the point)'),
    (r'FXL0630',          'Changjiang Microelectronics (cjiang)', 'EXACT or ask first: 33 uH 6.6 x 7.0 mm, footprint specific'),
    (r'TS-1187A',         'XKB Connection',     'EXACT or ask first: footprint specific'),
    (r'X322525',          'YXC',                'equivalent OK: 25 MHz, 10 pF load, 3225 4-pad'),
    (r'IRLR3410',         'Infineon',           'EXACT'),
    (r'SI2309CDS',        'Vishay',             'EXACT'),
    (r'LM5164|TPS26602|UCC27517|TLV9062', 'Texas Instruments', 'EXACT'),
    (r'AP2112K',          'Diodes Incorporated', 'EXACT'),
    (r'STM32|USBLC6',     'STMicroelectronics', 'EXACT'),
    (r'PESD5V0S2BT',      'Nexperia',           'EXACT'),
]

GEN = 'KiLib_Generator'


def maker(mpn):
    for pat, name, note in MAKERS:
        if re.match(pat, mpn):
            return name, note
    sys.exit('no manufacturer entry for MPN %r: add it to MAKERS' % mpn)


def run(*args):
    r = subprocess.run(['kicad-cli', *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit('kicad-cli %s failed:\n%s%s' % (args[2], r.stdout, r.stderr))


def natural(r):
    return (re.sub(r'\d+', '', r), int(re.sub(r'\D', '', r) or 0))


def main(argv):
    pcb = argv[0] if argv else 'graver-controller.kicad_pcb'
    out = argv[1] if len(argv) > 1 else 'fab-pcbway'
    name = os.path.splitext(os.path.basename(pcb))[0]
    board = pcbnew.LoadBoard(pcb)
    mm = pcbnew.ToMM

    gdir = os.path.join(out, 'gerbers')
    shutil.rmtree(gdir, ignore_errors=True)
    os.makedirs(gdir)
    layers = jlc.gerber_layers(board.GetCopperLayerCount())
    run('pcb', 'export', 'gerbers', '--layers', layers, *jlc.GERBER_ARGS, '-o', gdir + '/', pcb)
    run('pcb', 'export', 'drill', *jlc.DRILL_ARGS, '-o', gdir + '/', pcb)
    zpath = os.path.join(out, name + '-gerbers.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)

    bom = {}       # LCSC number -> entry (same grouping as the JLC BOM)
    pos = []
    left_out = []
    for fp in sorted(board.GetFootprints(), key=lambda f: natural(f.GetReference())):
        ref = fp.GetReference()
        field = lambda n: fp.GetFieldText(n).strip() if fp.HasField(n) else ''
        mpn, lcsc = field('MPN'), field('LCSC')
        if ref in DO_NOT_FIT:
            left_out.append('%s  %s: DO NOT FIT, %s' % (ref, fp.GetValue(), DO_NOT_FIT[ref]))
            continue
        if fp.IsDNP():
            left_out.append('%s  %s: DNP in the schematic' % (ref, fp.GetValue()))
            continue
        if not mpn:
            left_out.append('%s  %s: no part, bare pads or hole' % (ref, fp.GetValue()))
            continue
        tht = bool(fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE)
        fpname = fp.GetFPID().GetLibItemName().wx_str()
        e = bom.setdefault(lcsc or mpn, {'refs': [], 'values': [], 'mpns': [], 'fp': fpname,
                                         'lcsc': lcsc, 'type': 'THT' if tht else 'SMD'})
        e['refs'].append(ref)
        if fp.GetValue() not in e['values']:
            e['values'].append(fp.GetValue())
        if mpn not in e['mpns']:
            e['mpns'].append(mpn)

        pads = list(fp.Pads())
        if tht and pads:   # centre of the pads; the footprint origin is pin 1
            xs = [mm(p.GetPosition().x) for p in pads]
            ys = [mm(p.GetPosition().y) for p in pads]
            x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        else:
            x, y = mm(fp.GetPosition().x), mm(fp.GetPosition().y)
        pos.append([ref, fp.GetValue(), fpname, '%.4f' % x, '%.4f' % -y,
                    '%g' % (fp.GetOrientationDegrees() % 360),
                    'Bottom' if fp.IsFlipped() else 'Top', 'THT' if tht else 'SMD'])

    entries = sorted(bom.values(), key=lambda e: natural(e['refs'][0]))
    bom_path = os.path.join(out, name + '-bom-pcbway.csv')
    mixed = []
    with open(bom_path, 'w', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(['Item #', 'Designator', 'Qty', 'Manufacturer', 'Mfg Part #', 'Description / Value',
                    'Package / Footprint', 'Type', 'LCSC # (reference)', 'Your Instructions / Notes'])
        for i, e in enumerate(entries, 1):
            name_, note = maker(e['mpns'][0])
            if len(e['mpns']) > 1:
                mixed.append('%s: %s' % (','.join(e['refs']), ' / '.join(e['mpns'])))
                note += '; also acceptable: ' + ', '.join(e['mpns'][1:])
            w.writerow([i, ','.join(e['refs']), len(e['refs']), name_, e['mpns'][0],
                        ' / '.join(e['values']), e['fp'], e['type'], e['lcsc'], note])

    pos_path = os.path.join(out, name + '-centroid-pcbway.csv')
    with open(pos_path, 'w', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(['Designator', 'Value', 'Package', 'Mid X (mm)', 'Mid Y (mm)', 'Rotation (deg)', 'Layer', 'Type'])
        w.writerows(pos)

    bb = board.GetBoardEdgesBoundingBox()
    drills = sorted({round(mm(p.GetDrillSize().x), 3) for fp in board.GetFootprints() for p in fp.Pads()
                     if p.GetDrillSize().x} |
                    {round(mm(t.GetDrillValue()), 3) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T})
    widths = sorted({round(mm(t.GetWidth()), 3) for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T})
    nparts = sum(len(e['refs']) for e in entries)
    smd = sum(len(e['refs']) for e in entries if e['type'] == 'SMD')
    exact = [e for e in entries if maker(e['mpns'][0])[1].startswith('EXACT')]
    with open(os.path.join(out, name + '-pcbway-notes.txt'), 'w') as f:
        f.write('''%(n)s - PCBWay order notes
Generated by tools/pcb5/pcbwayfab.py from %(pcb)s. Do not edit by hand.

PCB order form
  Board size          %(w).0f x %(h).0f mm, single pieces (no panel)
  Layers              4 (F.Cu signal, In1 GND plane, In2 +3V3 plane, B.Cu signal)
  Material            FR-4 TG150 or the default
  Thickness           1.6 mm
  Min track / space   %(tw).2f / 0.15 mm (6 / 6 mil class)
  Min hole            %(dr).2f mm (via drill)
  Finished copper     1 oz outer, 0.5 oz inner
  Surface finish      HASL lead-free is enough; ENIG is nicer for the QFN-48
                      and the 0.65 mm HTSSOP-16
  Via process         tenting vias
  Solder mask / silk  any
  Stackup             the default 4-layer 1.6 mm stackup is fine. No
                      controlled impedance needed (USB full speed, short run).

Assembly
  Sides               top side only
  Parts               %(np)d placements, %(nl)d BOM lines: %(smd)d SMD, %(tht)d through-hole
  Through-hole        C101 (470 uF electrolytic, observe polarity) and five
                      2.54 mm pin headers, all on the top side: J302 (1x5),
                      J201 J402 J403 (1x4), J401 (1x7)
  Files               %(n)s-bom-pcbway.csv, %(n)s-centroid-pcbway.csv
  Centroid file       rotations are KiCad's, as drawn in the Gerbers/silk
                      (0 deg = footprint library orientation, counter-clockwise
                      positive). Coordinates in mm, same origin as the Gerbers.

Notes for the assembler (paste into the order remarks)
  1. U103 (TPS26602PWPR, HTSSOP-16): the exposed pad is soldered to its own
     copper island (net RTN). It is NOT ground and must not be bridged to
     the surrounding GND copper.
  2. U301 (QFN-48) and U103 have exposed pads: please paste and reflow them.
  3. Lines marked "equivalent OK" in the BOM may be substituted with your
     stock brand at the same value, tolerance, voltage, dielectric and
     package. Lines marked EXACT must not be substituted without asking.
  4. Pin 1 / polarity is marked on the silkscreen for all ICs, diodes, LEDs
     and C101.
  5. The parts listed under "Not fitted" stay empty.

EXACT lines (%(ne)d)
%(exact)s

Not fitted (left out of the BOM and the centroid file)
%(left)s
''' % dict(n=name, pcb=os.path.basename(pcb), w=mm(bb.GetWidth()), h=mm(bb.GetHeight()),
           tw=widths[0], dr=drills[0], np=nparts, nl=len(entries), smd=smd, tht=nparts - smd,
           ne=len(exact),
           exact='\n'.join('  %-22s %s' % (e['mpns'][0], ','.join(e['refs'])) for e in exact),
           left='\n'.join('  ' + s for s in left_out)))

    print('gerbers + drill:', len(os.listdir(gdir)), 'files ->', zpath)
    print('BOM:', len(entries), 'lines,', nparts, 'parts ->', bom_path)
    print('centroid:', len(pos), 'placements ->', pos_path)
    print('track widths:', widths, 'drills:', drills)
    print('left out:', '; '.join(left_out))
    if mixed:
        print('NOTE: one LCSC number, several MPNs in the schematic:', '; '.join(mixed))


if __name__ == '__main__':
    main(sys.argv[1:])
