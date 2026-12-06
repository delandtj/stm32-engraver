# Graver controller enclosure

Printed wedge enclosure for the graver controller board, per
docs/adr/0006-enclosure.md: a tray (floor, PCB bosses, lip) and a cover
(sloped top with display holder and encoder, sockets in front and rear walls),
joined with four M3 screws from below. The cover top carries only the display
window and the encoder; there are no screw heads on top and no poke holes (DFU
is entered by holding the encoder push at power-up).

## Files

- enclosure.FCStd - FreeCAD model: spreadsheet `Params`, solids `Tray`, `Cover`,
  `PCB` (reference board: slab, holes, C101, J301) and a `Checks` group
  (display module, encoder, front and rear GX12 keep-out bodies, board parts envelope).
  `PCB` and `Checks` are reference only and never exported.
- build_enclosure.py - regeneration macro. All geometry comes from `Params`.
- tray.stl, cover.stl - print-ready, already in print orientation.
- tray.step, cover.step - same parts in assembly position.
- preview-assembly.png, preview-cover-underside.png - screenshots.

## Changing the design

1. Open enclosure.FCStd in FreeCAD (1.0 or newer).
2. Edit the value in column B of `Params` (the cell alias is the name in
   column A, e.g. WALL, STANDOFF, TILT, H_FRONT, FRONT_BAY, DISP_T).
   Rows marked TBD in column C are placeholders: measure the real part.
3. Macro > Macros... > select build_enclosure.py (add Box/ as the user macro
   folder, or use "Execute macro" from the file) > Execute.
   The macro rebuilds Tray, Cover, PCB and Checks, prints the box size and a
   clearance table to the report view, rewrites the four export files and saves
   the document. Set `EXPORT = False` at the top to skip exports.
4. Check the clearance table: every "common" volume must be 0, except
   Tray/PCB and Tray/Cover which touch by design.

Display holder follows the vendor drawing of the 1.3 in module: PCB DISP_W x
DISP_L x DISP_PCB_T (27.5 x 39 x 1.2), backlight BL_W x BL_L at BL_Y0, active
area DISP_ACTIVE at AA_Y0 (window centred on the AA, 17.92 mm from the header
edge), header row HDR_Y with front pin tails HDR_FRONT (the top skin is
relieved over them), FPC_RELIEF at the far end. DISP_T is a formula
(DISP_PCB_T + LCD_T); LCD_T = 1.9 measured 2026-10-19 (module 3.1 total).

Check bodies (group Checks): BoardHeaders are the rev 2 board pin headers
with a Dupont housing on each (HDR_PLUG_H), DisplaySweep is everything the
display passes through while sliding in. The macro prints their clearances.

Cells most likely to change after measuring: DISP_ACTIVE, ENC_BUSH,
GX12_D, GX12_NUT, GX12_DEPTH (both sockets). After changing the GX12 sizes, check
the pedal socket line the macro prints (gaps to the screw boss and the board).
Display rails: the module slides in sideways (DISP_ENTRY: -1 from the left,
+1 from the right). RAIL_SKIP_X keeps the entry end of the rails open so the
module fits between the rail mouth and the side wall (the macro prints the
slide-in run and its margin; keep the margin above 0). DISP_LIP_HDR is the
lip at the header end; keep it under 1.2 or it hits the header body.
No latch: the display is fixed with a dot of glue (see Assembly). Power barrel jack (rear wall, rear-left): JACK_THREAD, JACK_CLR, JACK_NUT, JACK_BODY_D, JACK_DEPTH, JACK_X, JACK_Z, COL_RL_DY.

The macro rewrites the sheet in its own order on every run and keeps the
values already in it; a cell whose alias the macro no longer uses is dropped.
Layout cells: DISP_KX, ENC_KX, GX12_KX, GX12_Z, PEDAL_SY, PEDAL_SZ
(KiCad x coordinates or heights).

## Printing (Creality K2 Plus, 0.4 nozzle)

