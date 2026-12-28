# Build guide: graver controller box, REV 1 boards

Updated 2026-12-28. For the two rev 1 boards (tag `rev1-ordered`) that go
to an outside builder. It is NOT the guide for rev 2 (`master`), which has
an input eFuse, thermal relief, pin headers and a pedal pull-down on the
board.

How to read this guide:

- Part A is for Jan. Everything that needs real electronics skill on a
  rev 1 board is done there, before the boards leave the bench.
- Part B is for the builder: no electronics background needed. The only
  solder joints are the cups on the back of the two round metal sockets
  and the two tabs of the power jack.
- `[PHOTO: ...]` marks a place where a photo goes. Take it during Jan's
  own first build.
- `TODO(Jan): ...` marks something the repo does not say. Do not guess it:
  Jan fills it in before the guide is handed over.

Plain rule for everyone: on rev 1, 24 V, the pedal, the temperature
sensor (NTC) and firing the handpiece have NEVER run on any board yet.
Board 1 has only been run from USB (display, knob, settings) and from a
bench supply with the fuse bridged. The first 24 V power-up and the first
strike are Jan's, on his bench, with a current-limited supply.

---------------------------------------------------------------------------

## Part A - Before handing over (for Jan)

Do every item on both boards. Write the board serial on its silk with a
marker. Tick the boxes on a printed copy and hand that copy over with the
board.

### A1 Why rev 1 needs this

| Rev 1 problem | Consequence | Fixed here by |
|---|---|---|
| F101 is 0437001.WR, a FAST 1 A fuse | Plugging live 24 V into C101 (470 uF) blows it (board 1 did) | A2 |
| R407 is a 100k pull-UP on the pedal tip | Unplugged pedal reads about 1.65 V = half pedal: it can fire | A3 |
| R202 (GATE_IN pull-down) is 100k | FET state in the ROM bootloader with 24 V present is unchecked | A4 |
| NTC (J201.3) runs straight to PB1 | 24 V or the coil spike on that wire kills the MCU pin | A5 |
| Every connector except USB-C is bare 1.0 mm holes | Looms must be soldered or headers fitted | A6 |
| GND pads are solid to the In1 plane (no thermal relief) | Hard joints; not for a beginner | A6, A7 |

### A2 F101: fast fuse to PTC

- [ ] Remove F101 (1206, near J101; silk "F101"). Hot air, or two irons.
- [ ] Fit Littelfuse 1206L035/30WR (LCSC C2153989): 0.35 A hold, 0.75 A
      trip, resets itself. It trips on heat, so the inrush into C101 does
      not trip it.
- [ ] Documented alternatives (Hardware/graver-controller/docs/parts-power.md):
      R+O SMD1206-050-30 (C46641016, 0.5 A hold, but Imax only 40 A), or a
      2 A slow-blow 1206 (survives the inrush but ages with every
      hot-plug). Never a wire bridge in a box that leaves the bench.
- [ ] Meter: J101 pad 2 (+) to the VIN side of F101 reads a few ohm or less.

`[PHOTO: F101 position before and after, with the PTC marking readable]`

Note: the PTC has been chosen on paper. TODO(Jan): record whether a
PTC-reworked board has actually survived a live 24 V plug-in. Until that is
done, rule 2 at the start of Part B stays "never hot-plug, ramp from 0 V".

### A3 Pedal: lift R407, pull-down instead

Decided 2026-12-06; value changed from 100k to 4.7k on 2026-12-28 for the
2-wire class pedal (120k foot off, 1k pressed). With 100k that pedal reads
about 1.5 V with the foot off, which is part-pressed.

- [ ] Lift R407 (0603, 100k, next to J402). Remove it completely.
- [ ] Fit a 4.7k on the BOARD, on the bottom side between J402 pad 1 (T)
      and pad 2 (RN), which is GND on rev 1. A leaded 1/4 W resistor
      soldered to the two header pins is fine; sleeve the legs.
- [ ] No resistor at the pedal socket.

Why on the board: with R407 gone and the resistor at the socket, a pedal loom
that is unplugged or falls off at J402 leaves TIP floating (only C405
10 nF and U401 on that pad), and a floating TIP can read as "pedal
pressed". On the board the pull-down also covers a loose or missing loom,
the same as rev 2. Pad 2 is unused by the pedal wiring.

- [ ] Check, no pedal plugged, loom connected: J402 pad 1 to GND reads
      about 4.7k.

