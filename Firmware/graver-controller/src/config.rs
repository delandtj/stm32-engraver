//! All the numbers you are likely to want to change, in one file.
//!
//! This is the "tuning" file. Nothing here is clever: every item is a named
//! value with a comment saying what it does, the unit it is in, and the range
//! that is safe. Change a value, rebuild, flash. Step-by-step instructions for
//! doing that from a Windows PC are in `docs/windows-firmware.md`.
//!
//! Rules of the house:
//!
//! * Keep the unit. `_US` is microseconds, `_MS` milliseconds, `_MV`
//!   millivolts, `_HZ` hertz, `_C` degrees Celsius, `_PCT` percent,
//!   `_OHM` ohms.
//! * Keep the type. If a value says `u16` it must stay a whole number that
//!   fits in 0..65535; `f32` values may have a decimal point. The compiler
//!   will tell you if you get this wrong, so a mistake here cannot reach the
//!   board.
//! * Stay inside the stated safe range. The ranges are not arbitrary: they
//!   come from the coil, the FET and the 24 V brick (ADR 0001).
//!
//! Screen text is NOT here. Every user-visible string, in English, Dutch and
//! French, lives in `src/text.rs`; that file also documents how many
//! characters fit in each field.
//!
//! Things deliberately left where they are, because moving them would be
//! risky, and where to find them:
//!
//! * the TIM1 one-pulse engine (1 us tick, pulse delay, break filter) in
//!   `src/strike.rs`. This is what makes a strike end in hardware even if the
//!   software stalls; do not tune it without reading RM0383 chapter 12.
//! * the watchdog period and the control-task heartbeat timeout in
//!   `src/main.rs`, and the clock tree (25 MHz crystal -> 84 MHz) next to it.
//!   The two watchdog numbers are coupled to each other and to the flash
//!   write time in `src/settings.rs`.
//! * the flash journal layout (sector 7, record size, CRC) in
//!   `src/settings.rs`.
//! * the ROM-bootloader jump in `src/bootloader.rs`.
//! * the run-screen and menu pixel layout (cell positions, fonts, row pitch)
//!   in `src/ui.rs`, which has to agree with the string lengths in
//!   `src/text.rs`.
//! * the bench-only burst (`--features bench`) at the top of `src/bench.rs`,
//!   and the three-button input backend (`--features buttons`) in
//!   `src/input.rs`. Neither is built by default.

use embassy_stm32::time::Hertz;
use embassy_time::Duration;
use embedded_graphics::pixelcolor::{Rgb565, RgbColor};
use mipidsi::options::Rotation;

use crate::settings::{Lang, Mode};

// ---------------------------------------------------------------------------
// Strike: how fast and how hard
// ---------------------------------------------------------------------------

/// Slowest strike rate, in hertz (strikes per second). The pedal maps from
/// here to `f_max_hz` in mode F. Safe range 1..5; below 1 is not possible.
pub const F_MIN_HZ: u16 = 1;

/// Hardest ceiling on the strike rate, in hertz. The "Max frequency" menu row
/// can never be set above this, and a corrupt stored setting is clamped to it.
/// Safe range 20..60. Above 60 the coil has no time to release between hits.
pub const F_MAX_LIMIT_HZ: u16 = 60;

/// Lowest value the "Max frequency" menu row can be turned down to, in hertz.
/// Safe range 1..20. Keeps the operator from making the tool useless by
/// accident.
pub const F_MAX_MIN_HZ: u16 = 5;

/// Shortest coil on-time per strike, in microseconds. This is strength 0 %.
/// Safe range 300..1000. Much below 500 us the armature barely moves.
pub const T_ON_MIN_US: u32 = 500;

/// Longest coil on-time per strike, in microseconds. This is strength 100 %,
/// and it also bounds a single pulse whatever else happens, so the gate can
/// never be held on longer than this. Safe range 5_000..20_000. Going higher
/// heats the coil fast and buys very little extra blow.
pub const T_ON_MAX_US: u32 = 15_000;

