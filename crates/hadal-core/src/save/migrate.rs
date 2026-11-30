//! Schema migration machinery.
//!
//! Migrations transform the parsed envelope as a [`serde_json::Value`] before
//! final deserialization. Production ships schema v1 with an empty chain; tests
//! register a synthetic `0 -> 1` step.

use serde_json::Value;
use thiserror::Error;

use crate::state::TutorialState;

/// A migration step: transforms an envelope value.
pub type MigrationStep = fn(Value) -> Result<Value, String>;

/// Error applying a migration chain.
#[derive(Debug, Error, PartialEq, Eq)]
pub enum MigrationError {
    /// No registered step can advance the schema version.
    #[error("missing migration step from schema {from} to {}", to)]
    MissingStep {
        /// Current version.
        from: u32,
        /// Required next version.
        to: u32,
    },
    /// A registered step failed.
    #[error("migration step from schema {from} failed: {detail}")]
    Failed {
        /// Version the failing step started from.
        from: u32,
        /// Step error detail.
        detail: String,
    },
}

/// Ordered set of registered migrations.
#[derive(Default)]
pub struct MigrationChain {
    steps: Vec<(u32, u32, MigrationStep)>,
}

impl MigrationChain {
    /// An empty chain (used by tests that register their own steps).
    pub fn empty() -> Self {
        Self::default()
    }

    /// The production migration chain (currently `1 -> 2`, `2 -> 3`, and `3 -> 4`).
    pub fn production() -> Self {
        let mut chain = Self::default();
        chain.register(1, 2, migrate_1_to_2);
        chain.register(2, 3, migrate_2_to_3);
        chain.register(3, 4, migrate_3_to_4);
        chain
    }

    /// Registers a migration step. `to` must be greater than `from`.
    pub fn register(&mut self, from: u32, to: u32, step: MigrationStep) {
        debug_assert!(to > from, "migration must advance the version");
        self.steps.push((from, to, step));
    }

    /// Applies steps until `value` reaches schema `to`.
    ///
    /// # Errors
    ///
    /// Returns [`MigrationError::MissingStep`] if the chain has a gap, or
    /// [`MigrationError::Failed`] if a step returns an error.
    pub fn migrate(&self, mut value: Value, from: u32, to: u32) -> Result<Value, MigrationError> {
        let mut version = from;
        while version < to {
            // Prefer a single-step advance; otherwise take the first step from
            // this version.
            let step = self
                .steps
                .iter()
                .find(|(a, b, _)| *a == version && *b == version + 1)
                .or_else(|| self.steps.iter().find(|(a, _, _)| *a == version));
            let Some((start, next, apply)) = step else {
                return Err(MigrationError::MissingStep {
                    from: version,
                    to: version + 1,
                });
            };
            if *next <= *start {
                return Err(MigrationError::Failed {
                    from: version,
                    detail: "migration did not advance the version".to_owned(),
                });
            }
            value = apply(value).map_err(|detail| MigrationError::Failed {
                from: *start,
                detail,
            })?;
            version = *next;
        }
        Ok(value)
    }
}

/// Schema 1 -> 2: add a completed tutorial for existing players.
///
/// The legacy-safe tutorial default is `completed = true`, so upgraded saves
/// are never dropped into step 0.
fn migrate_1_to_2(mut value: Value) -> Result<Value, String> {
    let meta = value
        .pointer_mut("/state/meta")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state.meta".to_owned())?;
    if !meta.contains_key("tutorial") {
        let tutorial =
            serde_json::to_value(TutorialState::default()).map_err(|err| err.to_string())?;
        meta.insert("tutorial".to_owned(), tutorial);
    }
    Ok(value)
}

