//! Pedal calibration: raw ADC counts to travel, and the three-step teach-in.
//!
//! Pure arithmetic with no hardware access, so `tools/test-pedal.sh` can run
//! the tests at the bottom on a PC.
//!
//! The box learns three positions: foot up, half way and fully down. That
//! covers both kinds of pedal on the same input (HANDOFF "Pedal"): a 3-wire
//! pot, and a 2-wire variable resistor feeding the pull-down on TIP. The
//! latter is very uneven in volts: 120k to 1k into 4.7k gives only 5 % of the
//! span at half travel, which is why two points are not enough.

use crate::config::{
    PEDAL_CAL_HALF_MARGIN, PEDAL_CAL_MIN_SPAN, PEDAL_DEADBAND, PEDAL_FULL, PEDAL_REST_COUNTS,
};

/// Calibration points in raw ADC counts. Valid only when `check` says so.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PedalCal {
    /// Foot up (heel, rest).
    pub min: u16,
    /// Half way down.
    pub half: u16,
    /// Fully down (toe).
    pub max: u16,
}

/// Why a set of calibration points was refused.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CalError {
    /// The reading falls when the pedal is pressed. Never accept this: such a
    /// pedal would fire when the foot is lifted.
    Reversed,
    /// The points are too close together or out of order: no pedal plugged
    /// in, not pressed far enough, or the half step taken at an end.
    BadPoints,
}

impl PedalCal {
    /// Refuse anything that could fire at rest or that has no usable range.
    pub fn check(self) -> Result<Self, CalError> {
        if self.min > self.max.saturating_add(PEDAL_CAL_MIN_SPAN) {
            return Err(CalError::Reversed);
        }
        if self.max <= self.min.saturating_add(PEDAL_CAL_MIN_SPAN)
            || self.half < self.zero().saturating_add(PEDAL_CAL_HALF_MARGIN)
            || self.half > self.max.saturating_sub(PEDAL_CAL_HALF_MARGIN)
        {
            return Err(CalError::BadPoints);
        }
        Ok(self)
    }

    /// Travel starts just above the foot-up reading, so a pedal that does not
    /// come back to exactly the same spot still reads as at rest.
    fn zero(self) -> u16 {
        self.min.saturating_add(PEDAL_REST_COUNTS)
    }

    /// Map raw counts to 0..PEDAL_FULL with a deadband at the heel. Points
    /// that fail `check` give 0, which can never fire.
    ///
    /// The curve is x = u(S - M) / (u(S - 2M) + MS), with u the counts above
    /// zero, S the span and M the half point: 0 at foot up, exactly half at
    /// the half point, 1 at fully down, always rising. A variable resistor
    /// into a pull-down follows this law, so an evenly wound 2-wire pedal
    /// comes out linear; with M = S/2 it is the straight line of a plain pot.
    pub fn travel(self, raw: u16) -> u16 {
        if self.check().is_err() {
            return 0;
        }
        let zero = self.zero();
        let u = (raw.clamp(zero, self.max) - zero) as i64;
        let s = (self.max - zero) as i64;
        let m = (self.half - zero) as i64;
        let den = u * (s - 2 * m) + m * s;
        let travel = (u * (s - m) * PEDAL_FULL as i64 / den) as u16;
        if travel <= PEDAL_DEADBAND { 0 } else { travel }
    }
}

/// Progress of the teach-in on the "Pedal cal" menu row. Nothing is stored
/// until all three points are in and `check` accepts them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Teach {
    #[default]
    Idle,
    /// Waiting for a press with the foot off the pedal.
    Up,
    /// Waiting for a press with the pedal half way.
    Half { min: u16 },
    /// Waiting for a press with the pedal fully down.
    Down { min: u16, half: u16 },
    /// Accepted.
    Done,
    /// Refused; the old calibration is still in force.
    Failed(CalError),
}

impl Teach {
    /// True while a press means "take this position".
    pub fn active(self) -> bool {
        matches!(self, Teach::Up | Teach::Half { .. } | Teach::Down { .. })
    }