/// On-time is rounded down to a whole multiple of this, in microseconds, so
/// the displayed number does not flicker between neighbouring values.
/// Safe range 1..100.
pub const T_ON_STEP_US: u32 = 10;

/// Lowest value the "Duty cap" menu row can be turned down to, in percent of
/// on-time x rate. Safe range 1..20.
pub const DUTY_CAP_MIN_PCT: u32 = 5;

/// Highest value the "Duty cap" menu row can be turned up to, in percent.
/// The menu default stays `DEFAULT_DUTY_CAP_PCT`; above that, heat is the
/// operator's call and the NTC limit is the guard. `T_ON_MAX_US` still bounds
/// a single pulse, so 100 % is never a stuck gate. Safe range 35..100.
pub const DUTY_CAP_LIMIT_PCT: u32 = 100;

/// Supply voltage the strength scale is calibrated at, in millivolts. With
/// supply compensation on, the firmware keeps on-time x supply constant at
/// this reference, so the same setting hits the same with a 24 V or a 30 V
/// brick. Leave at 24_000 unless the whole machine runs off another rail.
pub const V_NOMINAL_MV: u32 = 24_000;

// ---------------------------------------------------------------------------
// Safety limits: supply voltage and temperature
//
// These are the numbers that decide whether the coil may fire at all. Raising
// VIN_MIN_FIRE_MV is always safe; lowering it is not. 24 V boards: leave it.
// ---------------------------------------------------------------------------

/// Below this supply voltage, in millivolts, the firmware refuses to fire and
/// the status bar says LOW VIN ("no brick", or a brick that collapsed).
/// Safe range 15_000..20_000 on a 24 V board. Do not lower this: it is what
/// stops the tool from being driven off the USB rail.
#[cfg(not(feature = "low-vin"))]
pub const VIN_MIN_FIRE_MV: u32 = 15_000;

/// Bench rig with a 12 V test supply and a 30 V-class FET module: fire from
/// 10 V. Never for the production board. Selected with `--features low-vin`.
#[cfg(feature = "low-vin")]
pub const VIN_MIN_FIRE_MV: u32 = 10_000;

/// Below this supply voltage, in millivolts, the hits are weak and the status
/// bar turns yellow. Firing is still allowed. Safe range 16_000..22_000, and
/// above `VIN_MIN_FIRE_MV`.
pub const VIN_WARN_MV: u32 = 18_000;

/// Handpiece over-temperature cut-out, in degrees Celsius. Above this the
/// firmware stops firing until it cools down. Safe range 50..80. The coil
/// insulation and the operator's hand are the limits here, so do not raise it
/// past 80. Only active when a thermistor is fitted in the handpiece; with no
/// NTC the screen shows "--" and this limit cannot protect anything.
pub const TEMP_MAX_C: i16 = 70;

// ---------------------------------------------------------------------------
// What a brand-new (or factory-reset) unit starts with
//
// These are only the starting values. Whatever the operator sets afterwards
// is stored in flash and wins, so changing a default here is visible on a
// unit that has never had its settings saved, or after the stored settings
// are wiped.
// ---------------------------------------------------------------------------

/// Which value the pedal controls out of the box.
/// `Mode::Frequency` = pedal sets the rate, knob sets the strength (mode F).
/// `Mode::Strength`  = pedal sets the strength, knob sets the rate (mode S).
pub const DEFAULT_MODE: Mode = Mode::Frequency;

/// Screen language out of the box: `Lang::En`, `Lang::Nl` or `Lang::Fr`.
/// A class in Dutch would set this to `Lang::Nl`.
pub const DEFAULT_LANG: Lang = Lang::En;

/// Starting strength (the knob value in mode F), in percent. 0..100.
pub const DEFAULT_STRENGTH_PCT: u8 = 50;

