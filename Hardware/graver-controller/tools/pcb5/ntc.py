#!/usr/bin/env python3
"""NTC input protection and the pedal pull-down on the routed rev 2 board
(schematic 1835db9): adds R218 and D204, moves R217, frees R407 pad 1.

    kicad-cli sch export netlist --format kicadxml -o $SCRATCH/net.xml graver-controller.kicad_sch
    pcbkit mkboard $SCRATCH/net.xml . $SCRATCH/mk.kicad_pcb     # donor of the two new footprints
    python3 tools/pcb5/ntc.py $SCRATCH/mk.kicad_pcb
    pcbkit relink $SCRATCH/net.xml graver-controller.kicad_pcb --save $SCRATCH/rl.kicad_pcb
    cp $SCRATCH/rl.kicad_pcb graver-controller.kicad_pcb
    KRT_EXTRA="--ordering mps" pcbkit krt-reroute --keep NTC +3V3
    python3 tools/pcb5/ntc.py --post

One shot on the board as it was at c84c695 (it refuses when R218 is already
there). The old NTC net ran J201.3 -> F.Cu diagonal -> via (98.2, 65.8) ->
MCU pin 19 and on to C207 and R217 at the right edge. Now:

- R218 (10k series) sits ON that F.Cu diagonal at 45 deg, pad 1 towards
  J201, pad 2 towards the MCU; the diagonal is cut around it. Everything
  beyond it (MCU pin, the long run, C207) stays as it was and becomes the
  protected net NTC.
- R217 (10k pull-up) moves from the right-hand grid to the free spot right
  of J201 (below the pin legends), on the connector side of R218, with a
  track under J201.4 into the J201.3 pad.
- D204 (BAT54S clamp) goes below C207; KRT connects its three pads.
- The dead copper to the old R217 position and the +3V3 stub at R407 pad 1
  (now GND, the on-board pedal pull-down) are deleted; KRT's ground pass
  ties R407.1 to GND.

--post tidies what KRT (v0.24.0, 2026-11-13) drew for the two +3V3 pads: it
joined its vias to existing +3V3 copper with long B.Cu tracks although the
vias already tap the In2 plane, and used signal-size vias. The four B.Cu
tracks go and the two vias become 0.6 / 0.3 like every other power via.
The coordinates are that run's; after another KRT run check them.

D204 pad 1 (GND) is set to a solid zone connection: between the PEDAL_TIP
track above and the NTC track below only one thermal spoke fits.

The copper drawn here is given the old net NTC; relink then splits it by
connectivity into NTC and Net-(J201-Pin_3). Saves to scratch, copies only
the .kicad_pcb back.
"""
import math, os, shutil, sys
sys.path.insert(0, os.path.expanduser('~/Electronics/pcbkit'))
import pcbnew
from pcbkit.pcbtool import MM, P, mm, seq, tracks

PCB = 'graver-controller.kicad_pcb'
S = os.path.join(os.environ.get('SCRATCH', os.path.join(os.environ.get('XDG_RUNTIME_DIR', '/tmp'), 'graver-pcb5')), 'ntc')

PLACE = {                       # ref: (x, y, rot)
    'R218': (101.5, 62.5, 225),  # on the diagonal x + y = 164: pad 1 up-right (J201 side)
    'R217': (114.55, 56.4, 180), # right of J201 below the legends: pad 2 left, pad 1 (+3V3) right
    'D204': (130.6, 88.3, 0),    # pads 1 (GND) / 2 (+3V3) left, pad 3 (NTC) right
}
DIAG = ((98.2, 65.8), (103.3, 60.7))            # the F.Cu segment R218 replaces
DEAD = [                                         # (net, layer, a, b) segments to delete
    ('NTC', 'F.Cu', (126.4, 85.0), (127.2, 85.8)),   # C207.1 -> old R217.2
    ('NTC', 'F.Cu', (127.2, 85.8), (130.7, 85.8)),
    ('NTC', 'F.Cu', (130.7, 85.8), (131.1, 85.4)),
    ('NTC', 'F.Cu', (131.1, 85.4), (131.1, 84.4)),
    ('NTC', 'F.Cu', (131.1, 84.4), (131.8, 83.7)),
    ('NTC', 'F.Cu', (131.8, 83.7), (131.8, 82.5)),
    ('+3V3', 'F.Cu', (126.4, 61.8), (126.5, 61.7)),  # via -> R407.1
    ('+3V3', 'F.Cu', (126.5, 61.7), (126.5, 61.3)),
    ('+3V3', 'F.Cu', (126.5, 61.3), (126.0, 60.8)),
    ('+3V3', 'F.Cu', (126.0, 60.8), (126.0, 60.825)),
]


def near(p, q, tol=0.03):
    return math.hypot(mm(p.x) - q[0], mm(p.y) - q[1]) < tol


