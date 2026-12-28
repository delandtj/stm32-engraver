#!/usr/bin/env python3
"""Keyed JST XH connectors on the routed rev 2 board (schematic 648e5d8):
J101 XH-2, J402 XH-3, J201 XH-4, J403 XH-5, J401 XH-7, one pin count each.

    kicad-cli sch export netlist --format kicadxml -o $SCRATCH/net.xml graver-controller.kicad_sch
    pcbkit mkboard $SCRATCH/net.xml . $SCRATCH/mk.kicad_pcb     # donor of the five footprints
    python3 tools/pcb5/xh.py $SCRATCH/mk.kicad_pcb
    pcbkit relink $SCRATCH/net.xml graver-controller.kicad_pcb --save $SCRATCH/rl.kicad_pcb
    cp $SCRATCH/rl.kicad_pcb graver-controller.kicad_pcb
    KRT_EXTRA="--ordering mps" pcbkit krt-reroute --keep VIN /Driver/COIL_NEG \
        /Driver/SHUNT_HI Net-(Q201-G) OC_TRIP Net-(J101-Pin_2) Net-(J201-Pin_3) \
        +3V3 LCD_SCK LCD_MOSI LCD_RST LCD_DC Net-(J401-Pin_7) Net-(J402-Pin_1) \
        Net-(J402-Pin_2) ENC_A ENC_B ENC_SW
    python3 tools/pcb5/xh.py --post

One shot on the board as it was at 6ff53cb (it refuses once J201 carries an
XH footprint). The five old pad rows are deleted with the copper that ended
on them and replaced by the donor's XH footprints; relink puts the nets back
and KRT closes what the move opened.

Geometry. The XH body is 5.75 mm deep (2.45 in front of the pin row, 3.40
behind it) against the pin header's 2.54, so the courtyard is 6.75 mm deep
and the rear band between the board edge and Q201 was 6.74. Hence:

- the rear pin row moves from y 53.5 to 53.0 (silk 0.2 mm clear of the edge
  cut) and Q201 drops 0.5 mm to y 62.0. The gaps left to Q201 (0.34), R201
  (0.28), D201 (0.30) and U401 (0.36) are under place.py's 0.5 mm house rule
  but well clear of a DRC courtyard overlap; see ALLOW there.
- R217 (NTC pull-up, which must stay on the connector side of R218) no
  longer fits beside J201; it turns 90 deg and takes the 1.56 mm slot
  between the two rear connectors.
- J201 slides 2.5 mm left to make that slot, J402 1.75 mm right.
- the front row moves from y 106.5 to 105.5, which keeps the deeper body
  1 mm inside the front edge; J401 and J403 keep their pin 1 x.

Pin 1 stays leftmost everywhere and the pitch is 2.50 instead of 2.54, so
every pad in a row except pin 1 shifts a little. Saves to scratch and copies
only the .kicad_pcb back.

--post cleans up after KRT (v0.24.0). Its coordinates are this run's; after
another run check them against the DRC report.

- an 0.8 mm B.Cu stub on Net-(Q201-G) at (104.8, 68.5) with a via at neither
  end, which DRC counts as the net's second island. The gate is already
  whole on F.Cu through R201.1.
- the tail of the OC_TRIP diagonal at Q201: the branch to the via at
  (103.1, 65.5) leaves it 0.28 mm along, the rest dangles. Trimmed, not
  deleted - pcbkit prune would delete the whole segment and take the branch
  with it (it did, and build.sh finish then reported 2 unconnected).
- C101's silk reference moves below the cap. The spot pcbkit silk used to
  put it in, between the cap and J101, is now inside the XH-2 courtyard, and
  silk's fallback (inside the part's own courtyard) lands it on the cap's
  own 12.5 mm silk circle.
- J403 pad 2 (GND) connects solidly to the zones instead of with spokes, as
  D204 pad 1 does. Only one spoke reaches it: the pads are 0.8 mm apart, so
  no sideways spoke fits, and the B.Cu LCD_RST run 1.6 mm above the row
  leaves no pour for an upward one. The In1 plane and the pour below the row
  still reach the pad; it is the one GND pin on the board that a hand iron
  will find heavy.
"""
import os, shutil, sys
sys.path.insert(0, os.path.expanduser('~/Electronics/pcbkit'))
import pcbnew
from pcbkit.pcbtool import mm, seq, tracks