`[PHOTO: R407 pads empty; the 4.7k on the J402 pins (bottom side)]`

### A4 R202 and DFU: flash with 24 V unplugged

- [ ] R202 stays 100k on rev 1 (rev 2 has 10k). Whether the gate driver
      input stays low in the ROM bootloader with 24 V present is NOT
      checked (bringup-checklist C5b). So: flash only from USB, with no
      24 V connected.
- [ ] Optional, if you want DFU in the field: do bringup-checklist C5b on
      one board (24 V on, BOOT0 + RESET, measure GATE_IN and that COIL_NEG
      still reads VIN through a 10k). Until then the builder is told never
      to hold the knob down while 24 V is connected (Part B, rule 3).

### A5 NTC input unprotected

On rev 1 J201 pad 3 goes straight to the MCU (PB1) with only R217 10k
pull-up and C207 100 nF. Rev 2 adds R218 and a BAT54S clamp. A short in the
handpiece cable between the NTC wire and the coil wires (about 54 V at
every strike on COIL_NEG, 24 V on VIN) kills the pin, possibly the chip.

- [ ] TODO(Jan): decide per box whether the NTC is wired at all on rev 1.
      Without it the firmware shows "--" for the handpiece temperature and
      the 70 C cut-out does nothing (temp None = allowed, analog.rs). With
      it, a damaged handpiece cable can kill the board.
- [ ] If not wired: leave GX12-4 pin 3 / J201 pad 3 empty and tell the
      builder (handpiece socket table in B5).

### A6 Headers in the loom holes (JST-XH, keyed)

Recommended: fit keyed JST-XH through-hole headers (B4B-XH-A, B7B-XH-A, top entry)
into the rev 1 holes, so every loom plugs in and the plug can only go in
one way round.

| Row | Pads | XH header | Silk on rev 1 (pad 1 first) |
|---|---|---|---|
| J201 handpiece | 4 | XH 4-pin | VI CN NT G |
| J401 display | 7 | XH 7-pin | G 3V CL DA RS DC BL |
| J402 pedal | 4 | XH 4-pin | T RN R S |
| J403 encoder | 4 | XH 4-pin | A G B SW |
| J101 power in | 2, 5.4 mm pitch | none (no header fits) | G + |
| J302 SWD | 5 | already fitted by JLC | |

Pad 1 is the square pad and the leftmost when you read the silk.

Fit check, worked out from the footprint (rev 1 board file: 1.0 mm drill,
1.7 mm pad, 2.54 mm pitch) and the usual XH data (2.50 mm pitch, 0.64 mm
square post). Verify both before buying 2 x 4 headers:

- Pitch: the error is 0.04 mm per step. 4-pin: the end pins sit 0.06 mm off
  their hole centre; 7-pin: 0.12 mm.
- Hole: a 0.64 mm square post has a 0.91 mm diagonal, so in a 1.00 mm hole
  it has 0.045 mm per side on the diagonal, minus the plating tolerance.
  Along the row there is 0.18 mm per side. With the corners in the hole the
  4-pin header is just in (corner radius about 0.50 mm in a 0.50 mm hole
  radius), the 7-pin end pins are not (about 0.54 mm): they will have to
  bend a little in the housing or be pressed in.
- TODO(Jan): test-fit one XH 4-pin and one XH 7-pin header into a rev 1
  board and check the JST XH datasheet's recommended hole size against
  1.0 mm finished. If the 7-pin does not go in cleanly, use a straight
  2.54 mm header on J401 only, with a polarised housing or a clear mark:
  a reversed display plug puts +3V3 on GND.

Soldering: all four rows have a GND pad without thermal relief (J201 pad 4,
J401 pad 1, J402 pads 2 and 4, J403 pad 2). Big chisel tip, 380-400 C
lead-free, preheat the board (HANDOFF "Rev 1 hand soldering").

- [ ] TODO(Jan): which way the XH latch side faces (towards the board edge
      or away). Same on all four rows, and the loom plugs made to match.
- [ ] Headers on the TOP side, straight, flat on the board.
- [ ] TODO(Jan): check that an XH plug plus the wire bend clears the cover.
      The Box check bodies (Box/README.md, "BoardHeaders") assume a 14 mm
      Dupont housing on the rev 2 headers; the board outline, holes and
      connector positions are identical on rev 1 and rev 2.

`[PHOTO: the four XH headers fitted, top side, latch orientation visible]`

#### The 24 V mix-up risk (read this)