/// Schema 2 → 3: v0.3.0 → Beacon Nine refit.
///
/// Keeps: Charts (fathoms), era_fathoms, lifetime_fathoms, lifetime stats,
/// achievements, logs, tutorial, auto_buy.
/// Refunds: every hull cost back into Charts (fathoms).
/// Resets: run (fresh), depth_m, auto_descend_at, hulls.
/// Tutorial: complete if descents ≥ 1, else step 1.
fn migrate_2_to_3(mut value: Value) -> Result<Value, String> {
    // Reset run state to fresh (must happen before we reborrow meta).
    {
        let run = value
            .get_mut("state")
            .and_then(Value::as_object_mut)
            .ok_or_else(|| "missing state".to_owned())?
            .get_mut("run")
            .and_then(Value::as_object_mut)
            .ok_or_else(|| "missing state.run".to_owned())?;
        run.clear();
        run.insert("echo".to_owned(), Value::String("0".to_owned()));
        run.insert("peak_echo".to_owned(), Value::String("0".to_owned()));
        run.insert(
            "generators".to_owned(),
            Value::Array(vec![
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
            ]),
        );
        run.insert("upgrades".to_owned(), Value::Array(Vec::new()));
        run.insert("charge_ticks".to_owned(), Value::from(250u64));
        run.insert("carrier_band".to_owned(), Value::from(0u64));
        run.insert("carrier_ticks".to_owned(), Value::from(0u64));
        run.insert("run_ticks".to_owned(), Value::from(0u64));
        run.insert(
            "power_sources".to_owned(),
            Value::Array(vec![
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
                Value::from(0u64),
            ]),
        );
    }

    let meta = value
        .get_mut("state")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state".to_owned())?
        .get_mut("meta")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state.meta".to_owned())?;

    // Extract hulls and descents before mutating meta.
    let hulls_value = meta
        .get("hulls")
        .ok_or_else(|| "missing meta.hulls".to_owned())?
        .clone();
    let descents = meta
        .get("stats")
        .and_then(|s| s.get("descents"))
        .and_then(Value::as_u64)
        .unwrap_or(0);

    // Strip v2 fields removed in v3 (bands_seen, bands_matched) so that
    // #[serde(deny_unknown_fields)] does not reject the deserialization.
    meta.remove("bands_seen");
    if let Some(stats) = meta.get_mut("stats").and_then(Value::as_object_mut) {
        stats.remove("bands_matched");
    }

    // Refund hull costs: sum of all owned hull costs back into fathoms.
    let refund_total: u32 = if let Some(arr) = hulls_value.as_array() {
        let mut total = 0u32;
        for hull_id_val in arr {
            if let Some(hull_id_str) = hull_id_val.as_str() {
                match hull_id_str {
                    "auto_pulse" => total += 1,
                    "tuned_ballast" => total += 3,
                    "ballast_recall" => total += 2,
                    "auto_buy_i" => total += 5,
                    "deep_memory" => total += 8,
                    "coiled_hull" => total += 12,
                    "auto_buy_ii" => total += 20,
                    "ballast_governor" => total += 25,
                    "long_storage" => total += 30,
                    "chain_automator" => total += 40,
                    "null_array" => total += 50,
                    "auto_buy_iii" => total += 80,
                    "extended_ballast" => total += 120,
                    "tidal_loop" => total += 200,
                    "abyssal_reservoir" => total += 350,
                    "deep_field" => total += 600,
                    "fractal_hull" => total += 50000,
                    _ => {}
                }
            }
        }
        total
    } else {
        0
    };

    // Add refund to fathoms (Charts).
    if let Some(fathoms) = meta.get("fathoms").and_then(Value::as_u64) {
        meta.insert(
            "fathoms".to_owned(),
            Value::from(fathoms.saturating_add(refund_total as u64)),
        );
    }

    // Reset depth_m and auto_descend_at.
    meta.insert("depth_m".to_owned(), Value::from(0u64));
    meta.insert("auto_descend_at".to_owned(), Value::from(0u64));
    meta.insert("hulls".to_owned(), Value::Array(Vec::new()));

    // Tutorial: complete if descents ≥ 1, else step 1.
    let tutorial_completed = descents >= 1;
    let tutorial_obj = if meta.contains_key("tutorial") {
        meta.get_mut("tutorial")
            .and_then(Value::as_object_mut)
            .ok_or_else(|| "missing meta.tutorial object".to_owned())?
    } else {
        let mut tutorial_value =
            serde_json::to_value(TutorialState::new()).map_err(|err| err.to_string())?;
        let obj = tutorial_value
            .as_object_mut()
            .ok_or_else(|| "tutorial not an object".to_owned())?;
        meta.insert("tutorial".to_owned(), Value::Object(obj.clone()));
        meta.get_mut("tutorial")
            .and_then(Value::as_object_mut)
            .ok_or_else(|| "missing meta.tutorial object".to_owned())?
    };
    tutorial_obj.insert(
        "step".to_owned(),
        Value::from(if tutorial_completed { 12u64 } else { 1u64 }),
    );
    tutorial_obj.insert("completed".to_owned(), Value::from(tutorial_completed));

    // Set refund_card_shown to true (will be shown on next load).
    meta.insert("refund_card_shown".to_owned(), Value::from(true));

    Ok(value)
}

/// Schema 3 → 4: add `reach_best_sector` to MetaState; expand `auto_buy`
/// and `generators` arrays from 4 to 6 elements.
fn migrate_3_to_4(mut value: Value) -> Result<Value, String> {
    let meta = value
        .get_mut("state")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state".to_owned())?
        .get_mut("meta")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state.meta".to_owned())?;

    // Add reach_best_sector if missing.
    if !meta.contains_key("reach_best_sector") {
        meta.insert("reach_best_sector".to_owned(), Value::from(0u64));
    }

    // Expand auto_buy from 4 to 6 elements.
    if let Some(auto_buy) = meta.get_mut("auto_buy")
        && let Some(arr) = auto_buy.as_array_mut()
    {
        while arr.len() < 6 {
            arr.push(Value::from(true));
        }
    }

    // Expand generators from 4 to 6 elements.
    let run = value
        .get_mut("state")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state".to_owned())?
        .get_mut("run")
        .and_then(Value::as_object_mut)
        .ok_or_else(|| "missing state.run".to_owned())?;
    if let Some(generators) = run.get_mut("generators")
        && let Some(arr) = generators.as_array_mut()
    {
        while arr.len() < 6 {
            arr.push(Value::from(0u64));
        }
    }

    Ok(value)
}