PCB = 'graver-controller.kicad_pcb'
S = os.path.join(os.environ.get('SCRATCH', os.path.join(os.environ.get('XDG_RUNTIME_DIR', '/tmp'), 'graver-pcb5')), 'xh')

SWAP = {                        # ref: (pin 1 x, pin 1 y, rot) - row runs +x, pin 1 left
    'J101': (61.0, 53.0, 0),    # power in, pad 1 GND; 0.56 mm clear of the MH401 courtyard
    'J201': (102.0, 53.0, 0),   # handpiece 1..4
    'J402': (118.75, 53.0, 0),  # pedal 1..3
    'J401': (80.0, 105.5, 0),   # display 1..7
    'J403': (101.5, 105.5, 0),  # encoder 1..5
}
MOVE = {                        # parts the bigger bodies push out of the way
    'Q201': (108.0, 62.0, 90),   # 0.5 mm down, tab still towards J201 pin 2
    'R217': (114.0, 54.5, 270),  # upright between J201 and J402, pad 2 (NTC) down
}


def save(b, n):
    os.makedirs(S, exist_ok=True)
    out = os.path.join(S, PCB)
    b.Save(out)
    shutil.copy(out, PCB)
    print('%s -> %s' % (n, PCB))


def place(f, x, y, rot):
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I_MM(x, y))


def pbox(p, grow):
    q = p.GetBoundingBox()
    return (mm(q.GetLeft()) - grow, mm(q.GetTop()) - grow,
            mm(q.GetRight()) + grow, mm(q.GetBottom()) + grow)


def padbox(f, grow=0.5):
    """The pad row's bounding box plus a margin: the copper that has to go.
    Not the courtyard - the USB CC2 run passes under J201's body corner and
    there is nothing there for it to hit."""
    qs = [p.GetBoundingBox() for p in seq(f.Pads())]
    return (min(mm(q.GetLeft()) for q in qs) - grow, min(mm(q.GetTop()) for q in qs) - grow,
            max(mm(q.GetRight()) for q in qs) + grow, max(mm(q.GetBottom()) for q in qs) + grow)