    /// The knob was pressed with the pedal at `raw`. Returns the next step,
    /// and the new calibration when the last one completes a good set.
    pub fn press(self, raw: u16) -> (Self, Option<PedalCal>) {
        match self {
            Teach::Idle | Teach::Done | Teach::Failed(_) => (Teach::Up, None),
            Teach::Up => (Teach::Half { min: raw }, None),
            Teach::Half { min } => (Teach::Down { min, half: raw }, None),
            Teach::Down { min, half } => match (PedalCal { min, half, max: raw }).check() {
                Ok(cal) => (Teach::Done, Some(cal)),
                Err(e) => (Teach::Failed(e), None),
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::{DEFAULT_PEDAL_HALF, DEFAULT_PEDAL_MAX, DEFAULT_PEDAL_MIN};

    /// Counts at TIP for a 2-wire pedal of `r` kohm: 1k in series, 4.7k down.
    fn two_wire(r: f64) -> u16 {
        (4095.0 * 4.7 / (4.7 + 1.0 + r)) as u16
    }

    /// Counts at TIP for a pot of `r` kohm at position `x`, 4.7k down.
    fn pot(r: f64, x: f64) -> u16 {
        let low = 1.0 / (1.0 / (r * x).max(1e-9) + 1.0 / 4.7);
        (4095.0 * low / (low + r * (1.0 - x) + 1.0)) as u16
    }

    /// Teach a pedal through the menu steps, then check it over its travel.
    fn worst_error(f: impl Fn(f64) -> u16) -> i32 {
        let (mut t, _) = Teach::Idle.press(0);
        let mut cal = None;
        for x in [0.0, 0.5, 1.0] {
            assert!(t.active());
            (t, cal) = t.press(f(x));
        }
        assert_eq!(t, Teach::Done);
        let cal = cal.unwrap();
        assert_eq!(cal.travel(f(0.0)), 0);
        assert_eq!(cal.travel(0), 0, "unplugged must be at rest");
        assert_eq!(cal.travel(f(1.0)), PEDAL_FULL);
        (15..=100)
            .map(|i| {
                let x = i as f64 / 100.0;
                (cal.travel(f(x)) as i32 - (x * 1000.0) as i32).abs()
            })
            .max()
            .unwrap()
    }

    #[test]
    fn class_pedal_comes_out_linear() {
        // 120k foot off, 1k pressed (measured by Jan), assumed even.
        let e = worst_error(|x| two_wire(120.0 - 119.0 * x));
        assert!(e <= 60, "worst error {e}");
    }

    #[test]
    fn pots_come_out_close() {
        for (r, limit) in [(5.0, 60), (10.0, 80), (50.0, 160)] {
            let e = worst_error(|x| pot(r, x));
            assert!(e <= limit, "{r}k pot: worst error {e}");
        }
    }

    #[test]
    fn backwards_pedal_is_refused_and_never_fires() {
        let cal = PedalCal { min: 2873, half: 293, max: 153 };
        assert_eq!(cal.check(), Err(CalError::Reversed));
        for raw in 0..=4095 {
            assert_eq!(cal.travel(raw), 0);
        }
        let t = Teach::Down { min: 2873, half: 293 };
        assert_eq!(t.press(153), (Teach::Failed(CalError::Reversed), None));
    }

    #[test]
    fn bad_points_are_refused() {
        for (min, half, max) in [
            (0, 0, 0),           // nothing plugged in
            (153, 160, 200),     // hardly pressed
            (153, 153, 2873),    // half taken with the foot up
            (153, 2873, 2873),   // half taken fully down
            (153, 100, 2873),    // half below foot up
            (4095, 4095, 4095),  // input stuck high
        ] {
            let cal = PedalCal { min, half, max };
            assert_eq!(cal.check(), Err(CalError::BadPoints), "{cal:?}");
            assert_eq!(cal.travel(max), 0);
        }
    }

    #[test]
    fn always_rising_and_in_range() {
        for min in (0..4000).step_by(97) {
            for max in (min..=4095).step_by(83) {
                for half in (min..=max).step_by(61) {
                    let cal = PedalCal { min, half, max };
                    if cal.check().is_err() {
                        continue;
                    }
                    let mut last = 0;
                    for raw in (0..=4095).step_by(13) {
                        let t = cal.travel(raw);
                        assert!(t >= last && t <= PEDAL_FULL, "{cal:?} at {raw}");
                        last = t;
                    }
                    assert_eq!(cal.travel(max), PEDAL_FULL);
                }
            }
        }
    }

    #[test]
    fn default_is_valid_and_rests_the_class_pedal() {
        let cal = PedalCal {
            min: DEFAULT_PEDAL_MIN,
            half: DEFAULT_PEDAL_HALF,
            max: DEFAULT_PEDAL_MAX,
        };
        assert!(cal.check().is_ok());
        assert_eq!(cal.travel(two_wire(120.0)), 0);
    }
}