/// Starting strike rate (the knob value in mode S), in hertz.
/// Between `F_MIN_HZ` and `DEFAULT_F_MAX_HZ`.
pub const DEFAULT_KNOB_F_HZ: u16 = 20;

/// Starting value of the "Max frequency" menu row, in hertz.
/// Between `F_MAX_MIN_HZ` and `F_MAX_LIMIT_HZ`.
pub const DEFAULT_F_MAX_HZ: u16 = 60;

/// Starting value of the "Duty cap" menu row, in percent of on-time x rate.
/// Between `DUTY_CAP_MIN_PCT` and `DUTY_CAP_LIMIT_PCT`. 35 % is a rate the
/// coil survives all day.
pub const DEFAULT_DUTY_CAP_PCT: u8 = 35;

/// Starting decay mode. false = fast decay (the TVS clamps the coil and the
/// armature returns quickly), true = slow (diode-only). Fast is the default
/// because it is what gives a crisp repeat.
pub const DEFAULT_DECAY_SLOW: bool = false;

/// Starting state of supply compensation. true = scale on-time by
/// `V_NOMINAL_MV` / supply, so the feel does not change with the brick.
pub const DEFAULT_COMPENSATE: bool = true;

/// Starting backlight brightness, in percent.
/// Between `BRIGHTNESS_MIN_PCT` and `BRIGHTNESS_MAX_PCT`.
pub const DEFAULT_BRIGHTNESS_PCT: u8 = 80;

/// Starting pedal heel (foot up) position, in raw ADC counts, 0..4095.
/// Deliberately not 0: an uncalibrated pedal still has to reach rest.
/// The "Pedal cal" menu row overwrites this and the next two.
pub const DEFAULT_PEDAL_MIN: u16 = 200;

/// Starting half-way position, in raw ADC counts. Midway between the other
/// two, which gives a straight line.
pub const DEFAULT_PEDAL_HALF: u16 = 2050;

/// Starting pedal toe (foot down) position, in raw ADC counts, 0..4095.
/// Deliberately not 4095, for the same reason as the heel.
pub const DEFAULT_PEDAL_MAX: u16 = 3900;

// ---------------------------------------------------------------------------
// Menu limits for the rest of the rows
// ---------------------------------------------------------------------------

/// Dimmest the backlight can be set, in percent. Safe range 5..50. Keep it
/// above 0 so the screen can never be turned fully off by accident.
pub const BRIGHTNESS_MIN_PCT: u8 = 10;

/// Brightest the backlight can be set, in percent. Leave at 100.
pub const BRIGHTNESS_MAX_PCT: u8 = 100;

// ---------------------------------------------------------------------------
// Pedal
// ---------------------------------------------------------------------------

/// Pedal travel is reported on a 0..this scale everywhere in the firmware.
/// It is a unit, not a tuning knob: leave it at 1000.
pub const PEDAL_FULL: u16 = 1000;

/// Everything below this much travel (out of `PEDAL_FULL`) counts as "foot
/// up". Safe range 20..100. Too small and a pedal that does not quite return
/// keeps the tool armed; too large and the first part of the travel is dead.
pub const PEDAL_DEADBAND: u16 = 40;

/// The reported travel only moves when it differs from the last reported
/// value by at least this much (out of `PEDAL_FULL`), so ADC noise does not
/// twitch the strike rate or the screen. 0 and `PEDAL_FULL` always pass, so
/// rest and full travel stay exact. Safe range 2..30.
pub const PEDAL_STICKY: u16 = 8;

/// Ring-sense threshold in millivolts at the pin. An expression pedal lifts
/// the ring to about 3 V through the 1k series resistor; the jack's normalling
/// contact (or a mono plug) ties it to ground. Anything below this reads as
/// "no pedal" and blocks firing. Safe range 500..2000.
///
/// Bench note: a cheap breadboard jack often has no normalling contact, so the
/// ring floats when nothing is plugged in. Wire ring to GND through 10k on the
/// bench, otherwise the firmware may believe a pedal is present.
pub const PEDAL_RING_PRESENT_MV: u32 = 1000;