def crosses(box, pts):
    """Segment (or point) against an axis-aligned box, Liang-Barsky."""
    x0, y0, x1, y1 = box
    (ax, ay), (bx, by) = pts[0], pts[-1]
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return True
    t0, t1 = 0.0, 1.0
    for p, q in ((-(bx - ax), ax - x0), (bx - ax, x1 - ax),
                 (-(by - ay), ay - y0), (by - ay, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
    return t0 <= t1


def sweep(b, boxes, pads):
    """Delete copper meeting a box (its own half width counts) or ending on a
    pad; return (count, nets)."""
    gone, nets = [], set()
    for t in b.Tracks():
        via = t.GetClass() == 'PCB_VIA'
        pts = [t.GetPosition()] if via else [t.GetStart(), t.GetEnd()]
        xy = [(mm(p.x), mm(p.y)) for p in pts]
        h = mm(t.Cast().GetWidth(pcbnew.F_Cu) if via else t.GetWidth()) / 2
        if any(crosses((q[0] - h, q[1] - h, q[2] + h, q[3] + h), xy) for q in boxes) \
                or any(p.HitTest(q) for p in pads for q in pts):
            gone.append(t)
            nets.add(t.GetNetname())
    for t in gone:
        b.Delete(t)
    return len(gone), nets


POST_STUB = ('Net-(Q201-G)', 'B.Cu', (104.8, 68.5), (105.6, 68.5))
POST_TRIM = ('OC_TRIP', 'F.Cu', (103.9, 66.6), (104.9, 65.6), (104.1, 66.4))
C101_REF = (54.5, 72.6)                 # clear of the cap silk and of C102/C105


INSIDE = {                      # ref: (legends, y of the text line)
    'J201': (['VI', 'CN', 'NT', 'G'], 54.7),
    'J402': (['T', 'R', 'S'], 54.7),
    'J401': (['G', '3V', 'CL', 'DA', 'RS', 'DC', 'BL'], 107.2),
}
GROUP = 'xh-legends'


def legends(b):
    """Pin legends inside the connector outline. pcbkit connlabels puts them
    beside the body, and beside J201, J402 and J401 there is no longer room:
    the XH bodies leave 0.3 mm to the next courtyard and 0.25 mm to the board
    edge. The band between the pad row and the body's own inner silk line is
    free, so the legends go there - readable on the bare board and in the
    assembly drawing, under the housing once it is fitted. Keying and five
    different pin counts are what stop a wrong plug; these are for whoever
    crimps the loom."""
    for g in seq(b.Groups()):
        if g.GetName() == GROUP:
            return 0                                    # already applied
    g = pcbnew.PCB_GROUP(b)
    g.SetName(GROUP)
    b.Add(g)
    n = 0
    for ref, (leg, y) in INSIDE.items():
        f = b.FindFootprintByReference(ref)
        for p, s in zip(sorted(seq(f.Pads()), key=lambda p: int(p.GetNumber())), leg):
            t = pcbnew.PCB_TEXT(b)
            t.SetText(s)
            t.SetLayer(pcbnew.F_SilkS)
            t.SetPosition(pcbnew.VECTOR2I_MM(round(mm(p.GetPosition().x), 3), y))
            t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
            t.SetTextThickness(pcbnew.FromMM(0.15))
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
            t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            b.Add(t)
            g.AddItem(t)
            n += 1
    return n


J201_LABEL = (98.59, 53.8)              # upright, between J301's silk and J201's
USB_MODEL = '${KIPRJMOD}/3d/USB_C_HRO_TYPE-C-31-M-12.step'


def j201_label(b):
    """connlabels finds no room beside J201 and drops the label inside the USB
    outline, where it names the wrong connector and the shell covers it. The
    1.54 mm slot between the two silk outlines takes it upright. Run --post
    again after pcbkit connlabels, which puts it back."""
    for t in seq(b.GetDrawings()):
        if t.GetClass() == 'PCB_TEXT' and t.GetText() == 'J201':
            p = t.GetPosition()
            if (round(mm(p.x), 2), round(mm(p.y), 2)) == J201_LABEL:
                return 0
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
            t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            t.SetTextAngleDegrees(90)
            t.SetPosition(pcbnew.VECTOR2I_MM(*J201_LABEL))
            return 1
    raise SystemExit('no J201 label on the board')


def usb_model(b):
    """KiCad ships no 3D model for J301. This is the one EasyEDA / LCSC serves
    for C165948; rotation and offset put its pegs, legs and tails on the pads."""
    models = b.FindFootprintByReference('J301').Models()
    if len(models) == 1 and models[0].m_Filename == USB_MODEL:
        return 0
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = USB_MODEL
    m.m_Rotation = pcbnew.VECTOR3D(0, 0, 180)
    m.m_Offset = pcbnew.VECTOR3D(0, -1.05, 0)
    models.clear()
    models.push_back(m)
    return 1


def seg(b, net, layer, a, c):
    hit = [t for t in tracks(b) if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == net
           and b.GetLayerName(t.GetLayer()) == layer
           and {(round(mm(p.x), 2), round(mm(p.y), 2)) for p in (t.GetStart(), t.GetEnd())} == {a, c}]
    return hit[0] if len(hit) == 1 else None


def post():
    b = pcbnew.LoadBoard(PCB)
    n = 0
    t = seg(b, *POST_STUB)
    if t is not None:
        b.Delete(t)
        n += 1
    net, layer, a, c, end = POST_TRIM
    t = seg(b, net, layer, a, c)
    if t is not None:
        if (round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2)) == a:
            t.SetEnd(pcbnew.VECTOR2I_MM(*end))
        else:
            t.SetStart(pcbnew.VECTOR2I_MM(*end))
        n += 1
    r = b.FindFootprintByReference('C101').Reference()
    if (round(mm(r.GetPosition().x), 2), round(mm(r.GetPosition().y), 2)) != C101_REF:
        r.SetPosition(pcbnew.VECTOR2I_MM(*C101_REF))
        n += 1
    p = b.FindFootprintByReference('J403').FindPadByNumber('2')
    if p.GetLocalZoneConnection() != pcbnew.ZONE_CONNECTION_FULL:
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        n += 1
    n += legends(b)
    n += j201_label(b)
    n += usb_model(b)
    assert n, 'nothing to do (already applied, or another KRT run)'
    save(b, 'post: %d fixes applied' % n)


def main():
    if sys.argv[1:] == ['--post']:
        return post()
    donor = pcbnew.LoadBoard(sys.argv[1])
    b = pcbnew.LoadBoard(PCB)
    assert 'PinHeader' in str(b.FindFootprintByReference('J201').GetFPIDAsString()), 'already applied'

    # Everything in the way goes: anything meeting the old or the new
    # connector pad row (a stub left inside one would land in the pad of
    # the next net along, the rows being 0.04 mm per pin out of step now),
    # and anything ending on a pad of the two parts that only move.
    boxes = [padbox(b.FindFootprintByReference(r)) for r in SWAP]
    for ref, (x, y, rot) in SWAP.items():
        f = donor.FindFootprintByReference(ref)
        place(f, x, y, rot)
        boxes.append(padbox(f))
    pads = [p for r in MOVE for p in seq(b.FindFootprintByReference(r).Pads())]
    n1, nets = sweep(b, boxes, pads)

    for ref in SWAP:
        b.Delete(b.FindFootprintByReference(ref))
    for ref in SWAP:
        f = pcbnew.Cast_to_FOOTPRINT(donor.FindFootprintByReference(ref).Duplicate(False))
        b.Add(f)
        for p in seq(f.Pads()):
            p.SetNetCode(0)                      # relink assigns the nets
    for ref, (x, y, rot) in list(SWAP.items()) + list(MOVE.items()):
        place(b.FindFootprintByReference(ref), x, y, rot)

    # Q201 and R217 land on copper that was drawn around their old outline
    # (the VIN run beside the FET tab, the OC_TRIP run past its gate pad):
    # anything now within a pad's clearance of them goes too.
    moved = [p for r in MOVE for p in seq(b.FindFootprintByReference(r).Pads())]
    n2, more = sweep(b, [pbox(p, 0.25) for p in moved], moved)
    nets |= more

    for ref in SWAP:
        f = b.FindFootprintByReference(ref)
        p1 = f.FindPadByNumber('1').GetPosition()
        assert abs(mm(p1.x) - SWAP[ref][0]) < 0.01 and abs(mm(p1.y) - SWAP[ref][1]) < 0.01, ref
        xs = sorted(round(mm(p.GetPosition().x), 3) for p in seq(f.Pads()))
        assert xs[0] == round(SWAP[ref][0], 3), (ref, xs)       # pin 1 leftmost

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())        # so relink reads clean fills
    save(b, 'deleted %d + %d tracks/vias, swapped %s, moved %s'
         % (n1, n2, ', '.join(SWAP), ', '.join(MOVE)))
    print('nets to reroute: %s' % ' '.join(sorted(n for n in nets if n)))


if __name__ == '__main__':
    main()