J201, J402 and J403 are three identical 4-pin rows. A keyed XH header stops
a plug going in back to front. It does NOT stop a plug going onto the wrong
row:

- Handpiece plug on J402 (pedal) or J403 (encoder): J201 pad 1 carries the
  supply, 24 V. That lands on the pedal tip (U401 is a 5 V ESD diode) or on
  ENC_A (an MCU pin). Expect a dead board, possibly a smoking part, the
  moment 24 V is applied.
- Pedal or encoder plug on J201: 24 V goes out into the pedal or the
  encoder wiring; the encoder switch then joins VIN and COIL_NEG.
- Only the NTC input is protected, and only on rev 2.

So:

- [ ] Label every header on the board AND every loom plug with its name
      and a colour. TODO(Jan): confirm the colours; suggested: handpiece
      RED, pedal BLUE, encoder YELLOW, display WHITE (paint marker or
      heat-shrink on the housing, and a matching dot next to the header).
- [ ] Optional coding for the pedal: J402 pad 2 is unused. Pull pin 2 out
      of the J402 header (or cut it flush) and put a blank contact or a
      bit of pin in cavity 2 of the pedal plug: the pedal plug then fits
      only J402. It does not stop the handpiece plug going onto J402.
- [ ] Option that removes the worst case entirely: no header on J201; solder
      the handpiece loom straight into the J201 holes (ADR 0003 Decision 9,
      as originally planned). Then there is no 24 V plug to misplace.
      TODO(Jan): header or soldered loom on J201.

### A7 Power lead in J101

Power comes in on a panel-mount barrel jack in the rear wall of the cover,
rear-left (Box/README.md, ADR 0006; 12.3 mm thread, 12.6 mm hole, nut on
the inside). The brick plugs into the jack, so its plug pulls on the jack
and never on a solder joint: no cable hole, no cable tie. The path is:

brick plug -> barrel jack (rear wall) -> two short wires soldered to the
jack's tabs -> soldered into J101.

J101 is two 1.75 mm holes at 5.4 mm pitch (pad 1 G, pad 2 +), no header
fits. Pad 1 is a no-thermal-relief GND pad, so Jan solders both wires into
J101 here; the builder solders their other ends to the jack tabs (B6).

- [ ] Two wires into J101: GND into pad 1, +24V into pad 2, from the top
      side, soldered on the bottom. Tin the free ends and mark the + wire.
- [ ] TODO(Jan): the jack part bought, its nut size (JACK_NUT 15 mm across
      flats in the Box is a guess) and body diameter and depth (guesses:
      13 mm and 20 mm); measure them and update the Box cells.
- [ ] TODO(Jan): confirm the class brick is centre-positive (+24V on the
      centre pin), and which jack tab is the centre pin and which the
      sleeve (some jacks have a third, switch tab: leave it free).
- [ ] TODO(Jan): wire colours and gauge of the two jack wires, and their
      length: long enough to reach J101 from the jack with the cover lying
      open behind the tray (B6).
- [ ] Meter, before any power: J101 + to G not a short.

`[PHOTO: two jack wires soldered into J101, both sides, with the polarity marked]`

### A8 Looms

The builder only solders the GX12 cups and the two power jack tabs. Jan
supplies every loom with its board-end plug already made and its socket
end ready.

| Loom | Board end | Other end | Wires | Length |
|---|---|---|---|---|
| Handpiece | XH-4 plug for J201 (or soldered, A6) | tinned ends for the GX12-4 socket cups | 4 (3 if no NTC) | about 100 mm (ADR 0006) |
| Pedal | XH-4 plug for J402, cavity 2 empty | tinned ends for the GX12-3 socket cups | 2 (pads 1, 3) | TODO(Jan) |
| Encoder | XH-4 plug for J403 | soldered to the encoder lugs by Jan | 4 | TODO(Jan) |
| Display | XH-7 plug for J401 | 7-way female Dupont housing for the module header | 7 | TODO(Jan) |
| Power | soldered into J101 by Jan (A7) | tinned ends for the barrel jack tabs | 2 | TODO(Jan), A7 |

- [ ] Handpiece loom colours follow ADR 0001 (same on all handpieces and
      pigtails): pin 1 COIL+ red, pin 2 COIL- black, pin 3 NTC white, pin 4
      NTC return green.