/// Foot-up and fully-down calibration must be at least this many raw ADC
/// counts apart to be accepted. Safe range 50..500.
pub const PEDAL_CAL_MIN_SPAN: u16 = 100;

/// The half-way point must be at least this many raw ADC counts away from
/// both ends to be accepted. Safe range 10..50. A higher value refuses
/// 2-wire pedals with a very high foot-up resistance (above about 500k).
pub const PEDAL_CAL_HALF_MARGIN: u16 = 20;

/// Travel starts this many raw ADC counts above the calibrated foot-up
/// reading, so a pedal that does not return to exactly the same spot still
/// reads "foot up". Safe range 4..20. On a 120k 2-wire pedal, 8 counts is
/// about the first 5 % of the travel.
pub const PEDAL_REST_COUNTS: u16 = 8;

// ---------------------------------------------------------------------------
// Knob (rotary encoder) and its push switch
// ---------------------------------------------------------------------------

/// Quadrature counts per detent (one "click" of the knob).
///
/// The encoders bought for the class (generic EC11, 7.8 mm bushing) rest with
/// A and B both open at every detent, so one detent is a full quadrature
/// cycle: 4 counts in x4 decoding (measured on board 2, 2026-10-19). The same
/// holds for 20/20 and 24/24 parts (Bourns PEC11R-4220F-S0024). An Alps
/// EC11E15244G1 (30 detents, 15 pulses) gives 2 counts per detent instead.
///
/// Symptom of a wrong value: the knob needs two clicks per step (too high),
/// or one click moves two steps (too low). Only 1, 2 and 4 make sense.
#[cfg_attr(feature = "buttons", allow(dead_code))]
pub const COUNTS_PER_DETENT: i32 = 4;

/// Hold the push switch longer than this, in milliseconds, and it is a long
/// press (open or close the settings menu) instead of a short one (toggle the
/// mode). Safe range 300..1500.
pub const LONG_PRESS_MS: u64 = 600;

/// The push switch must be stable this long, in milliseconds, before an edge
/// counts. Safe range 5..50. Raise it if a single press registers twice.
pub const DEBOUNCE_MS: u64 = 20;

/// Turn acceleration. Detents that arrive within `FAST_TURN_MS` of the
/// previous one are multiplied by `FAST_FACTOR`; within `MEDIUM_TURN_MS`, by
/// `MEDIUM_FACTOR`; slower than that, by 1. This is what lets one quick spin
/// cross the whole 0..100 % range. Times in milliseconds, factors unitless.
/// Safe range: times 20..200, factors 1..20.
pub const FAST_TURN_MS: u64 = 40;
/// See `FAST_TURN_MS`.
pub const MEDIUM_TURN_MS: u64 = 100;
/// See `FAST_TURN_MS`.
pub const FAST_FACTOR: i32 = 8;
/// See `FAST_TURN_MS`.
pub const MEDIUM_FACTOR: i32 = 3;

// ---------------------------------------------------------------------------
// Settings storage
// ---------------------------------------------------------------------------

/// How long after the last knob movement the settings are written to flash.
/// The write is also held off while the coil is firing. Safe range 1..10
/// seconds: shorter wears the flash out faster, longer risks losing a change
/// if the unit is switched off straight away.
pub const SAVE_DELAY: Duration = Duration::from_secs(3);

// ---------------------------------------------------------------------------
// Board values: the analog front end
//
// These describe the hardware, not a preference. Change them only when the
// board changes (a different divider, a different shunt). They come from
// ADR 0001 "Component Breakdown".
// ---------------------------------------------------------------------------

/// ADC reference, in millivolts. The board runs VDDA off the 3.3 V LDO.
pub const VREF_MV: u32 = 3300;

/// Full-scale ADC reading. 12-bit conversions, so 4095. Leave it.
pub const ADC_MAX: u32 = 4095;