POST_DEAD = [((114.2, 62.4), (116.0, 62.4)), ((107.8, 68.8), (114.2, 62.4)),      # R217.1 via
             ((126.4, 84.0), (126.4, 88.2)), ((127.5, 82.9), (126.4, 84.0))]      # D204.2 via
POST_VIAS = [(116.0, 62.4), (126.4, 88.2)]


def save(b, n):
    os.makedirs(S, exist_ok=True)
    out = os.path.join(S, PCB); b.Save(out); shutil.copy(out, PCB)
    print('%s -> %s' % (n, PCB))


def post():
    b = pcbnew.LoadBoard(PCB)
    n = 0
    for t in tracks(b):
        if t.GetNetname() != '+3V3':
            continue
        if t.GetClass() == 'PCB_VIA':
            if any(near(t.GetPosition(), q) for q in POST_VIAS):
                v = pcbnew.Cast_to_PCB_VIA(t); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetDrill(MM(0.3)); n += 1
        elif t.GetLayer() == pcbnew.B_Cu and any(
                (near(t.GetStart(), a) and near(t.GetEnd(), c)) or (near(t.GetStart(), c) and near(t.GetEnd(), a))
                for a, c in POST_DEAD):
            b.Delete(t); n += 1
    assert n == len(POST_DEAD) + len(POST_VIAS), n
    save(b, 'post: %d items' % n)


def main():
    if sys.argv[1:] == ['--post']:
        return post()
    donor = pcbnew.LoadBoard(sys.argv[1])
    b = pcbnew.LoadBoard(PCB)
    assert b.FindFootprintByReference('R218') is None, 'already applied'

    def seg(net, layer, a, c):
        for t in tracks(b):
            if (t.GetClass() == 'PCB_TRACK' and t.GetNetname() == net and b.GetLayerName(t.GetLayer()) == layer
                    and ((near(t.GetStart(), a) and near(t.GetEnd(), c)) or (near(t.GetStart(), c) and near(t.GetEnd(), a)))):
                return t
        raise SystemExit('segment not found: %s %s %s %s' % (net, layer, a, c))

    # old copper at R217.1 (+3V3): whatever F.Cu track ends on the pad
    old1 = b.FindFootprintByReference('R217').FindPadByNumber('1')
    gone = [t for t in tracks(b) if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == '+3V3'
            and t.GetLayer() == pcbnew.F_Cu and (old1.HitTest(t.GetStart()) or old1.HitTest(t.GetEnd()))]
    gone += [seg(*d) for d in DEAD] + [seg('NTC', 'F.Cu', *DIAG)]
    for t in gone:
        b.Delete(t)

    for ref in ('R218', 'D204'):
        f = pcbnew.Cast_to_FOOTPRINT(donor.FindFootprintByReference(ref).Duplicate(False))
        b.Add(f)
        for p in seq(f.Pads()):
            p.SetNetCode(0)                      # relink assigns the nets
    for ref, (x, y, rot) in PLACE.items():
        f = b.FindFootprintByReference(ref)
        f.SetOrientationDegrees(rot)
        f.SetPosition(pcbnew.VECTOR2I_MM(x, y))

    def pad(r, n):
        p = b.FindFootprintByReference(r).FindPadByNumber(str(n)).GetPosition()
        return (round(mm(p.x), 4), round(mm(p.y), 4))

    def tr(pts, w=0.2):
        n = b.FindNet('NTC')
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c))
            t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(n); b.Add(t)

    r1, r2 = pad('R218', 1), pad('R218', 2)
    assert r1[0] > r2[0] and r1[1] < r2[1], (r1, r2)          # pad 1 up-right
    assert abs(r1[0] + r1[1] - 164.0) < 0.01 and abs(r2[0] + r2[1] - 164.0) < 0.01, (r1, r2)
    tr([DIAG[0], r2])                 # MCU side
    tr([r1, DIAG[1]])                 # J201 side
    p1, p2 = pad('R217', 1), pad('R217', 2)
    assert p2[0] < p1[0], (p1, p2)
    j3 = pad('J201', 3)
    tr([p2, (110.9, p2[1]), (j3[0] + 0.42, 55.5), (j3[0] + 0.42, 54.2)])   # under J201.4, into pad 3
    d1, d3 = pad('D204', 1), pad('D204', 3)
    assert d1[0] < d3[0] and d1[1] < pad('D204', 2)[1], (d1, d3)

    r202 = b.FindFootprintByReference('R202')            # gate pull-down 100k -> 10k
    r202.SetValue('10k'); r202.SetField('LCSC', 'C25804'); r202.SetField('MPN', '0603WAF1002T5E')
    b.FindFootprintByReference('D204').FindPadByNumber('1').SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    save(b, 'deleted %d segments, placed %s' % (len(gone), ', '.join(PLACE)))


if __name__ == '__main__':
    main()