- [ ] TODO(Jan): wire colours for the pedal, encoder and display looms.
- [ ] Encoder: A, C (middle of the three lugs), B on one side; the two
      switch lugs on the other. C goes to J403 pad 2 (GND) and is bridged
      to one switch lug at the encoder body; the other switch lug goes to
      pad 4 (SW). A to pad 1, B to pad 3 (ADR 0003 Decision 9).
- [ ] Display: match by the NAMES printed on the module, not by position
      (some 7-pin modules swap RES and DC): J401 1 GND, 2 VCC (+3V3), 3 SCL,
      4 SDA, 5 RES, 6 DC, 7 BLK.
- [ ] Keep the encoder loom away from the handpiece loom (A/B lines leave
      the board at 10k).

`[PHOTO: the four looms laid out and labelled]`

### A9 The pedal and its plug

The class pedal (decided 2026-12-28) is a 2-wire variable resistor on a
2-contact jack plug: 120k foot off, 1k fully pressed. Measure each pedal at
its plug before using it: about 120k released, about 1k pressed, a smooth
change in between.

TODO(Jan): jack socket in the box, or cut the jack plug off and fit a GX12-3
MALE plug. This guide and the box still assume the GX12-3, two pins used.

| Pedal wire | Board J402 pad | GX12-3 pin |
|---|---|---|
| A: jack plug sleeve | 1 TIP | TODO(Jan) |
| B: jack plug tip | 3 RING (3V3 via 1k) | TODO(Jan) |
| - | 2 RN and 4 SLV: unwired | third pin empty |

Neither pedal wire goes to GND. A short between the two wires reads as
"fully pressed", so sleeve both joints.

- [ ] TODO(Jan): fix the GX12-3 pin numbers above and use the same numbers
      in the box socket table (B5).
- [ ] Never a GX12-4 plug or socket for the pedal: it would mate with the
      handpiece socket and put 24 V into the pedal.

`[PHOTO: GX12-3 plug on the pedal cable, cups with pin numbers visible]`

### A10 Firmware

- [ ] Flash the current `master` firmware over USB DFU
      (`Firmware/graver-controller/tools/dfu.sh`; BOOT0 + RESET on a blank
      chip) or SWD (`probe-rs run --chip STM32F411CEUx`). USB only, no
      24 V (A4).
- [ ] After the restart: display on, heartbeat LED D301 blinking.
- [ ] TODO(Jan): record the firmware commit flashed: ______ .

### A11 First 24 V, first strike (Jan, bench supply)

Never run on any board yet. Follow docs/bringup-checklist.md A3 and A6:

- [ ] Bench supply on J101, 0 V, current limit 100 mA. Ramp up slowly to
      20 V: D104 green on, +5V 4.93-4.95 V, +3V3 3.25-3.35 V. U101 starts at
      about 14 V.
- [ ] TODO(Jan): idle current at 20 V and 24 V on board 1: ____ mA. This
      guide gives this number to the builder (B9 stage 2).
- [ ] Raise to 24 V: VIN on screen within 0.5 V of the supply.
- [ ] Gate off: COIL_NEG reads about VIN through a 10k from VIN.
- [ ] Pedal: heel reads 0, toe reads full; pedal unplugged reads 0 (C5).
- [ ] Handpiece at 24 V, limit 500 mA: strikes, rate follows the pedal,
      release stops it at once.
- [ ] NTC (if wired): about room temperature.
- [ ] Bringup-checklist B1 continuity on each finished box before the
      builder powers it up.

### A12 What goes to the builder

- [ ] 2 prepared boards (A2-A11 ticked), 2 sets of looms, 2 pedals with
      GX12-3 plugs, 2 handpieces with GX12-4 plugs.
- [ ] This guide with every TODO(Jan) answered, and the parts in B1.

---------------------------------------------------------------------------

## Part B - Building it (for the builder)

You will print a box, fit the board and the parts into it, solder seven or
eight joints on two round sockets and two on the power jack, and test it in four steps. Take your
time. If a test result is not what this guide says, stop and call Jan; do
not carry on "to see what happens".

Three rules that protect the board:

1. Never plug or unplug anything (handpiece, pedal, any loom) while power
   is connected. Unplug the power first. The round metal (GX12) plugs can
   touch the wrong pins for a moment while you push and screw them in, and
   one of those pins carries 24 V.
2. Never connect a live supply to the box. During the build, power comes
   only from a bench supply that you turn up slowly from 0 V. TODO(Jan):
   when the class brick may be plugged in live (see A2).
3. Never hold the knob pushed in while you switch the power on with the
   24 V supply connected. That is the "firmware update" mode, and on this
   board it has not been checked with 24 V present.