/// VIN divider on the board: 100k over 8.2k, so VIN = Vadc * 108.2 / 8.2.
#[cfg(not(feature = "vin-div-10k"))]
pub const VIN_DIV_NUM: u32 = 1082;
/// See `VIN_DIV_NUM`.
#[cfg(not(feature = "vin-div-10k"))]
pub const VIN_DIV_DEN: u32 = 82;
/// Bench rig divider: 100k over 10k, VIN = Vadc * 110 / 10, saturates at
/// 36 V. Selected with `--features vin-div-10k`.
#[cfg(feature = "vin-div-10k")]
pub const VIN_DIV_NUM: u32 = 110;
/// See `VIN_DIV_NUM`.
#[cfg(feature = "vin-div-10k")]
pub const VIN_DIV_DEN: u32 = 10;

/// Coil current shunt, in milliohms. The board fits a 1 ohm part.
pub const SHUNT_MILLIOHM: u32 = 1000;

/// Gain of the coil current amplifier. The PCB has a gain of 11 on the 1 ohm
/// shunt, so 1 A would be 11 V and the usable range stops at about 0.3 A. A
/// bench rig with the ADC pin straight across the shunt has a gain of 1.
/// Nothing acts on the measured current yet, so a wrong value here only makes
/// the number wrong, it does not affect firing.
pub const SENSE_GAIN: u32 = 11;

// ---------------------------------------------------------------------------
// Handpiece thermistor (NTC)
//
// Change these if the handpiece has a different thermistor in it. With no
// thermistor at all the firmware detects an open pin and shows "--".
// ---------------------------------------------------------------------------

/// Divider pull-up, in ohms: 10k from 3V3 to the pin, NTC from the pin to GND.
pub const NTC_PULLUP_OHM: f32 = 10_000.0;

/// Thermistor resistance at 25 C, in ohms. Assumed part: 10k B3950.
pub const NTC_R25_OHM: f32 = 10_000.0;

/// Thermistor beta (B25/50) constant, unitless. 3950 for the assumed part.
/// A 10k B3435 would want 3435 here.
pub const NTC_BETA: f32 = 3950.0;

/// Above this pin voltage, in millivolts, the NTC pin is treated as open (no
/// thermistor fitted) and the temperature limit is not applied.
/// Safe range 3000..3250, i.e. close to but below `VREF_MV`.
pub const NTC_OPEN_MV: u32 = 3150;

/// Below this pin voltage, in millivolts, the pin is treated as shorted, which
/// also means "do not trust it". Safe range 20..200.
pub const NTC_SHORT_MV: u32 = 60;

/// A real NTC behind 10k and 100 nF is DC-steady; a floating pin (bench rig
/// without the pull-up) wanders by hundreds of millivolts. Raw samples that
/// spread more than this many millivolts over `NTC_STABLE_SAMPLES` mean
/// "no NTC". Safe range 30..200.
pub const NTC_STABLE_MV: u32 = 80;

/// Window for the spread check above, in samples. The ADC sweeps at 200 Hz,
/// so 40 samples is 200 ms. Safe range 10..200.
pub const NTC_STABLE_SAMPLES: u32 = 40;

// ---------------------------------------------------------------------------
// Measurement smoothing
//
// First-order averaging: new = (old * (N - 1) + sample) / N, at 200 samples
// per second. Bigger N is quieter and slower.
// ---------------------------------------------------------------------------

/// Smoothing for the supply, NTC, ring sense and coil current. Must be a
/// power of two, 2..64.
pub const FILTER_N: u32 = 8;

/// Smoothing for the pedal. Lighter than the rails, because it has to follow
/// the foot. Must be a power of two, 2..16.
pub const PEDAL_FILTER_N: u32 = 4;

// ---------------------------------------------------------------------------
// Display
// ---------------------------------------------------------------------------

/// Backlight PWM frequency, in hertz: well above flicker, well below the LED
/// driver's limits. Safe range 200..20_000.
pub const BACKLIGHT_HZ: Hertz = Hertz(1_000);