- Material: PETG preferred (insert heat, toughness); PLA works.
- 0.2 mm layers, 4 walls (the 2.4 mm walls come out solid), 20 % gyroid infill.
- Tray: as exported, floor on the bed. No supports. The foot recesses
  (10 mm discs) and the screw counterbores (6 mm discs) are flat bridges;
  each counterbore is closed by a 0.3 mm sacrificial layer (SAC_LAYER) over
  the screw hole - push the screw through it or open it with a 3.5 mm drill.
- Cover: as exported, upside down with the sloped top flat on the bed (the
  model is rotated 165 deg about X). No supports. The display rail lips
  have a 60 deg underside (LIP_ANGLE): the module PCB rests on the slope
  line at its edge. The window chamfer is 60 deg (WIN_CHAMF_ANGLE). Both GX12
  holes are teardrops pointing to the rim (TEARDROP_ANGLE 60),
  truncated flat 0.5 mm inside the nut's across-flats circle so the shape is
  hidden under the nut. The pedal hole is in the side wall, which stays
  vertical in print; its teardrop is turned TILT so it still points up.
  The four cover screw bosses are short (COL_H = 10 mm) blocks at the rim,
  merged into the walls, with a gusset above them back into the side wall at
  GUSSET_ANGLE (65 deg from horizontal in print orientation).
  Everything flatter than 60 deg left on the cover is a bridge: USB-C
  opening top (13 mm), the three teardrop flats (GX12 x 2, barrel jack;
  about 6 mm each).
  Footprint about 109 x 103 mm, 57 mm high.

## Hardware (per box)

- 8 x M3 heat-set inserts, hole 4.2 mm (INSERT_D; 4.0 until 2026-11-13, the
  melted plastic filled the hole and blocked the screw), and the hole runs
  INSERT_RELIEF 2 mm deeper than the insert for that plastic and the screw
  tip; insert seat 5.5 mm deep (e.g. M3 x 5.7 x 4.6
  short). 4 in the tray PCB bosses (from above), 4 in the bottom ends of the
  cover's screw bosses (pressed in from below, cover upside down).
- 4 x M3 x 6 screws: board to tray.
- 4 x M3 x 10 socket head screws (ISO 4762): cover to tray, from below. The
  head sits in a 6.0 x 3.4 mm counterbore, 0.4 mm below the floor; 5.0 mm of
  tray (floor + boss) is clamped, leaving 5 mm of thread in the insert.
  The rear-left screw is 30 mm in front of the rear wall, not in the corner:
  that corner holds the power barrel jack.
- 1 x panel-mount DC barrel jack, 12.3 mm thread (12.6 mm hole), rear wall,
  rear-left, with a short 2-wire pigtail to J101.
- 4 x rubber feet, 10 mm dia, up to 1 mm recessed, 15 mm in from the edges
  (clear of the screw counterbores).
- 2 x GX12 panel sockets: handpiece GX12-4 in the front wall, pedal GX12-3
  or -5 in the left side wall near the front (PEDAL_SY, PEDAL_SZ), encoder
  (7.8 mm bushing, 6 mm long) with two nuts, knob up to 20 mm dia.

## Assembly order

Inserts into the tray and the cover screw bosses, board onto the PCB bosses.
Encoder into the cover with one nut under the 2.0 mm panel and one on top
(no anti-rotation slot; the two nuts clamp it). The panel is thinned from
the inside over a 13.5 mm circle so the inner nut can be turned. Slide the display in
sideways from the left (seen from the front), before the cover goes on the
tray: hold it flat against the inside of the top next to the left wall,
header end towards the front, and push it to the right until it reaches the end
stop. Fix it with a small dot of glue between the module PCB edge and the
open (left) end of a rail - hot glue or a drop of UHU, something that can be
cut or peeled again, and well away from the glass. Mount
the GX sockets and the barrel jack and solder the looms; the jack pigtail
runs down past C101 to J101. Lower the cover over the tray lip and screw it on from below.