### B1 Parts per box

| Qty | Part | Notes |
|---|---|---|
| 1 | Printed tray | Box/tray.stl |
| 1 | Printed cover | Box/cover.stl |
| 1 | Prepared board, rev 1 | from Jan, serial on the board |
| 1 | Display 1.3 inch, 240x240, 7 pins | from Jan |
| 1 | Rotary encoder with its loom, 2 nuts | from Jan |
| 1 | Knob, up to 20 mm across | |
| 1 | GX12 4-pin panel socket (female) | handpiece |
| 1 | GX12 3-pin panel socket (female) | pedal |
| 1 | Panel-mount DC barrel jack, 12.3 mm thread, with its nut | power in, rear wall. TODO(Jan): part and nut size (A7) |
| 1 | Handpiece loom (XH-4 plug, red/black/white/green) | from Jan |
| 1 | Pedal loom (XH-4 plug, 2 wires) | from Jan |
| 1 | Display loom (XH-7 to 7-way socket) | from Jan |
| 8 | M3 heat-set inserts, short (e.g. M3 x 5.7 x 4.6) | |
| 4 | M3 x 6 screws | board to tray |
| 4 | M3 x 10 socket head screws (ISO 4762) | cover to tray, from below |
| 4 | Rubber feet, 10 mm across | |
| 1 | 24 V, 2 A power brick | its plug fits the barrel jack; TODO(Jan): centre-positive (A7) |
| 1 | Handpiece with GX12-4 plug, pedal with GX12-3 plug | from Jan |
| | Heat-shrink tube, 2-3 mm and 5 mm | over the solder cups |
| | Glue that can be peeled off again (hot glue or UHU) | display |

### B2 Tools

- 3D printer (PETG preferred, PLA works).
- Soldering iron with a heat-set insert tip (or a spare conical tip).
- Soldering iron for the GX12 cups, solder with flux core, helping hands.
- Multimeter with a beep (continuity) setting and an ohm setting.
- 2.5 mm hex key (M3 socket head), small screwdriver.
- Spanner or pliers for the GX12 nuts, the barrel jack nut and the
  encoder nuts.
- Side cutters, wire stripper, lighter or heat gun for heat-shrink.
- 3.5 mm drill bit (by hand is fine).
- Bench power supply 0-30 V with a current limit (borrow one from Jan),
  with a lead that ends in a plug for the barrel jack, and a USB-C cable and a USB charger or computer.

### B3 Print the parts

Settings from Box/README.md:

- PETG, 0.4 mm nozzle, 0.2 mm layers, 4 walls, 20 % gyroid infill.
- Tray: as exported, floor on the bed, no supports.
- Cover: as exported (it lies upside down, sloped top flat on the bed), no
  supports.
- The four screw holes in the tray bottom are closed by a thin skin
  (0.3 mm). Open each with the 3.5 mm drill, by hand.

`[PHOTO: tray and cover on the bed, as printed]`
`[PHOTO: tray underside, one screw hole opened]`

### B4 Heat-set inserts

Eight inserts: four in the tray (the four posts the board sits on, pressed
in from above) and four in the cover (the bottom ends of the four screw
posts at the corners, cover upside down).

1. Heat the insert tip, about 220-240 C for PETG. TODO(Jan): confirm the
   temperature for the filament used.
2. Set the insert straight on the hole, press gently and let it sink in
   by its own heat. Stop when it is flush with the top.
3. Do not push it deeper: the hole goes on below the insert on purpose,
   for the melted plastic.
4. Let it cool, then try an M3 screw by hand: it must go in easily.

`[PHOTO: insert on the hole before pressing]`
`[PHOTO: insert flush in a tray post]`
`[PHOTO: four inserts in the cover posts]`

### B5 Sockets, power jack, encoder and display in the cover

#### Encoder

Put one nut on the encoder shaft, push the shaft up through the hole in the
sloped top from inside, and put the second nut on from outside. Turn the
two nuts against each other until the encoder cannot turn. Knob on last.

`[PHOTO: encoder from inside with the inner nut, and from outside]`

#### Display

Do this before the cover goes on the tray.

1. Hold the cover with the sloped top towards you as it will sit on the
   desk, then turn it over to look inside.
2. The display slides in sideways from the LEFT (left as seen from the
   front of the box), glass side towards the window, the 7-pin header end
   towards the front.