/// SPI clock for the panel, in hertz. 24 MHz = 84 MHz / 4, the fastest
/// divider the ST7789 is specified for on a short cable. If the screen shows
/// confetti or half-drawn rows, halve this to 12_000_000. Safe range
/// 4_000_000..24_000_000.
pub const LCD_HZ: Hertz = Hertz(24_000_000);

/// Panel size in pixels. The 1.3" IPS module used here is 240x240.
pub const WIDTH: u16 = 240;
/// See `WIDTH`.
pub const HEIGHT: u16 = 240;

/// Where the visible 240x240 window sits inside the ST7789's 240x320 frame
/// buffer. The common 1.3" IPS module starts at the origin; 1.14" 240x135 and
/// some 240x240 round modules do not. Symptom of a wrong value: the picture
/// is shifted and a band at one edge is blank. The offset is given for the
/// unrotated panel; mipidsi mirrors it inside the frame buffer for a rotated
/// one, so `ROTATION` needs no offset change.
pub const OFFSET_X: u16 = 0;
/// See `OFFSET_X`.
pub const OFFSET_Y: u16 = 0;

/// Which way up the picture is drawn: `Rotation::Deg0`, `Deg90`, `Deg180` or
/// `Deg270`. The module slides into the box header end down (ADR 0006), which
/// turns the panel's native picture (header at the top) upside down, so the
/// firmware rotates it back. If your screen is upside down, this is the value
/// to change.
pub const ROTATION: Rotation = Rotation::Deg180;

/// Scratch buffer the SPI display driver paints into, in bytes. One full row
/// of 16-bit pixels is 480, so 512 covers it. Safe range 256..4096; bigger
/// costs RAM and buys nothing here.
pub const LCD_BUFFER_LEN: usize = 512;

/// Screen refresh rate. Only the fields whose text changed are repainted, so
/// this is cheap, but a full 240x240 frame is 115 kB over the wire and must
/// not happen often. Safe range 5..20 Hz.
pub const REFRESH: Duration = Duration::from_hz(10);

/// The displayed supply voltage only moves in steps larger than this many
/// millivolts, so the number stays still. Safe range 50..500.
pub const VIN_HYST_MV: u32 = 200;

/// The displayed on-time only moves in steps larger than this many
/// microseconds. Safe range 10..200.
pub const T_ON_HYST_US: u32 = 50;

/// The displayed handpiece temperature only moves in steps of at least this
/// many degrees Celsius. Safe range 1..5.
pub const TEMP_HYST_C: u16 = 2;

/// Colours, in RGB565. `Rgb565::new(r, g, b)` takes red 0..31, green 0..63,
/// blue 0..31 (green has one more bit than the others). These panels are
/// wired for inverted colours and the driver compensates, so what you write
/// here is what you see.
///
/// Screen background.
pub const COLOUR_BG: Rgb565 = Rgb565::BLACK;
/// Small field labels (RATE, STRENGTH, ...).
pub const COLOUR_LABEL: Rgb565 = Rgb565::new(16, 32, 16);
/// The numbers themselves, and unselected menu rows.
pub const COLOUR_VALUE: Rgb565 = Rgb565::WHITE;
/// Header bar, selected menu row, and the status bar while firing.
pub const COLOUR_ACCENT: Rgb565 = Rgb565::new(0, 48, 28);
/// Status bar for "something is not right yet": no pedal, pedal not at rest,
/// starting up, or a low-ish supply. Also the value of a menu row being
/// edited.
pub const COLOUR_WARN: Rgb565 = Rgb565::new(31, 40, 0);
/// Status bar for a hard block: overcurrent, too hot, supply too low.
pub const COLOUR_ALARM: Rgb565 = Rgb565::new(31, 0, 0);
/// Status bar for READY.
pub const COLOUR_OK: Rgb565 = Rgb565::new(0, 40, 0);