3. Hold it flat against the inside of the top next to the left wall and
   push it to the right until it stops.
4. Check through the window that the picture area is centred.
5. Put one small dot of glue between the edge of the display board and the
   open (left) end of a rail. Keep glue well away from the glass.

`[PHOTO: display half slid in, showing the direction]`
`[PHOTO: display in place, the glue dot]`

#### GX12 sockets: where they go

The two sockets are on different walls:

- Handpiece socket (4-pin): the FRONT wall, the only hole there.
- Pedal socket (3-pin): the LEFT side wall (left as seen from the front),
  near the front corner (20 mm behind the front face, 18 mm up, the same
  height as the handpiece socket).

They are the same size; only the pin count tells them apart, so check the
pin count before you tighten the nut.

Push each socket through its hole from outside, nut on from inside,
tighten firmly. The pedal socket's nut sits close to the front-left screw
post (less than half a millimetre): turn it with the spanner in small
steps.

`[PHOTO: front wall from outside, handpiece socket fitted, label]`
`[PHOTO: left side wall from outside, pedal socket fitted, label]`

#### Barrel jack: where it goes

The power jack goes in the REAR wall, at the left end (seen from the
front), high up, above the big capacitor on the board. Push it through
from outside, nut on from inside, tighten firmly. Its two wires are
soldered later (B6), when the board is in the tray.

`[PHOTO: rear wall from outside, barrel jack fitted]`

#### GX12 sockets: the solder joints

These are the only joints you make. On the back of each socket the pins
end in little cups, with a number moulded next to each cup.
TODO(Jan): confirm the numbers are readable on the sockets bought, and add
a drawing if not.

How to solder a cup (same for every one):

1. Slide a 15 mm piece of thin heat-shrink over the wire first.
2. Fill the cup with solder: hold the iron on the cup, feed solder in
   until the cup is full.
3. Put the iron back on the cup, push the tinned wire end into the
   molten solder, take the iron away, hold the wire still for 3 seconds.
4. The joint must be shiny and the wire must not wiggle.
5. Slide the heat-shrink over the cup and shrink it.

Handpiece socket (GX12-4). Wire colours from ADR 0001; the loom's other end
plugs into J201 on the board (silk "J201 HANDPIECE").

| GX12-4 cup | Wire | Signal | Board J201 pad (silk) |
|---|---|---|---|
| 1 | red | COIL+, 24 V | 1 (VI) |
| 2 | black | COIL- | 2 (CN) |
| 3 | white | NTC (only if Jan wired it, A5) | 3 (NT) |
| 4 | green | NTC return, GND | 4 (G) |

`[PHOTO: GX12-4 back with cup numbers, before soldering]`
`[PHOTO: GX12-4 back, each cup soldered, before heat-shrink]`
`[PHOTO: GX12-4 back, finished with heat-shrink]`

Pedal socket (GX12-3). The loom's other end plugs into J402 (silk "PEDAL",
pads T RN R S).

| GX12-3 cup | Wire | Signal | Board J402 pad (silk) |
|---|---|---|---|
| TODO(Jan) | TODO(Jan) | pedal wire A (jack plug sleeve) | 1 (T) |
| TODO(Jan) | TODO(Jan) | pedal wire B (jack plug tip) | 3 (R) |
| third cup | - | empty | 4 (S), empty |
| - | - | nothing | 2 (RN), empty |

No resistor at this socket: the 4.7k pull-down is on the board (A3).

`[PHOTO: GX12-3 back with cup numbers]`
`[PHOTO: GX12-3 finished]`

Check each socket with the multimeter on beep, before it goes near the
board: each cup beeps to its own wire end at the plug, and no two cups beep
to each other.

### B6 Board into the tray

1. Lay the board on the four posts in the tray, components up, the USB-C
   socket at the rear wall opening.
2. Four M3 x 6 screws, finger tight plus a quarter turn. Do not crush the
   board.
3. Power wires: the two wires from J101 (Jan soldered them, A7) go to the
   barrel jack in the cover. Lay the cover upside down behind the tray,
   rear wall towards the tray, and solder each wire to its jack tab the
   same way as a GX12 cup (heat-shrink first):

| Jack tab | Wire | Board J101 pad |
|---|---|---|
| centre pin | + (marked) | 2 (+24V) |
| sleeve | GND | 1 (G) |
| switch tab, if there is one | nothing | - |

   TODO(Jan): which tab is which on the jack bought (A7). Check with the
   multimeter on beep: a plug pushed into the jack, its centre pin beeps
   to the + wire, its outside to the GND wire, and the two wires do not
   beep to each other.
4. Later, when the cover goes on (B8), the wires run down past the big
   capacitor to J101; keep them clear of the display.

`[PHOTO: board screwed into the tray, USB-C lined up with the opening]`
`[PHOTO: barrel jack back, both tabs soldered, heat-shrink on]`

### B7 Plug the looms in

Power off. Match the colour on each plug with the colour next to the
header. Every plug only goes in one way round; if it does not slide in, it
is turned round or on the wrong header. Never force it.

| Loom | Board header | Silk on the board | Colour (TODO(Jan), A6) |
|---|---|---|---|
| Handpiece socket | J201 | J201 HANDPIECE - VI CN NT G | |
| Pedal socket | J402 | PEDAL - T RN R S | |
| Encoder | J403 | J403 ENCODER - A G B SW | |
| Display | J401 | J401 DISPLAY - G 3V CL DA RS DC BL | |

Before closing the box, have Jan or a second person check the three 4-pin
plugs: handpiece on J201, pedal on J402, encoder on J403. A handpiece plug
on the pedal or encoder header puts 24 V where 3.3 V belongs and destroys
the board.

Multimeter check, power off (from bringup-checklist B1). Probe on the
loom wires at the back of the plug or at the socket cups:

- [ ] Handpiece plugged into its socket: J201 VI to CN about 141 ohm (the
      coil).
- [ ] J201 NT to G about 10k at room temperature (only if the NTC is
      wired).
- [ ] J201 VI to NT: no beep, very high ohms.
- [ ] No pin beeps to its neighbour on any header, except where both are
      GND (J402 RN and S; and with the pedal loom: see A3).

`[PHOTO: all four looms plugged in, labels readable]`

### B8 Close the box

1. Lay the looms so none is pinched by the cover, and keep the encoder
   loom away from the handpiece loom.
2. Lower the cover over the tray lip.
3. From below: four M3 x 10 screws through the tray into the cover posts.
4. Stick on the four rubber feet in the round recesses.

You may want to do B9 stages 1 and 2 before step 3, with the cover only
resting on the tray, so you can still reach inside.

`[PHOTO: box closed, front, knob and display visible]`

### B9 Testing, in four stages

Do the stages in order. Each stage stops at the first thing that is wrong.

#### Stage 1: USB only

No bench supply, no pedal, no handpiece. Plug a USB-C cable from a charger
or a computer into the rear of the box.

- [ ] The screen lights up within a few seconds and shows the run screen
      (six values and a status bar at the bottom).
- [ ] Status bar: LOW VIN (red). That is correct: there is no 24 V.
- [ ] SUPPLY reads 0 V or close to it.
- [ ] Turn the knob: STRENGTH (or RATE) changes, one step per click, both
      directions.
- [ ] Short press: the mode changes (Frequency mode: the knob sets
      STRENGTH; Strength mode: the knob sets RATE).
- [ ] Long press: the SETTINGS menu opens. Turn to move, press to change a
      row, "Exit" (or a long press) to leave.
- [ ] Set the language you want (Language row: English, Nederlands,
      Francais).
- [ ] Unplug USB, wait 10 seconds, plug in again: the language and values
      are still what you set (they save 3 seconds after the last change).

`[PHOTO: run screen on USB, LOW VIN status bar]`
`[PHOTO: settings menu]`

#### Stage 2: 24 V from the bench supply

Unplug USB. No pedal, no handpiece.

1. Set the bench supply to 0 V and its current limit to 100 mA, output
   OFF.
2. Plug the bench supply's barrel lead into the jack on the rear wall.
   Check polarity with the multimeter before you switch on: centre pin +
   (TODO(Jan): confirm centre-positive, A7).
3. Output ON at 0 V. Turn the voltage up slowly to 24 V, watching the
   current. If the supply hits its current limit (the CC light comes on and
   the voltage stops rising) and stays there after a second or two, turn
   it back to 0 V and stop.
4. The screen comes on at around 14-15 V. Below 15 V the status bar says
   LOW VIN.

- [ ] At 24 V: current about TODO(Jan) mA (A11).
- [ ] SUPPLY on screen within 0.5 V of the supply's own display.
- [ ] Status bar: READY (green) or RELEASE PEDAL (yellow) - see the table
      below. On this wiring the box cannot tell "no pedal" from "foot off".
- [ ] After 1 minute: nothing smells, the box is not warm.
- [ ] Turn the supply down to 0 V and switch the output off before going
      on.

#### Stage 3: pedal

Supply at 0 V and off. Plug the pedal into the 3-pin socket and screw the
collar on. Raise the current limit to 500 mA. Supply on, ramp to 24 V as
in stage 2.

- [ ] Foot off: READY (green).
- [ ] Press the pedal: status FIRING (cyan). There is no handpiece, so
      nothing moves; that is expected.
- [ ] Release: back to READY at once.
- [ ] Calibrate the pedal: open the menu (long press), go to "Pedal cal"
      and press the knob. The row then asks for three positions; press the
      knob at each: UP (foot off), HALF (pedal half way), DOWN (fully down).
      OK = stored. FAILED = try again. REVERSED = the positions were
      taken in the wrong order, try again; if it comes back, call Jan. Exit.
- [ ] Supply down to 0 V, off.

#### Stage 4: handpiece

Supply at 0 V and off. Plug the handpiece into the 4-pin socket, screw the
collar on. Lay the handpiece on the table, tip pointing away from you,
nothing in front of it. Current limit 500 mA. Supply on, ramp to 24 V.

- [ ] HANDPIECE shows a temperature near room temperature (NTC wired) or
      "--" (no NTC).
- [ ] Knob to a low STRENGTH (about 20 %), Frequency mode.
- [ ] Press the pedal lightly: the handpiece taps slowly. Further down:
      faster.
- [ ] Release: it stops IMMEDIATELY. If it does not stop, turn the supply
      off and call Jan.
- [ ] The supply's current reading jumps while striking and stays below
      the 500 mA limit.
- [ ] Two minutes at a normal setting: the handpiece is warm, not hot.
- [ ] Supply down to 0 V, off.

`[PHOTO: test set-up: bench supply, box, pedal, handpiece]`

Only after all four stages pass: the box goes to Jan for a last check
before the brick is plugged in.

### B10 What the status bar says

The bar at the bottom of the screen shows the one rule that blocks
striking, worst first (firmware src/control.rs, text in src/text.rs).

| English | Dutch | French | Colour | Meaning | What to do |
|---|---|---|---|---|---|
| STARTING | OPSTARTEN | DEMARRAGE | yellow | Waiting for the first measurements | Wait a second |
| OVERCURRENT | OVERSTROOM | SURINTENSITE | red | The coil current went over about 0.8 A; striking was cut | Lift your foot to clear it. If it comes back, stop: handpiece or cable fault |
| PEDAL? | PEDAAL? | PEDALE? | yellow | The pedal ring line reads low | Should not appear with this pedal wiring (unplugged also reads as foot-off). If it does: broken or shorted pedal wire, call Jan |
| LOW VIN | VOEDING LAAG | TENSION BASSE | red | Supply below 15 V: no brick, or USB only, or the supply sags | Normal on USB. On 24 V: check the supply |
| HOT | TE HEET | TROP CHAUD | red | Handpiece NTC at 70 C or more | Let it cool. Only with the NTC wired |
| RELEASE PEDAL | PEDAAL OMHOOG | LACHER PEDALE | yellow | The pedal has not been seen at rest since power-up, a block, the menu or a mode change | Lift your foot fully |
| FIRING | ACTIEF | ACTIF | cyan | Striking | - |
| READY | KLAAR | PRET | green (yellow below 18 V) | Armed, waiting for the pedal | Yellow READY: the supply is under 18 V, hits will be weak |

Note: with no pedal plugged in, rev 1 shows READY, not PEDAL?. The box
still cannot fire with the pedal out, because the pedal input then reads
"foot off".

The run screen cells: RATE (strikes per second), STRENGTH (%), ON TIME (ms
per strike), SUPPLY (volts), HANDPIECE (temperature, "--" without NTC),
DECAY (FAST or SLOW).

---------------------------------------------------------------------------

## Sources

docs/HANDOFF.md, docs/bringup-checklist.md, docs/bench-rig.md,
docs/adr/0001 (handpiece connector and colours), docs/adr/0003 Decision 9
(pad rows and pin order), docs/adr/0006 and Box/README.md (enclosure,
hardware, assembly), Hardware/graver-controller/docs/parts-power.md (F101),
Firmware/graver-controller/README.md and src/control.rs, src/text.rs,
src/ui.rs (status bar), and the rev 1 board file at tag `rev1-ordered`
(silk labels, drills, nets).
